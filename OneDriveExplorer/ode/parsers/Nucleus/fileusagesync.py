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

import ast
import logging
import os
import pandas as pd
from ode.evidence import EvidenceError, EvidenceMissingError, get_ledger, open_sqlite_evidence
import json


class SQLiteTableExporter:
    def __init__(self, db_path=None):
        self.log = logging.getLogger(__name__)
        self.db_path = db_path
        self.conn = None
        self.json_data = []
        self.df_data = pd.DataFrame()
        self.tc_data = pd.DataFrame()
        self.qa_data = pd.DataFrame()
        self.rf_data = pd.DataFrame()

    def set_db_path(self, db_path):
        self.db_path = db_path

    @staticmethod
    def _decode_json(value):
        # First, decode the double-escaped string, then parse the JSON.
        return json.loads(value.encode().decode('unicode_escape'))

    def parse_json(self, value):
        # needs work
        try:
            return self._decode_json(value)
        except Exception as e:
            self.log.error("JSON parse error: %s", e)
            return None

    def _database_file(self):
        """Path of the database: db_path may be the file itself or its folder."""
        if os.path.isdir(self.db_path):
            return os.path.join(self.db_path, 'Microsoft.FileUsageSync.db')
        return self.db_path

    def nest_dict(self, flat_dict):
        nested = {}
        for flat_key, value in flat_dict.items():
            keys = flat_key.split('.')
            d = nested
            for key in keys[:-1]:
                d = d.setdefault(key, {})
            d[keys[-1]] = value
        return nested

    def load_data(self, saved_data):
        self.json_data = saved_data
        self.df_data = pd.json_normalize(saved_data)

    def load_csv(self, saved_data):
        self.df_data = pd.read_csv(saved_data)

        column = 'file.AllExtensions.SharingHistory.Instances'

        if column in self.df_data.columns:
            self.df_data[column] = self.df_data[column].apply(
                lambda x: ast.literal_eval(x) if pd.notna(x) else x
            )

        self.json_data = [self.nest_dict(row.dropna().to_dict()) for _, row in self.df_data.iterrows()]

    def _read_formatted(self, table, column):
        """Read one JSON column from a verified copy of Microsoft.FileUsageSync.db.

        Returns the parsed JSON objects, or None if the table could not be read.
        """
        if not self.db_path:
            self.log.error("Database path not set. Use set_db_path() first.")
            return None

        db_file = self._database_file()
        evidence = None
        try:
            evidence = open_sqlite_evidence(db_file)
            self.conn = evidence.connection
            df = pd.read_sql_query(f"SELECT {column} FROM {table}", self.conn)
            parsed = []
            failed = 0
            for value in df[column]:
                if value is None:
                    # NULL cells hold nothing to decode; they are not failures.
                    continue
                try:
                    decoded = self._decode_json(value)
                except Exception as e:
                    failed += 1
                    self.log.error("JSON parse error: %s", e)
                    continue
                if decoded is not None:
                    parsed.append(decoded)
            if failed:
                # Rows that could not be decoded are left out of the results;
                # say so instead of dropping them silently.
                message = f'{table}: {failed} of {len(df)} rows could not be decoded and are not shown'
                self.log.error(f'{db_file}: {message}')
                get_ledger().record_failure(db_file, 'parse_error', message)
            return parsed

        except EvidenceMissingError:
            self.log.info('Microsoft.FileUsageSync.db does not exist')

        except EvidenceError as e:
            self.log.error(f'Unable to open {db_file}. {e}')

        except Exception as e:
            self.log.error(f'Unable to parse {table} in {db_file}. {e}')
            if evidence is not None:
                get_ledger().record_failure(db_file, 'parse_error', f'{table}: {e}')

        finally:
            if evidence is not None:
                evidence.close()

        return None

    def get_recent_files_formatted_spo(self):
        parsed_jsons = self._read_formatted("recent_files_formatted_spo", "FormattedValue")
        if parsed_jsons is not None:
            self.json_data = parsed_jsons
            self.df_data = pd.json_normalize(parsed_jsons)

    def get_top_collaborators(self):
        parsed_jsons = self._read_formatted("top_collaborators", "FormattedValue")
        if parsed_jsons is not None:
            self.json_data = parsed_jsons
            self.tc_data = pd.json_normalize(parsed_jsons)

    def get_quick_access_formatted(self):
        parsed_jsons = self._read_formatted("quick_access_formatted", "FormattedValue")
        if parsed_jsons is not None:
            self.json_data = parsed_jsons
            self.qa_data = pd.json_normalize(parsed_jsons)

    def get_recommended_files(self):
        parsed_jsons = self._read_formatted("recommended_files", "file")
        if parsed_jsons is not None:
            self.json_data = parsed_jsons
            self.rf_data = pd.json_normalize(parsed_jsons)
