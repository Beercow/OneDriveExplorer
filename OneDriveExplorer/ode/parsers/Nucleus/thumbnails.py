# OneDriveExplorer
# Copyright (C) 2025
#
# This file is part of OneDriveExplorer
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#

import base64
import io
import logging
import os
import pandas as pd
from ode.evidence import EvidenceError, EvidenceMissingError, get_ledger, open_sqlite_evidence


class ParseResult:
    def __init__(self, df):
        self.df = df

    def __repr__(self):
        """Custom string representation for debugging."""
        return f"ParseResult(df={len(self.df)} rows)"


class SQLiteTableExporter:
    def __init__(self, db_path=None):
        self.log = logging.getLogger(__name__)
        self.db_path = db_path
        self.df = pd.DataFrame()
        self.account = None
        self.filename = None
        self.directory = None
        self.hash = None

    def set_db_path(self, db_path):
        self.db_path = db_path

    def get_thumbnails(self):
        # db_path may be the database file itself or the folder holding it.
        if os.path.isdir(self.db_path):
            db_file = os.path.join(self.db_path, 'Microsoft.ListSync.Thumbnails.db')
        else:
            db_file = self.db_path
        self.directory, self.filename = os.path.split(db_file)
        self.account = self.directory.replace('/', '\\').split('\\')[-3]

        query = """
        SELECT
            t.thumbnail,
            tm.accountCid,
            di.driveId,
            tm.driveItemId,
            tm.listItemUniqueId,
            tm.fileSystemId,
            tm.cTag,
            tm.localId,
            mt.mimeType,
            tm.boxSize,
            tm.isLargestSize,
            tm.isFullFidelity,
            tm.imageModTime,
            tm.insertTime,
            tm.RemovedTime,
            tm.isLocal

        FROM thumbnail_metadata AS tm

        JOIN drive_identities AS di
            ON tm.driveIdentityRef = di.id

        LEFT JOIN mime_types AS mt
            ON tm.mimeTypeRef = mt.id

        JOIN thumbnails AS t
            ON tm.id = t.thumbnailMetadataRef;
        """

        evidence = None
        try:
            # Open a verified working copy, never the evidence file itself
            evidence = open_sqlite_evidence(db_file)
            self.hash = evidence.sha256
            self.conn = evidence.connection

            self.df = pd.read_sql_query(query, self.conn)

        except EvidenceMissingError:
            self.log.info('Microsoft.ListSync.Thumbnails.db does not exist')
            self.df = pd.DataFrame()

        except EvidenceError as e:
            self.log.error(f'Unable to open {db_file}. {e}')
            self.df = pd.DataFrame()

        except Exception as e:
            self.log.error(f'Unable to parse {db_file}. {e}')
            if evidence is not None:
                get_ledger().record_failure(db_file, 'parse_error', str(e))
            self.df = pd.DataFrame()

        finally:
            if evidence is not None:
                evidence.close()

        return ParseResult(
            self.df
        )

    def load_csv(self, saved_data):
        if isinstance(saved_data, str):
            self.df = pd.read_csv(saved_data, dtype=str)
        else:
            self.df = pd.read_csv(
                io.BytesIO(saved_data),
                dtype=str
            )

        self.df["thumbnail"] = self.df["thumbnail"].apply(
            lambda x: base64.b64decode(x)
            if pd.notna(x)
            else None
        )

        return ParseResult(
            self.df
        )
