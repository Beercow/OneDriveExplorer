# OneDriveExplorer

OneDriveExplorer is a digital forensics tool for reconstructing and examining Microsoft OneDrive data from local client artifacts. It is available as both a command-line application and a Tkinter GUI.

OneDriveExplorer can parse legacy `<UserCid>.dat` / `<UserCid>.dat.previous` files, current OneDrive SQLite databases, OneDrive ODL diagnostic logs, registry and recycle-bin artifacts, FileUsageSync data, thumbnail metadata, and related OneDrive client databases. The GUI combines these sources into a navigable OneDrive view with search, log correlation, filtering, project persistence, and additional forensic data views.

> OneDrive ODL parsing is heavily based on the work of Yogesh Khatri: [ydkhatri/OneDrive](https://github.com/ydkhatri/OneDrive).

## Highlights

- Reconstruct OneDrive file and folder structures from legacy DAT and current SQLite artifacts.
- Parse Personal and Business OneDrive profiles.
- Correlate NTUSER.DAT mount-point information and `$Recycle.Bin` artifacts.
- Parse OneDrive ODL logs (`.odl`, `.odlgz`, `.odlsent`, `.aodl`).
- Deobfuscate ODL content when `ObfuscationStringMap.txt`, `general.keystore`, and/or `vault.keystore` are available.
- Decode ODL parameters with CStruct definitions and preserve partially decoded data.
- Parse Microsoft.ListSync.db, Microsoft.FilesOnDemand.db, Microsoft.FileUsageSync.db, Microsoft.ListSync.Thumbnails.db, SyncEngineDatabase.db, and SafeDelete.db artifacts.
- Display FileUsageSync and thumbnail information by profile.
- Search across OneDrive data and correlate auxiliary results back to the original OneDrive tree item.
- Save and reload projects without reparsing the original evidence.
- Export parsed results to CSV, JSON, and HTML.
- Use configurable fonts and `ttkthemes` skins throughout the GUI, including PandasTable-based log views.

## Supported artifacts

| Artifact | Purpose |
| --- | --- |
| `<UserCid>.dat` / `<UserCid>.dat.previous` | Legacy OneDrive metadata |
| `SyncEngineDatabase.db` | Current OneDrive sync metadata |
| `SafeDelete.db` | OneDrive deletion metadata |
| `Microsoft.ListSync.db` | SharePoint/ListSync metadata |
| `Microsoft.FilesOnDemand.db` | Files On-Demand metadata |
| `Microsoft.FileUsageSync.db` | Recent/file-usage information |
| `Microsoft.ListSync.Thumbnails.db` | Thumbnail metadata and images |
| `NTUSER.DAT` | Mount-point and account correlation |
| `$Recycle.Bin` | Deleted-item correlation |
| `.odl`, `.odlgz`, `.odlsent`, `.aodl` | OneDrive diagnostic logs |

## Common artifact locations

### Windows

OneDrive settings:

```text
%LOCALAPPDATA%\Microsoft\OneDrive\settings\Personal
%LOCALAPPDATA%\Microsoft\OneDrive\settings\Business1
...
%LOCALAPPDATA%\Microsoft\OneDrive\settings\Business9
```

OneDrive logs:

```text
%LOCALAPPDATA%\Microsoft\OneDrive\logs\Personal
%LOCALAPPDATA%\Microsoft\OneDrive\logs\Business1
...
%LOCALAPPDATA%\Microsoft\OneDrive\logs\Business9
```

Other useful sources include the user's `NTUSER.DAT`, `$Recycle.Bin`, and OneDrive/ListSync database directories beneath the user's profile.

### macOS acquisition locations

OneDrive settings and logs may also be collected from macOS systems, including:

```text
/Users/<username>/Library/Application Support/OneDrive
/Users/<username>/Library/Logs/OneDrive
```

OneDriveExplorer itself is Windows-focused and uses Windows-specific APIs in portions of the application.

## Installation

Prebuilt executables are recommended for most users and are available from the [Releases](https://github.com/Beercow/OneDriveExplorer/releases) page.

For a source checkout:

```bash
git clone https://github.com/Beercow/OneDriveExplorer.git
cd OneDriveExplorer/OneDriveExplorer
python -m pip install -r requirements.txt
```

Launch the GUI with:

```bash
python OneDriveExplorer_GUI.py
```

or display the CLI options with:

```bash
python OneDriveExplorer.py -h
```

> `pytsk3` and `quickxorhash` may require a compiler when installed from source.

## Command line

The current CLI uses long-form arguments. Run without arguments or use `-h` to display the full option list.

```bash
OneDriveExplorer.exe -h
```

### Parse a OneDrive profile

```bash
OneDriveExplorer.exe --PROFILE "%LOCALAPPDATA%\Microsoft\OneDrive" --csv --json --output-dir "C:\Temp\ODE"
```

A profile run can also include discovered ODL folders by adding a bare `--LOGS` switch:

```bash
OneDriveExplorer.exe --PROFILE "%LOCALAPPDATA%\Microsoft\OneDrive" --LOGS --csv --output-dir "C:\Temp\ODE"
```

### Parse individual artifacts

```bash
OneDriveExplorer.exe --SYNC_ENGINE "C:\Evidence\SyncEngineDatabase.db" --csv
```

Other individual-input switches include:

```text
--SETTINGS_DAT
--SYNC_ENGINE
--SAFE_DEL
--LIST_SYNC
--FILES_ON_DEMAND
--FILE_USAGE_SYNC
--LIST_SYNC_THUMBNAILS
```

Only one primary source mode is used at a time: `--LIVE`, `--PROFILE`, `--LOGS <path>`, or the individual database/settings inputs.

### Registry and Recycle Bin correlation

```bash
OneDriveExplorer.exe --PROFILE "C:\Evidence\OneDrive" \
    --REG_HIVE "C:\Evidence\NTUSER.DAT" \
    --RECYCLE_BIN "C:\Evidence\$Recycle.Bin" \
    --csv
```

`--RECYCLE_BIN` requires `--REG_HIVE`.

### Parse ODL logs

```bash
OneDriveExplorer.exe --LOGS "C:\Evidence\OneDrive\logs\Business1" --csv --output-dir "C:\Temp\ODE"
```

ODL process-parallelism can be controlled with:

```text
--odl-workers AUTO|N
--odl-parallel auto|on|off
```

The default `auto` mode selects a worker strategy from the available CPU, memory, and discovered ODL workload.

### Output options

```text
--output-dir <directory>
--recover-wal            also recover older and deleted rows from -wal files
--work-dir <directory>   existing folder for temporary database copies (default: system temp)
--csv
--html
--json
--pretty
```

### CStruct and diagnostic options

```text
--clist              List/validate available CStruct definitions
--cstructs <path>    Use an alternate CStruct directory
--sync               Download the latest CStruct definitions from Beercow/ODEFiles
--debug              Enable DEBUG/INFO logging and save OneDriveExplorerMessages_*.log
--guids              Generate 10 GUIDs for CStruct development
```

CStruct definitions are maintained separately in [Beercow/ODEFiles](https://github.com/Beercow/ODEFiles).

### Example exports

#### JSON

![JSON output](./Images/json.png)

#### CSV

![CSV output](./Images/csv.png)

#### HTML

![HTML output](./Images/html.png)

## GUI

The GUI provides an Explorer-style workflow for examining parsed OneDrive data. The primary view contains the folder hierarchy, file view, details view, and correlated log information.

![OneDriveExplorer GUI](./Images/OneDriveExplorer_Interface.png)

### Loading evidence

The GUI supports:

- live-system collection/parsing;
- complete OneDrive profile loading;
- individual DAT/SQLite artifacts;
- saved CSV/JSON data;
- ODL log folders;
- NTUSER.DAT and `$Recycle.Bin` correlation;
- multiple OneDrive profiles in the same session;
- OneDrive, Email, Meeting, Events, Chat, Notes, and SharePoint data views when those artifact families are available.

Registry/recycle-bin prompts can be bypassed with `SHIFT` or configured in Preferences.

![File menu](./Images/file_menu.png) ![Hive dialog](./Images/hive.png)

### Search and correlation

Search includes normal OneDrive records as well as FileUsageSync and thumbnail metadata. Auxiliary matches are correlated back to the original OneDrive tree item so normal selection, details, and navigation continue to work.

![Search](./Images/search.png)

### OneDrive log tabs

When ODL parsing is enabled, each loaded profile receives its own log tab.

![ODL logs](./Images/odl.png)

Log tabs include:

- quick text filtering;
- stable column sorting;
- nested structured filters using `And`, `Or`, `Not And`, and `Not Or`;
- a Timeline Explorer-style filter bar;
- a visual Filter Editor;
- per-column **Values** and **Text Filters** dialogs;
- searchable distinct-value lists with `(All)` and `(Blanks)` handling;
- filter removal from individual chips or an entire expression;
- theme-aware PandasTable rendering.

Header value selections and the Filter Editor use the same underlying filter expression, so filters stay synchronized across the UI.

### ODL CStruct recovery

OneDriveExplorer preserves useful data even when a CStruct definition does not describe the complete parameter payload.

A successful CStruct that leaves additional bytes is reported in `Schema_Match`, for example:

```text
Partial schema: 135/322 bytes consumed; 187 raw tail byte(s) exposed
```

If a CStruct raises `EOFError`, OneDriveExplorer attempts prefix recovery so completely decoded fields before the failure can still be retained.

Both cases can expose remaining data in the dedicated `RAW_REMAINDER_HEX` column. The GUI displays that data as a 16-byte-wide offset/hex/ASCII view:

```text
Offset(h)  00 01 02 03 04 05 06 07 08 09 0A 0B 0C 0D 0E 0F  Decoded text
00000000   08 00 00 00 44 6F 63 75 6D 65 6E 74 20 00 00 00  ....Document ...
00000010   65 36 66 30 37 34 31 37 62 30 66 64 34 35 37 39  e6f07417b0fd4579
```

### Themes and fonts

The GUI supports `ttkthemes` skins and user-selectable fonts. PandasTable-based Log tabs are synchronized with the active ttk theme, including table cells, column headers, row numbers, selection colors, and the raw-hex viewer.

![Skins](./Images/skins.png)

### Projects

Projects can preserve parsed OneDrive trees, log DataFrames, FileUsage data, thumbnail data, and required images so an investigation can be reopened without reparsing the original artifacts.

![Project menu](./Images/project.png)

### Messages and diagnostics

The Messages dialog provides access to application messages and allows them to be cleared or exported.

![Message indicator](./Images/message_indicator.png)

![Messages](./Images/message.png)

## Forensic behavior

- SQLite evidence databases are never opened in place. Opening a WAL-mode database directly, even read-only, can create or rewrite its `-shm` file and so change the evidence folder. Instead, each database and its `-wal`, `-shm` and `-journal` files are hashed (SHA-256), copied to a private working folder in the system temp directory, checked against the source hashes, and only the copy is opened read-only. The source files are hashed again after copying; if they changed (for example on a live system) the database is not parsed and the problem is reported. Working copies are deleted after parsing.
- Data held only in the `-wal` file (recent changes not yet checkpointed into the main database) is included in the results.
- With `--recover-wal`, older page versions still in each `-wal` file are also decoded, and rows that differ from the current database are written to `OneDriveExplorer_wal_recovered.csv`; see [Recovering rows from WAL files](#recovering-rows-from-wal-files).
- If a database has a `-journal` file (a rollback journal left by an interrupted transaction), the working copy is opened writable so SQLite can roll the interrupted transaction back, and then made query-only. Only the copy is changed; the manifest notes that this was done.
- Working copies go in the system temp folder, or in an existing folder given with `--work-dir`. A working folder inside the folder that holds the evidence is refused before anything is created, and reported.
- Every export folder gets `OneDriveExplorer_evidence_manifest.json` and `.csv`, listing each SQLite input file with its path, size, SHA-256, modification time, verification status and, for `-wal` files, page size and frame count. The manifest covers the SQLite databases only; DAT settings, ODL logs, keystores, `NTUSER.DAT` and `$Recycle.Bin` inputs are not listed yet.
- Read, verification and parse failures (including rows that could not be decoded) are recorded in the manifest with a reason. A database that is simply absent from a profile is listed as `missing` and is not counted as a failure. Manifest paths are absolute.
- In the GUI, evidence problems are shown in a warning when parsing finishes. *Unload all files* also clears the list of evidence, so the next export's manifest lists only what was loaded after that.
- The command line exits with code `1` when any evidence problem was recorded and prints the problems (the manifest is also written if parsing stops with an unexpected error), and with code `2` when an input named with `--SYNC_ENGINE`, `--SAFE_DEL` or the other individual-input switches does not exist. `--FILE_USAGE_SYNC` and `--LIST_SYNC_THUMBNAILS` accept either the database file, under any name, or the folder that holds it.
- ODL CStruct parsing is bounded to each record's parameter buffer so recovery/remainder handling cannot consume the next ODL record.
- Registry and recycle-bin sources are used for correlation rather than modifying source data.
- GUI background parsing and serialization are separated from Tk widget updates to keep long-running work responsive and thread-safe.

### Recovering rows from WAL files

A `-wal` file keeps every version of a page written since it was last reset, not only the newest. SQLite shows only the newest committed version; the older ones can hold rows that have since been changed or deleted. `--recover-wal` decodes those older versions from the verified working copy and compares each row with the current database:

| `row_state` | Meaning |
| --- | --- |
| `older_version` | The row still exists, with different values now |
| `not_in_current` | No row with that rowid exists now (deleted, or moved) |
| `unmatched` | The row could not be tied to one table; values are listed as `col0`, `col1`, ... |
| `not_compared` | The current row could not be read, so the row is listed without a judgement |

Rows identical to the current database are counted in the manifest (once per distinct row) but not listed. Values lost to unread overflow pages are not compared, so a large row is not reported just because part of it could not be read. Each recovered row records:

- `frame_states`: `committed_superseded` (committed and visible, later replaced), `superseded_within_transaction` (written and then rewritten inside one transaction, so never visible to a reader), `uncommitted` (written by a transaction that never committed) or `outside_valid_chain` (left from an earlier WAL generation or after a checksum failure: the least certain);
- `table_match`, strongest first: `page_and_shape` (the page belongs to that table now, the record has the same number of columns and every value fits the column types), `page_shorter_record` (as before but with fewer values, as for rows written before a column was added), `shape_only` (exactly one table has that number of columns with fitting types) or `unknown` (the row is listed as `unmatched`). A page that has been reused by another table does not get a page match for the old rows when their values do not fit;
- the frame and page numbers, the database and WAL paths with their SHA-256, and `truncated` when part of the row was on overflow pages that were not read (those values are empty);
- `undecodable_text` when some text was not valid in the database's encoding. Those values are given as hex bytes (`x'...'`), never altered. Blobs are also given as hex.

In the CSV, a table name that starts with `=`, `+`, `-`, `@`, a tab or a carriage return gets a leading `'` so spreadsheet programs show it as text instead of running it as a formula. The unaltered name is in the database's schema.

The schema table `sqlite_master` is included, so dropped tables and changed definitions can show up; it is matched only by its own pages, never by shape. Tables declared `WITHOUT ROWID` are not decoded. The manifest lists, for each WAL, how many frames there were in each state (committed and superseded, superseded within a transaction, uncommitted, outside the valid chain), and how many cells were decoded and undecodable, and how many rows were reported or could not be compared. Pages are read from the WAL one at a time, so large WAL files do not need to fit in memory.

Recovered rows are rebuilt from page images. Treat them as leads to verify against the source, not as the database as SQLite presents it.

## Development and architecture

The project has been refactored into explicit application layers:

```text
OneDriveExplorer.py ---------> CLI adapter -----> ode.services -----> ode.parsers

OneDriveExplorer_GUI.py ----> ode.gui.application
                                   |
                                   +--> ode.controllers
                                   +--> ode.views
                                   +--> ode.services -----> ode.parsers
```

Key package responsibilities:

- `ode/parsers` — forensic artifact parsing and extraction
- `ode/services` — shared CLI/GUI workflows
- `ode/controllers` — application coordination, search, log filtering, projects, theme/font state
- `ode/views` — reusable components, dialogs, panels, and tree rendering
- `ode/gui` — desktop composition, commands, resources, bindings, task dispatch
- `ode/renderers` — CSV/JSON/HTML/project serialization
- `ode/helpers` — shared helpers and third-party integration patches

See [ARCHITECTURE.md](./OneDriveExplorer/ARCHITECTURE.md) and [REFACTOR_SUMMARY.md](./OneDriveExplorer/REFACTOR_SUMMARY.md) for implementation details when those files are included in the source tree.

### Tests

Tests use small synthetic databases built at test time; no real OneDrive data is included. From the `OneDriveExplorer` folder:

```bash
python -m pip install -r requirements.txt pytest
python -m pytest tests
```

## Documentation

- [OneDriveExplorer Manual](./Docs/OneDriveExplorerManual.md)
- [Releases](https://github.com/Beercow/OneDriveExplorer/releases)
- [CStruct definitions](https://github.com/Beercow/ODEFiles)

## Credits

**Author / Maintainer**

- Brian Maloney ([@Beercow](https://github.com/Beercow))

**ODL research / parser foundation**

- Yogesh Khatri ([@ydkhatri](https://github.com/ydkhatri)) — OneDrive ODL parsing work that OneDriveExplorer's log parser is heavily based on.

**Development assistance**

- **OpenAI ChatGPT (GPT-5.6 Sol)** — used collaboratively during the 2026 development cycle for code review, refactoring, architecture design, debugging, test development, documentation, and implementation assistance across the GUI, ODL/CStruct recovery, log filtering, PandasTable integration, and project cleanup work.

All final design decisions, integration choices, testing, and project ownership remain with the OneDriveExplorer maintainer.

## License

See [LICENSE](./LICENSE).
