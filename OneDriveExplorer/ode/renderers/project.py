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
import base64
import csv
import os
import re
import tempfile
import zipfile
from dataclasses import dataclass
from io import TextIOWrapper
from PIL import ImageTk, Image
import pandas as pd
import logging

log = logging.getLogger(__name__)


def _progress_gui(total, count, pb, value_label, status=False):
    """Legacy project-load progress without importing the broad ode.utils module."""
    if not total:
        return
    value = round(100.0 * count / float(total), 1)
    if pb['value'] != 100:
        pb['value'] = value
        value_label['text'] = f"{status} {value}%"



def load_images(zip_name):
    s_image = {}

    try:
        with zipfile.ZipFile(zip_name, "r") as archive:
            filenames = archive.namelist()

            filtered_list = [
                item
                for item in filenames
                if item.startswith("Images/")
                and not item.endswith("/")
                and os.path.basename(item).startswith("pyimage")
                and item.lower().endswith(".png")
            ]

            # Sort by the number in pyimage#
            sorted_list = sorted(
                filtered_list,
                key=lambda x: int(
                    os.path.splitext(
                        os.path.basename(x)
                    )[0][7:]
                )
            )

            for img in sorted_list:
                with archive.open(img) as data:
                    image = Image.open(data)
                    image.load()

                    photo = ImageTk.PhotoImage(image)

                    # pyimage68, pyimage69, etc.
                    image_name = os.path.splitext(
                        os.path.basename(img)
                    )[0]

                    s_image[image_name] = photo

            return s_image

    except Exception as e:
        log.error(
            f"Error loading images from "
            f"{zip_name.split('/')[-1]}. {e}"
        )
        return {}


def _saved_tree_image_name(value):
    """Return the historical Tk image name stored in a project tree row.

    Treeview image values are serialized by ``csv.writer`` as tuple/list-like
    strings such as ``('pyimage129',)``.  Older project files may contain an
    empty tuple or, in some cases, a plain image name.  Project loading should
    not depend on a particular representation.
    """
    if value is None:
        return ""

    parsed = value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return ""
        try:
            parsed = ast.literal_eval(text)
        except (ValueError, SyntaxError):
            parsed = text

    if isinstance(parsed, str):
        return parsed

    try:
        for name in parsed:
            if name:
                return str(name)
    except TypeError:
        pass
    return ""


def _resolve_project_image(value, image_cache):
    """Resolve a saved Tk image name to the recreated project PhotoImage.

    Tk's automatically assigned ``pyimage#`` names are process-local.  A PNG
    stored as ``Images/pyimage129.png`` may be recreated as ``pyimage214`` in
    a later ODE session.  Returning the actual PhotoImage object from the
    project cache lets Tk use the new live name while preserving the image.

    Images that were not archived (the application's persistent base images)
    retain their saved name for backwards compatibility with existing project
    files.  If such a name is no longer present, ``load_project`` retries the
    row without an image instead of aborting the whole project load.
    """
    image_name = _saved_tree_image_name(value)
    if not image_name:
        return "", ""

    if image_cache and image_name in image_cache:
        return image_cache[image_name], image_name

    return image_name, image_name


def _insert_project_tree_row(tv, row, tags, image_cache):
    """Insert one restored Treeview row with resilient image handling."""
    image, saved_image_name = _resolve_project_image(row.get('image'), image_cache)
    values = tuple(ast.literal_eval(row['values']))
    kwargs = dict(
        iid=row['iid'],
        text=row['text'],
        image=image,
        values=values,
        open=row['open'],
        tags=tags,
    )

    try:
        tv.insert(row['parent'], row['index'], **kwargs)
    except Exception as exc:
        # Older project files intentionally did not archive ODE's base images.
        # If one of those historical Tk names no longer exists in this build,
        # keep the evidence row and only omit its icon.
        if saved_image_name and "image" in str(exc).lower() and "doesn't exist" in str(exc).lower():
            log.warning(
                "Project image %s is unavailable; restoring item %s without its icon.",
                saved_image_name,
                row.get('iid', ''),
            )
            kwargs['image'] = ''
            tv.insert(row['parent'], row['index'], **kwargs)
            return
        raise


def load_project(
    zip_name,
    q,
    stop_event,
    tv,
    file_items,
    fus,
    file_usage_frame,
    pb,
    value_label,
    image_cache=None,
):
    try:
        with zipfile.ZipFile(zip_name, 'r') as archive:
            filenames = archive.namelist()
            pb.configure(mode='determinate')
            pb.start()
            filenames = [item for item in filenames if not item.startswith('Images/')]

            for filename in filenames:
                with archive.open(filename) as data:
                    arc_name = archive.filename.split('/')[-1]
                    log.info(f'Importing {filename} from {arc_name} project.')
                    detach_items = ['fileStatus', 'inRecycleBin']

                    if '_OneDrive.csv' in filename:
                        value_label['text'] = "Gathering metadata. Pleas wait..."
                        count = 0
                        send_data = []
                        df = pd.read_csv(data, low_memory=False, quotechar='"')
                        # Project tree CSV values are serialized object data.
                        # Convert to object dtype before replacing NaN so newer
                        # pandas versions do not warn about writing strings into
                        # inferred numeric columns.
                        df = df.astype(object).where(pd.notna(df), '')
                        total = len(df)

                        for row in df.to_dict('records'):
                            count += 1
                            try:
                                tags = ast.literal_eval(row['tags'])
                            except Exception:
                                tags = row['tags']
                            try:
                                _insert_project_tree_row(tv, row, tags, image_cache)
                            except Exception as e:
                                log.error(f'Unable to load {zip_name}. The following error has occured: {e}')
                                q.put(['done'])
                                return
                            if any(any(detach_item in sub for sub in tv.item(row['iid'])["values"]) for detach_item in detach_items):
                                file_items[row['parent']].append(row['iid'])
                                tv.detach(row['iid'])
                            if count % 20 == 0:
                                _progress_gui(total, count, pb, value_label, status=f'Importing {filename} from {arc_name} project.')

                    if '_FileUsageSync.csv' in filename:
                        value_label['text'] = f'Importing {filename} from {arc_name} project.'
                        pb.configure(mode='indeterminate')
                        pb.start()
                        fus.load_csv(data)
                        file_usage_frame.set_data(fus.df_data, filename.removesuffix("_FileUsageSync.csv"))
                        fus.df_data = pd.DataFrame()

                    if '_logs.csv' in filename:
                        value_label['text'] = f'Importing {filename} from {arc_name} project.'
                        pb.configure(mode='indeterminate')
                        pb.start()
                        send_data = []
                        df = pd.read_csv(data, dtype=str)
                        send_data.append(filename)
                        send_data.append(df)
                        q.put(send_data)

                    if '_thumbnails.csv' in filename:
                        value_label['text'] = f'Importing {filename} from {arc_name} project.'
                        pb.configure(mode='indeterminate')
                        pb.start()
                        send_data = []
                        send_data.append(filename)
                        send_data.append(data.read())
                        q.put(send_data)
                        

    except Exception as e:
        log.error(f'Error importing {zip_name.split("/")[-1]}. {e}')

    q.put(['done'])



@dataclass
class ProjectTreeFile:
    """CSV rows for one top-level OneDrive tree in a project snapshot."""

    filename: str
    rows: list


@dataclass
class ProjectSnapshot:
    """Tk-free project state that can be serialized safely on a worker thread."""

    tree_files: list
    images: list
    file_usage: list
    thumbnails: object
    logs: list


def _image_number(name):
    match = re.fullmatch(r"pyimage(\d+)", str(name))
    if not match:
        return None
    return int(match.group(1))


def _tree_image_names(item):
    """Return Tk image names referenced by a Treeview item image value."""
    value = item.get("image", ())
    if isinstance(value, str):
        return re.findall(r"pyimage\d+", value)
    try:
        return [str(name) for name in value if str(name).startswith("pyimage")]
    except TypeError:
        return []


def _unique_archive_name(filename, used_names, file_count):
    """Match the legacy project duplicate-name behavior without archive.namelist()."""
    if filename not in used_names:
        used_names.add(filename)
        return filename, file_count

    stem, suffix = filename.rsplit('_', 1) if '_' in filename else (filename, '')
    while True:
        if suffix:
            candidate = f'{stem}({file_count})_{suffix}'
        else:
            candidate = f'{stem}({file_count})'
        file_count += 1
        if candidate not in used_names:
            used_names.add(candidate)
            return candidate, file_count


def snapshot_project_steps(
    tv, file_items, user_logs, root, fus, odt, progress=None, batch_size=1000
):
    """Yield between bounded chunks while capturing Tk-owned project state.

    Project snapshotting has to run on Tk's owner thread.  Yielding every
    ``batch_size`` tree items lets the caller return to Tk's event loop so an
    indeterminate progress bar and window repaints remain responsive instead
    of appearing frozen during a large profile snapshot.
    """
    if progress is not None:
        try:
            progress.status("Preparing project for save. Please wait....")
        except Exception:
            pass

    batch_size = max(100, int(batch_size))
    tree_files = []
    referenced_images = set()
    file_count = 1
    used_tree_names = set()
    processed_since_yield = 0

    def item_row(iid, parent=None):
        item = tv.item(iid)
        referenced_images.update(_tree_image_names(item))
        return [
            tv.parent(iid) if parent is None else parent,
            'end',
            iid,
            item.get('text', ''),
            item.get('image', ()),
            item.get('values', ()),
            item.get('open', 0),
            item.get('tags', ()),
        ]

    def append_row(rows, iid, parent=None):
        nonlocal processed_since_yield
        rows.append(item_row(iid, parent=parent))
        processed_since_yield += 1

    for root_iid in tv.get_children(''):
        text = str(tv.item(root_iid).get('text', ''))
        base = text.split('.')[0][1:]
        filename = f'{base}_OneDrive.csv'
        filename, file_count = _unique_archive_name(
            filename, used_tree_names, file_count
        )

        rows = []
        stack = [(root_iid, None, False)]
        while stack:
            iid, parent_override, is_detached = stack.pop()
            append_row(rows, iid, parent=parent_override if is_detached else None)

            if not is_detached:
                children = list(tv.get_children(iid))
                for child in reversed(children):
                    stack.append((child, None, False))
                detached = list(file_items.get(iid, ()))
                for child in reversed(detached):
                    stack.append((child, iid, True))

            if processed_since_yield >= batch_size:
                processed_since_yield = 0
                yield None

        tree_files.append(ProjectTreeFile(filename=filename, rows=rows))

    available = root.tk.call('image', 'names')
    if isinstance(available, str):
        available = root.tk.splitlist(available)
    available = {str(name) for name in available}

    # Persist exactly the images referenced by the saved Treeview.  Tk's
    # pyimage numbering is process-local and can change as GUI resources are
    # added/reordered, so no numeric range should be assumed to be a stable
    # built-in image set.  Referenced-only persistence also avoids saving
    # unrelated thumbnail/dialog PhotoImages created later in the session.
    image_names = []
    for name in referenced_images:
        if name not in available:
            log.warning('Unable to snapshot missing Treeview image %s', name)
            continue
        number = _image_number(name)
        if number is not None:
            image_names.append((number, str(name)))
    image_names.sort()

    images = []
    if image_names:
        if progress is not None:
            try:
                progress.status("Preparing project images. Please wait....")
            except Exception:
                pass
        with tempfile.TemporaryDirectory() as temp_dir:
            png_path = os.path.join(temp_dir, 'image.png')
            for index, (_, image_name) in enumerate(image_names, 1):
                try:
                    root.tk.call(image_name, 'write', png_path, '-format', 'png')
                    with open(png_path, 'rb') as handle:
                        images.append((f'Images/{image_name}.png', handle.read()))
                except Exception as exc:
                    log.warning('Unable to snapshot %s: %s', image_name, exc)
                if index % 8 == 0:
                    yield None

    file_usage = []
    if fus:
        for filename, records in fus.items():
            if records is None or records.empty:
                continue
            file_usage.append((f'{filename}_FileUsageSync.csv', records))

    logs = []
    for key, value in user_logs.items():
        try:
            dataframe = getattr(value, "_ode_source_dataframe", value.model.df)
        except Exception:
            continue
        logs.append((key, dataframe))

    thumbnails = odt if isinstance(odt, pd.DataFrame) else pd.DataFrame()

    return ProjectSnapshot(
        tree_files=tree_files,
        images=images,
        file_usage=file_usage,
        thumbnails=thumbnails,
        logs=logs,
    )


def snapshot_project(tv, file_items, user_logs, root, fus, odt, progress=None):
    """Synchronous compatibility wrapper around :func:`snapshot_project_steps`."""
    steps = snapshot_project_steps(
        tv, file_items, user_logs, root, fus, odt, progress=progress
    )
    while True:
        try:
            next(steps)
        except StopIteration as done:
            return done.value


def _progress_chunk_size(row_count):
    """Use bounded chunks so large CSV members report progress without chatter."""
    if row_count <= 0:
        return 1
    return max(500, min(10000, (row_count + 99) // 100))


def _write_dataframe(archive, filename, dataframe, advance=None, status='', **kwargs):
    """Stream a DataFrame into ZIP while reporting row-level progress."""
    row_count = len(dataframe)
    chunk_size = _progress_chunk_size(row_count)
    with archive.open(filename, 'w') as raw:
        with TextIOWrapper(raw, encoding='utf-8', newline='') as text:
            if row_count == 0:
                dataframe.to_csv(text, index=False, **kwargs)
                if advance is not None:
                    advance(1, status)
                return

            first = True
            for start in range(0, row_count, chunk_size):
                end = min(start + chunk_size, row_count)
                dataframe.iloc[start:end].to_csv(
                    text, index=False, header=first, **kwargs
                )
                first = False
                if advance is not None:
                    advance(end - start, status)


def _write_thumbnail_dataframe(
    archive, filename, dataframe, advance=None, status=''
):
    """Encode and write thumbnails in chunks without mutating the live frame."""
    row_count = len(dataframe)
    chunk_size = _progress_chunk_size(row_count)
    with archive.open(filename, 'w') as raw:
        with TextIOWrapper(raw, encoding='utf-8', newline='') as text:
            if row_count == 0:
                dataframe.to_csv(text, index=False)
                if advance is not None:
                    advance(1, status)
                return

            first = True
            for start in range(0, row_count, chunk_size):
                end = min(start + chunk_size, row_count)
                chunk = dataframe.iloc[start:end].copy()
                if 'thumbnail' in chunk.columns:
                    chunk['thumbnail'] = chunk['thumbnail'].map(
                        lambda value: base64.b64encode(value).decode('ascii')
                        if isinstance(value, bytes)
                        else value
                    )
                chunk.to_csv(text, index=False, header=first)
                first = False
                if advance is not None:
                    advance(end - start, status)


def _write_tree_csv(archive, tree_file, advance=None, status=''):
    row_count = len(tree_file.rows)
    chunk_size = _progress_chunk_size(row_count)
    with archive.open(tree_file.filename, 'w') as raw:
        with TextIOWrapper(raw, encoding='utf-8', newline='') as text:
            writer = csv.writer(text)
            writer.writerow([
                'parent', 'index', 'iid', 'text', 'image',
                'values', 'open', 'tags', 'meta',
            ])
            if row_count == 0:
                if advance is not None:
                    advance(1, status)
                return
            for start in range(0, row_count, chunk_size):
                end = min(start + chunk_size, row_count)
                writer.writerows(tree_file.rows[start:end])
                if advance is not None:
                    advance(end - start, status)


def _work_units(dataframe):
    try:
        return max(1, len(dataframe))
    except TypeError:
        return 1


def save_project(snapshot, zip_name, progress=None):
    """Serialize a :class:`ProjectSnapshot` with smooth weighted progress."""
    used_names = set()
    file_count = 1
    thumbnail_pending = (
        isinstance(snapshot.thumbnails, pd.DataFrame)
        and not snapshot.thumbnails.empty
    )
    total = (
        len(snapshot.images)
        + sum(max(1, len(tree_file.rows)) for tree_file in snapshot.tree_files)
        + sum(_work_units(records) for _, records in snapshot.file_usage)
        + sum(_work_units(dataframe) for _, dataframe in snapshot.logs)
        + (_work_units(snapshot.thumbnails) if thumbnail_pending else 0)
    )
    total = max(total, 1)
    completed = 0

    def advance(amount, status):
        nonlocal completed
        completed = min(total, completed + max(0, int(amount)))
        if progress is not None:
            try:
                progress(total, completed, status)
            except Exception:
                pass

    archive_name = os.path.basename(zip_name)

    try:
        with zipfile.ZipFile(
            zip_name,
            'w',
            compression=zipfile.ZIP_STORED,
            allowZip64=True,
        ) as archive:
            image_status = f'Saving project images to {archive_name}.'
            for arcname, png_data in snapshot.images:
                archive.writestr(arcname, png_data)
                used_names.add(arcname)
                advance(1, image_status)

            for tree_file in snapshot.tree_files:
                filename, file_count = _unique_archive_name(
                    tree_file.filename, used_names, file_count
                )
                if filename != tree_file.filename:
                    tree_file = ProjectTreeFile(filename, tree_file.rows)
                log.info('Saving %s to %s.', filename, zip_name)
                status = f'Saving {filename} to {archive_name}.'
                _write_tree_csv(
                    archive, tree_file, advance=advance, status=status
                )

            for filename, records in snapshot.file_usage:
                filename, file_count = _unique_archive_name(
                    filename, used_names, file_count
                )
                log.info('Saving %s to %s.', filename, zip_name)
                status = f'Saving {filename} to {archive_name}.'
                _write_dataframe(
                    archive, filename, records, advance=advance, status=status
                )

            if thumbnail_pending:
                filename, file_count = _unique_archive_name(
                    '_thumbnails.csv', used_names, file_count
                )
                log.info('Saving %s to %s.', filename, zip_name)
                status = f'Saving {filename} to {archive_name}.'
                _write_thumbnail_dataframe(
                    archive, filename, snapshot.thumbnails,
                    advance=advance, status=status,
                )

            for key, dataframe in snapshot.logs:
                filename, file_count = _unique_archive_name(
                    key, used_names, file_count
                )
                log.info('Saving %s to %s.', filename, zip_name)
                status = f'Saving {filename} to {archive_name}.'
                _write_dataframe(
                    archive,
                    filename,
                    dataframe,
                    advance=advance,
                    status=status,
                    escapechar='\\',
                )

        if completed < total:
            advance(total - completed, f'Saving project to {archive_name}.')

    except Exception:
        log.exception('Error saving %s', zip_name)
        raise

