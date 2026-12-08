# OneDriveExplorer User Manual
 
**Manual revision:** Rev. 9  
**Manual revision date:** 2026-11-18  
**Author / Maintainer:** Brian Maloney  

## Revision history

| Date | Revision | Notes |
| --- | ---: | --- |
| 2022-11-08 | 1 | Initial manual release |
| 2022-12-07 | 2 | Updated for v2022.12.08 |
| 2023-03-10 | 3 | Updated for v2023.03.10 |
| 2023-05-05 | 4 | Updated for v2023.05.05 |
| 2023-09-07 | 5 | Updated for v2023.09.07 |
| 2023-12-13 | 6 | Updated for v2023.12.13 |
| 2024-10-31 | 7 | Updated for v2024.11.01 |
| 2025-05-13 | 8 | Updated for v2025.05.13 |
| 2026-11-18 | 9 | Rewritten for the current development build, including current SQLite support, FileUsageSync, thumbnails, project improvements, ODL/CStruct recovery, structured log filters, PandasTable theming, and the current CLI |

---

## Table of contents

1. [Introduction](#introduction)
2. [Supported evidence](#supported-evidence)
3. [Common artifact locations](#common-artifact-locations)
4. [Starting OneDriveExplorer](#starting-onedriveexplorer)
5. [GUI overview](#gui-overview)
6. [Main menus](#main-menus)
7. [Preferences](#preferences)
8. [Loading evidence](#loading-evidence)
9. [Using the OneDrive Folders view](#using-the-onedrive-folders-view)
10. [Search](#search)
11. [File and folder details](#file-and-folder-details)
12. [OneDrive ODL logs](#onedrive-odl-logs)
13. [Filtering ODL log tabs](#filtering-odl-log-tabs)
14. [ODL CStruct parsing and recovery](#odl-cstruct-parsing-and-recovery)
16. [FileUsageSync data views](#fileusagesync-data-views)
17. [Thumbnail data](#thumbnail-data)
18. [Projects](#projects)
19. [Messages and diagnostics](#messages-and-diagnostics)
20. [CStruct browser](#cstruct-browser)
21. [Themes and fonts](#themes-and-fonts)
22. [Exporting data](#exporting-data)
23. [Command-line usage](#command-line-usage)
24. [Forensic-use notes](#forensic-use-notes)
25. [Troubleshooting](#troubleshooting)
26. [Keyboard shortcuts](#keyboard-shortcuts)
27. [Credits](#credits)

---

# Introduction

OneDriveExplorer is a digital-forensics tool for reconstructing and examining Microsoft OneDrive data from local client artifacts. It is available as both a Windows GUI and a command-line application.

The application can combine information from legacy \<UserCid>.dat files, current OneDrive SQLite databases, OneDrive ODL diagnostic logs, registry data, $Recycle.Bin, FileUsageSync data, thumbnail databases, and other OneDrive client artifacts. The GUI presents this information in an Explorer-style interface with search, correlation, filtering, project persistence, and additional activity-oriented views.

OneDriveExplorer is designed for forensic examination. It does not require the original OneDrive account to be online in order to examine local artifacts.

![](./Images/OneDriveExplorer_Interface.png)

---

## Major capabilities

OneDriveExplorer can:

- reconstruct OneDrive folder/file structures from legacy DAT and current SQLite artifacts;
- parse Personal and Business profiles;
- correlate mount-point information from `NTUSER.DAT`;
- correlate deleted items from `$Recycle.Bin`;
- parse OneDrive ODL logs (`.odl`, `.odlgz`, `.odlsent`, and `.aodl`);
- deobfuscate supported ODL content when OneDrive map/keystore material is available;
- decode ODL parameters with CStruct definitions;
- preserve fields recovered before an ODL CStruct EOF condition;
- identify successful CStruct parses that leave unparsed data;
- expose unparsed bytes in a formatted `RAW_REMAINDER_HEX` view;
- parse ListSync, Files On-Demand, FileUsageSync, and thumbnail databases;
- show FileUsageSync-derived Email, Meeting, Events, Chat, Notes, and SharePoint views;
- search across OneDrive data, FileUsageSync data, and thumbnail metadata;
- correlate auxiliary search results back to the native OneDrive item when possible;
- save and reopen projects without reparsing the original source artifacts;
- export data to CSV, JSON, HTML, PNG, and PDF where supported by the active view;
- apply theme-aware fonts and `ttkthemes` skins throughout the GUI, including PandasTable-based ODL log tabs.

---

# Supported evidence

The current build supports the following major artifacts.

| Artifact | Typical use in OneDriveExplorer |
| --- | --- |
| `<UserCid>.dat` / `<UserCid>.dat.previous` | Legacy OneDrive metadata and folder reconstruction |
| `SyncEngineDatabase.db` | Current OneDrive sync metadata |
| `SafeDelete.db` | OneDrive deletion metadata |
| `Microsoft.ListSync.db` | SharePoint/ListSync metadata |
| `Microsoft.FilesOnDemand.db` | Files On-Demand metadata |
| `Microsoft.FileUsageSync.db` | Recent/file-usage and sharing/activity data |
| `Microsoft.ListSync.Thumbnails.db` | Thumbnail metadata and embedded thumbnail images |
| `NTUSER.DAT` | OneDrive mount-point and account correlation |
| `$Recycle.Bin` | Deleted-file/folder correlation |
| `.odl`, `.odlgz`, `.odlsent`, `.aodl` | OneDrive diagnostic logs |
| `ObfuscationStringMap.txt` | ODL deobfuscation support when available |
| `general.keystore` | ODL deobfuscation support when available |
| `vault.keystore` | Additional OneDrive/Vault ODL deobfuscation support when available |

The exact databases present depend on the OneDrive version, account type, enabled features, and operating-system state. Not every profile will contain every artifact.

![](./Images/profile.png)

---

# Common artifact locations

## Windows

Common OneDrive settings folders include:

```text
%LOCALAPPDATA%\Microsoft\OneDrive\settings\Personal
%LOCALAPPDATA%\Microsoft\OneDrive\settings\Business1
...
%LOCALAPPDATA%\Microsoft\OneDrive\settings\Business9
```

Common OneDrive log folders include:

```text
%LOCALAPPDATA%\Microsoft\OneDrive\logs\Personal
%LOCALAPPDATA%\Microsoft\OneDrive\logs\Business1
...
%LOCALAPPDATA%\Microsoft\OneDrive\logs\Business9
```

ListSync-related databases are generally found beneath OneDrive/ListSync directories under the user's local application data. The precise path can vary by OneDrive version and account.

Other useful sources include:

```text
%USERPROFILE%\NTUSER.DAT
%SystemDrive%\$Recycle.Bin
```

## macOS acquisition sources

OneDrive artifacts may also be acquired from macOS locations such as:

```text
/Users/<username>/Library/Application Support/OneDrive
/Users/<username>/Library/Logs/OneDrive
```

OneDriveExplorer itself is Windows-focused and portions of the GUI use Windows-specific APIs. macOS paths above are acquisition locations, not a statement that the GUI runs natively on macOS.

---

# Starting OneDriveExplorer

## Prebuilt executable

For most users, the prebuilt Windows executable from the OneDriveExplorer GitHub Releases page is the easiest way to run the application.

## Running from source

From a source checkout:

```powershell
git clone https://github.com/Beercow/OneDriveExplorer.git
cd OneDriveExplorer\OneDriveExplorer
python -m pip install -r requirements.txt
python OneDriveExplorer_GUI.py
```

To display command-line options:

```powershell
python OneDriveExplorer.py -h
```

Some packages, including `pytsk3` and `quickxorhash`, may require build tooling when installed from source.

## Settings file

GUI preferences are stored in `ode.settings`. Existing settings are merged with new defaults when new preference fields are introduced.

If the settings file becomes invalid or you intentionally want to reset the GUI to defaults, close OneDriveExplorer and remove or rename `ode.settings`. A new file will be created on the next launch.

The current defaults include:

- `vista` theme;
- automatic JSON/CSV/HTML saving disabled;
- ODL parsing disabled;
- ODL correlation disabled;
- ODL automatic saving disabled;
- ODL workers set to Auto;
- ODL parallel mode set to Auto;
- legacy DAT parser disabled;
- Date Created, Date Accessed, Date Modified, and Size columns enabled.

---

# GUI overview

After OneDriveExplorer starts, the main OneDrive data view is displayed.

![](./Images/startup.png)

## Data-view selector

A vertical selector is displayed on the left side of the main window. Depending on loaded data, it can enable the following views:

- **OneDrive**
- **Email**
- **Meeting**
- **Events**
- **Chat**
- **Notes**
- **SharePoint**

Views are enabled only when supporting data is available. The activity-oriented views are primarily populated from FileUsageSync/ListSync-related data.

## OneDrive Folders tab

The `OneDrive Folders` tab is the main Explorer-style forensic view. It contains the OneDrive folder hierarchy, file/folder contents, details, and related ODL information.

### Navigation pane

The navigation pane displays loaded OneDrive data sources and their reconstructed folder hierarchies. Expand folders with the disclosure arrow or by double-clicking where appropriate.

A right-click context menu is available for loaded tree items.

### File/folder pane

The middle file/folder pane shows the children of the selected folder. It can include status icons and optional columns such as:

- Date created
- Date accessed
- Date modified
- Size

The availability and meaning of timestamps depend on the OneDrive artifact/version that supplied the record.

### Details pane

The Details area presents information for the selected file or folder. Additional tabs appear only when corresponding metadata exists.

### Log Entries pane

When ODL parsing and ODL correlation are enabled, selecting a file/folder can populate related ODL records in the `Log Entries` area.

Correlation is intended to surface useful related records; it should not be interpreted as proof that every log entry associated with an item has been identified.

### Status bar

The bottom status bar shows progress/status information and the current application message count.

The message indicator can change appearance when warnings or errors are present. Double-click the message count to open the Messages window.

![](./Images/status.png)

---

# Main menus

## File menu

The File menu provides evidence-loading, project, export, and exit actions.

![](./Images/file_menu.png)

### Live system

`Live system` scans the selected/current live-system context for OneDrive artifacts such as DAT/SQLite metadata, `NTUSER.DAT`, `$Recycle.Bin`, and ODL logs when ODL parsing is enabled.

The GUI disables this option when OneDriveExplorer is not running with administrative rights.

### OneDrive metadata

The `OneDrive metadata` submenu contains:

- **Profile** — load a OneDrive profile as a unit;
- **Load Individual Files** — select individual supported artifacts;
- **Import Saved Data** — import saved JSON or CSV results;
- **Unload all files** — remove loaded OneDrive metadata from the current session.

### OneDrive logs

The `OneDrive logs` submenu contains:

- **Load ODL logs**
- **Import CSV**
- **Unload all ODL logs**

This menu is enabled only when **Enable ODL log parsing** is enabled in Preferences.

### Project

The `Project` submenu contains:

- **Load**
- **Save**
- **SaveAs**
- **Unload**

Projects are discussed later in this manual.

### Export 'OneDrive Folders'

The active OneDrive Folders tree can be exported as:

- PNG
- PDF

This is useful for reports and documentation when a visual representation of the reconstructed hierarchy is needed.

### Exit

Closes OneDriveExplorer through the normal quit workflow.

## Options menu

![](./Images/options_menu.png)

### Font

Opens the Tk font chooser. Font changes are applied live to relevant GUI areas, including details, log views, and other supported widgets.

### Skins

Displays available `ttkthemes` skins. Changing skins updates ttk controls and the custom PandasTable color bridge used by ODL log tabs.

### Sync with Github

Downloads the latest OneDriveExplorer CStruct definitions from the ODEFiles repository.

### Preferences

Opens application preferences, including automatic output, ODL parsing/correlation, ODL performance settings, and legacy parser behavior.

## View menu

![](./Images/view.png)

### Messages

Opens the Messages dialog, which contains parsing/application messages and export/clear controls.

### CStructs

Opens the CStruct browser for reviewing loaded ODL CStruct definitions.

## Help menu

The Help menu contains:

- **Quick help**
- **About**

Quick help provides short usage reminders and a link to the full manual. About displays the application version and project information.

---

# Preferences

Open **Options > Preferences**.

![](./Images/preferences.png)

## \<UserCid>.dat/SQLite output

### Auto Save to JSON

Automatically writes parsed OneDrive metadata to JSON.

### --pretty

When JSON automatic saving is enabled, formats JSON for easier human reading. The option is disabled when automatic JSON saving is off.

### Auto Save to CSV

Automatically writes parsed results to CSV.

### Auto Save to HTML

Automatically writes parsed results to HTML.

## ODL settings

### Enable ODL log parsing

Enables the OneDrive logs menu and ODL parsing during workflows that include logs.

Disabling ODL parsing also disables dependent ODL options.

### Enable ODL log correlation

Enables correlation between selected OneDrive files/folders and loaded ODL records. When disabled, correlated log widgets are removed from the file/folder detail workflow.

### Auto Save ODL

Automatically saves parsed ODL data according to the configured output path/workflow.

### Workers

Controls the number of ODL worker processes.

- **Auto** — OneDriveExplorer selects a worker count based on CPU, memory, and discovered ODL workload.
- **1–12** — explicitly sets the worker count.

For most examinations, `Auto` is recommended unless you are diagnosing performance or resource use.

### Parallel

Controls ODL process parallelism.

- **Auto** — automatically chooses whether to use parallel processing;
- **On** — request process-parallel ODL parsing;
- **Off** — force the single-process reference path.

`Off` can be useful when troubleshooting a parsing discrepancy or comparing behavior against the reference path.

## Auto Save Path

Sets the default directory for automatic output.

## Disable loading user hive dialog

Suppresses the normal profile-loading prompt for a user registry hive.

Use this when you intentionally do not want registry-based mount-point correlation or when the hive is not available.

## Enable legacy `<UserCid>.dat` parser

Enables the legacy DAT parser for older OneDrive metadata formats when required.

---

# Loading evidence

OneDriveExplorer supports multiple loading workflows. Choose the workflow that best matches how the evidence was acquired.

## Live system

Use **File > Live system** to examine a live system. Administrative rights are required for the GUI option to be enabled.

Live-system processing can locate and process OneDrive metadata, registry data, recycle-bin artifacts, and ODL logs depending on configuration.

![](./Images/live.png)

## Load a complete OneDrive profile

Use **File > OneDrive metadata > Profile** or press **Ctrl+O**.

A typical OneDrive root is:

```text
%LOCALAPPDATA%\Microsoft\OneDrive
```

The profile workflow discovers supported Personal/Business artifacts beneath the selected profile root and processes them through the shared OneDrive parsing workflow.

When appropriate, OneDriveExplorer can prompt for:

- `NTUSER.DAT`
- `$Recycle.Bin`

The user-hive prompt can be disabled in Preferences.

![](./Images/profile1.png)
![](./Images/userhive.png)
![](./Images/recbin.png)

## Load individual files

Use **File > OneDrive metadata > Load Individual Files**.

The dialog can select the following inputs:

- `<UserCid>.dat` or `<UserCid>.dat.previous`
- `SyncEngineDatabase.db`
- `SafeDelete.db`
- `NTUSER.DAT`
- `$Recycle.Bin`
- `Microsoft.ListSync.db`
- `Microsoft.FilesOnDemand.db`
- `Microsoft.FileUsageSync.db`
- `Microsoft.ListSync.Thumbnails.db`

Some controls depend on other selections. For example, `$Recycle.Bin` correlation requires `NTUSER.DAT`, and `SafeDelete.db` is associated with SyncEngine data.

![](./Images/loose.png)

## Import saved data

Use **File > OneDrive metadata > Import Saved Data**.

### Import JSON

Loads a JSON export previously created by OneDriveExplorer.

### Import CSV

The CSV importer supports multiple related exports in one operation, including:

- `_OneDrive.csv`
- `_OneDrive_list_sync.csv`
- `_OneDrive_fod.csv`
- `_FileUsageSync.csv`
- `_thumbnails.csv`

![](./Images/import_csv.png)

## Load ODL logs

Enable ODL parsing in Preferences, then use **File > OneDrive logs > Load ODL logs**.

Common ODL locations are:

```text
%LOCALAPPDATA%\Microsoft\OneDrive\logs\Personal
%LOCALAPPDATA%\Microsoft\OneDrive\logs\Business1
```

OneDriveExplorer recognizes supported log extensions including:

```text
.odl
.odlgz
.odlsent
.aodl
```

When deobfuscation resources such as `ObfuscationStringMap.txt`, `general.keystore`, or `vault.keystore` are present and supported, the parser uses them to improve decoded log content.

## Import ODL CSV

Use **File > OneDrive logs > Import CSV** to reopen previously saved ODL CSV results in Log tabs.

## Unload data

Use:

- **OneDrive metadata > Unload all files** to remove loaded OneDrive metadata;
- **OneDrive logs > Unload all ODL logs** to remove log datasets;
- **Project > Unload** to unload the current project/session data managed by the project workflow.

Individual top-level OneDrive structures can also be removed from the tree context menu.

---

# Using the OneDrive Folders view

## File/folder status indicators

OneDriveExplorer uses status overlays/icons to help distinguish synchronization and availability state recovered from the source artifacts. Depending on the OneDrive version and record type, the view can represent states associated with:

- available/local content;
- always available / available offline;
- online-only content;
- excluded content;
- synchronized content;
- not-synced or not-linked artifacts;
- shared items;
- locked/read-only permission conditions;
- recycle-bin/deleted state;
- folder-color metadata.

Some visual states are inferred from combinations of fields such as `fileStatus`, `folderStatus`, hydration type, `lastKnownPinState`, pin state, sharing metadata, and permissions. The exact icon set available for a record therefore depends on the source artifact and OneDrive version.

![](./Images/blog2.png)

## Selecting folders and files

The OneDrive Folders view behaves similarly to Windows Explorer:

- select a folder in the navigation pane to populate the file/folder pane;
- expand folders with the disclosure arrow;
- double-click supported rows to navigate to the corresponding location;
- select a file/folder to populate details and, when enabled, related ODL information.

## Selecting columns

Right-click a heading in the file/folder pane to open **Select Columns**.

Available optional columns are:

- Date created
- Date accessed
- Date modified
- Size

The selected state is saved in `ode.settings`.

![](./Images/columns.png)

## Breadcrumb navigation

The breadcrumb area reflects the current location and can be used as part of normal navigation through the reconstructed OneDrive structure.

![](./Images/breadcrumb.png)

## File/folder context menu

Right-click a file or folder to display context-sensitive actions.

Depending on the selected item, the menu can provide:

- **Remove OneDrive Folder** for a top-level loaded OneDrive root;
- **Copy > Name**;
- **Copy > Path**;
- **Copy > Details**;
- **Expand folders**;
- **Collapse folders**.

![](./Images/context_menu.png)

---

# Search

The main OneDrive Folders tab contains a search field near the top of the view.

Enter search text and press **Enter** or use the search button.

Current global search can include:

- normal OneDrive tree/file data;
- FileUsageSync data;
- thumbnail metadata.

Auxiliary FileUsageSync and thumbnail matches are correlated back to a native OneDrive item when a stable identifier/path/name relationship can be established. This allows search-result selection and double-click navigation to reuse the normal OneDrive navigation model.

Search results are displayed in the middle search-results pane. Selecting a result updates related details. Double-clicking a result navigates to the associated OneDrive/FileUsage/thumbnail location where supported.

![](./Images/search.png)

---

# File and folder details

Selecting a file/folder populates the Details area. The tabs that appear depend on the metadata available for that item.

![](./Images/details.png)

## Details

The base Details tab can include fields such as:

- Name
- Path
- Type
- Size
- parent/resource identifiers
- eTag/cTag-related values
- hash information
- file/folder status
- hydration/pin-state data
- timestamps
- other values exposed by the underlying artifact version.

The exact field set is artifact- and version-dependent.

## Metadata

Displays additional ListSync/Graph/OneDrive metadata as key/value content.

## MetadataJSON

Displays structured metadata associated with media/graph information where available.

## filePolicies

Displays policy-related values when present in the parsed metadata.

## OCR_Data

Displays OCR text recovered from supported ListSync/media metadata.

## SharedWith

Displays sharing information in a table, including fields such as:

- Shared with
- Date
- Shared by

The tab appears only when sharing details are available for the selected item.

---

# OneDrive ODL logs

OneDrive diagnostic logs are binary artifacts used by the OneDrive client for diagnostics and telemetry. OneDriveExplorer can parse and display them in dedicated Log tabs.

Each loaded profile/log source receives its own log tab.

![](./Images/log_tab.png)

## Common ODL columns

Current parsed ODL output includes fields such as:

| Column | Description |
| --- | --- |
| `Profile` | OneDrive profile/log folder associated with the record |
| `Key_Type` | ODL key/deobfuscation type when applicable |
| `Log_Type` | ODL log family derived from the filename |
| `Filename` | Source log filename |
| `File_Index` | Record position/index within the parsed file |
| `Timestamp` | Decoded record timestamp |
| `One_Drive_Version` | OneDrive version stored in the ODL file header |
| `OS_Version` | OS version stored in the ODL file header, when available |
| `Code_File` | Source-code filename embedded in the record |
| `source_code_line_number` | Source line number embedded in the record |
| `Event_ID` | Event identifier extracted from supported ODL records |
| `Provider_GUID` | Provider/event GUID decoded from supported ODL records |
| `Schema_Match` | CStruct matching/recovery status |
| `RAW_REMAINDER_HEX` | Formatted hex/ASCII view of CStruct bytes not decoded by the schema |
| `Function` | Source function embedded in the record |
| `Context_Data` | Parsed context data, when present |
| `Description` | CStruct description when a schema matched |
| `Params` | Human-readable parsed parameter text |
| `Param1`–`Param19` | Individual parsed parameter values |

Not every record populates every column.

## Sorting

Right-click a column header to open the PandasTable header menu and choose ascending or descending sorting for the selected column(s).

Sorting operates on the current filtered view without modifying the original source DataFrame.

## Viewing cell contents

Double-click a cell to open the cell-content viewer. This is useful for long `Params`, `Context_Data`, metadata, and other values that are visually truncated in the table.

`RAW_REMAINDER_HEX` has a specialized viewer described in the CStruct recovery section.

---

# Filtering ODL log tabs

ODL Log tabs provide two complementary filter systems that work together:

1. a quick global text filter across all columns;
2. structured column filters represented by a filter-expression tree.

Both systems can be active at the same time. A row must satisfy the quick text search and the structured filter expression.

## Quick Filter field

At the top of a Log tab:

1. type text into **Filter**;
2. press **Enter** or click **Filter**;
3. click **Clear** or press **Escape** while focused in the filter field to clear the quick search.

The quick filter is a case-insensitive literal search across all columns.

![](./Images/log_filter_simple.png)

## Column header filtering

Right-click a Log-table column header. In addition to sorting, the menu contains filter commands for the selected column.

Choose **Filter `<column>`…** to open the column filter dialog.

![](./Images/column_filter.png)

## Values tab

The **Values** tab loads the distinct values for the selected source column.

Features include:

- searchable values;
- checkbox-style value selection;
- `(All)` handling;
- `(Blanks)` handling for empty values;
- no artificial display limit on distinct matching values;
- Apply, Clear Filter, and Close controls.

The status area reports the number of matching values and total distinct values.

![](./Images/column_filter2.png)

Selecting a small subset is represented internally as an OR group of equality conditions. When most values are selected, OneDriveExplorer can represent the smaller inverse set instead. This keeps the filter expression compact while producing the same result.

## Text Filters tab

The **Text Filters** tab supports the following operators:

- Equals
- Does not equal
- Contains
- Does not contain
- Is like
- Is not like
- Begins with
- Ends with
- Is greater than
- Is greater than or equal to
- Is less than
- Is less than or equal to

`Is like` and `Is not like` support Timeline Explorer-style wildcard behavior:

```text
* = any text
? = one character
```

Comparison filters prefer numeric comparison when the target is numeric and the column contains numeric values. Date/time comparison is attempted next where appropriate; otherwise comparison falls back to case-insensitive lexical values.

![](./Images/filter_text.png)

## Filter bar

Active structured filters are displayed in the filter bar at the bottom of each Log tab.

The bar includes:

- a persistent `×` at the far left to clear the entire structured filter expression;
- filter chips showing column, operator, and value;
- `AND`, `OR`, and parenthesis text for grouped expressions;
- an **Edit Filter** button.

Individual filter-chip `×` controls appear on the **right side of a chip only while that chip is hovered**.

Header-generated multi-value filters are summarized compactly, for example:

```text
Description  Is one of  30 values
```

instead of showing 30 separate equality chips.

![](./Images/filter_row.png)

## Filter Editor

Click **Edit Filter** to open the visual filter editor.

The editor supports nested groups with:

- And
- Or
- Not And
- Not Or

Groups can contain conditions and additional nested groups.

Each condition contains:

- Column
- Operator
- Value

Group `+`/`×` controls and condition `×` controls appear on hover to reduce visual clutter. Selector fields are compact and open their choices when clicked.

The expression preview at the bottom shows the current logical expression.

![](./Images/filter_editor.png)

## Clearing filters

You can clear filters in several ways:

- click the left `×` on the bottom filter bar to clear the entire structured filter tree;
- hover a chip and click its right-side `×` to remove only that condition/group;
- use **Clear Filter** in the column filter popup;
- use **Clear filter on `<column>`** from the column header menu;
- use **Clear all column filters** from the column header menu;
- use **Clear** beside the quick Filter field to clear the global text filter.

The quick text filter and structured column filters are independent. Clearing one does not necessarily clear the other.

---

# ODL CStruct parsing and recovery

CStruct definitions allow OneDriveExplorer to decode structured binary parameter payloads in ODL records instead of relying only on printable-string extraction.

Definitions are loaded from the configured CStruct directory and matched to supported ODL records using record metadata such as code file, event identifier, and function-derived naming.

## Complete schema match

When the CStruct definition successfully consumes the complete bounded parameter payload, the parsed values are exposed through `Params` and `Param1`–`Param19` as applicable.

## Successful parse with trailing data

A CStruct can parse successfully while still leaving bytes that are not described by the definition.

OneDriveExplorer detects this condition by parsing the bounded parameter payload through a stream and checking how many bytes the structure consumed.

`Schema_Match` records the condition using text similar to:

```text
Partial schema: 135/322 bytes consumed; 187 raw tail byte(s) exposed
```

The remaining bytes are placed in the dedicated `RAW_REMAINDER_HEX` column instead of being mixed into the normal parameters.

This is useful when reverse engineering CStructs because it identifies definitions that are valid but incomplete.

## EOF recovery

If a CStruct expects more data than remains in the bounded parameter payload and raises `EOFError`, OneDriveExplorer attempts prefix recovery.

Completed fields before the failure are preserved where possible. `Schema_Match` describes the failure/recovery, for example:

```text
Partial EOF: Param7 @ 0x00000048; 6 field(s) recovered; 81/81 bytes consumed; 33 raw tail byte(s) exposed
```

This is different from a successful parse with trailing data:

- **Partial schema** — the structure completed successfully but did not consume the entire payload;
- **Partial EOF** — the structure attempted to parse beyond the available payload, and ODE recovered fields completed before the failure.

## `RAW_REMAINDER_HEX`

`RAW_REMAINDER_HEX` displays unparsed bytes as a 16-byte-wide offset/hex/ASCII view:

```text
Offset(h)  00 01 02 03 04 05 06 07 08 09 0A 0B 0C 0D 0E 0F  Decoded text
00000000   08 00 00 00 44 6F 63 75 6D 65 6E 74 20 00 00 00  ....Document ...
00000010   65 36 66 30 37 34 31 37 62 30 66 64 34 35 37 39  e6f07417b0fd4579
```

Double-click a `RAW_REMAINDER_HEX` cell to open the specialized viewer.

The specialized viewer:

- preserves real line breaks;
- uses a fixed-width font;
- disables word wrapping;
- provides horizontal and vertical scrollbars;
- follows the current ttk theme colors;
- supports font-size adjustment.

![](./Images/hex.png)

## Why bounded parsing matters

CStruct parsing is limited to the parameter payload of the current ODL record. Remainder/EOF handling does not use an unbounded file stream, preventing a malformed/incomplete CStruct from consuming bytes belonging to the next ODL record.

---

# FileUsageSync data views

When `Microsoft.FileUsageSync.db` or compatible imported FileUsageSync data is loaded, the left-side data-view selector can enable activity-oriented views.

The FileUsage panel supports multiple loaded profiles through a **Profile** dropdown. Switching profiles changes the activity data shown without requiring the evidence to be reloaded.

![](./Images/profile2.png)

## Email view

The Email view displays sharing-related email activity derived from FileUsageSync data.

The view can include:

- Email Subject
- Date
- Subject
- ConversationId
- From
- To
- optional Cc recipients
- shared file name/size
- other sharing metadata associated with the selected record.

![](./Images/email.png)

## Meeting view

The Meeting view can display:

- subject/title;
- ICalUid;
- ConversationId;
- MeetingStartTime;
- recurring status;
- shared-file information;
- sharing user and time information;
- participant information where available.

![](./Images/meeting.png)

## Events view

Events use a similar layout to meetings and represent event-oriented records recovered from FileUsageSync sharing history.

![](./Images/event.png)

## Chat view

The Chat view displays Teams chat-related file-sharing activity. If an explicit chat subject is unavailable, participant names may be used as the display subject.

![](./Images/chat.png)

## Notes view

The Notes view displays note/self-chat style records identified from the FileUsageSync metadata.

![](./Images/note.png)

## SharePoint view

The SharePoint view groups recovered data by SharePoint/Teams container information and allows navigation into associated files.

The view can include:

- Team/site/container grouping;
- sub-container/channel information;
- file lists;
- detailed metadata for the selected file.

![](./Images/sharepoint.png)

---

# Thumbnail data

When `Microsoft.ListSync.Thumbnails.db` or an imported `_thumbnails.csv` is available, OneDriveExplorer can create a dedicated thumbnail tab.

Each row displays:

- a thumbnail preview when image bytes decode successfully;
- the associated metadata columns from the parsed thumbnail DataFrame.

![](./Images/thumbnail_tab.png)

## Open a thumbnail

Double-click a thumbnail row to open the full thumbnail viewer.

The viewer supports:

- zoom in (`+`);
- zoom out (`-`);
- reset to 100% (`0` or the 100% button);
- mouse-wheel zoom;
- click-and-drag panning;
- horizontal/vertical scrollbars when needed.

![](./Images/thumbnail_viewer.png)

## Thumbnail context menu

Right-click a thumbnail row to access:

- **Copy Row** — copies visible metadata as tab-separated text;
- **Export Image...** — saves the original embedded thumbnail image.

## Export all images

Click **Export All Images** to choose a destination folder and export every decodable image in the current thumbnail dataset.

---

# Projects

Projects preserve an investigation workspace so the same parsed evidence can be reopened without reparsing all original artifacts.

Project files use the `.ode_proj` extension.

Use **File > Project**.

![](./Images/project.png)

## Save

**Save** writes the current project to its existing project path.

The project-saving workflow captures Tk-owned state on the GUI thread and performs serialization in the background. This keeps long project saves responsive and avoids worker-thread access to Tk widgets.

Projects can preserve:

- OneDrive tree content;
- log DataFrames;
- FileUsage data;
- thumbnail data;
- required dynamic images and project metadata.

## SaveAs

Choose a new `.ode_proj` path.

## Load

Loads a previously saved `.ode_proj` and reconstructs the saved workspace.

## Unload

Unloads the active project/session content managed by the project workflow.

## Project progress

Large projects can take time to snapshot and serialize. The status/progress controls remain active during the process, and serialization reports bounded progress rather than freezing the GUI for the entire save.

---

# Messages and diagnostics

Open **View > Messages** or press **Ctrl+M**.

The Messages window contains application and parsing messages useful for understanding warnings/errors and for troubleshooting.

The bottom status bar also displays the total message count. Double-click the message count to open Messages.

![](./Images/messages.png)

## Message indicator colors

The message-count indicator can change color when warnings/errors are present. Viewing the Messages window resets the indicator presentation to its normal state.

## Export messages

Export the Messages contents when reporting a parsing or GUI problem. This provides useful context for troubleshooting.

## Fatal error logs

Unhandled GUI/CLI exceptions can create timestamped `ODE_error_*.log` files containing the exception information and application version/contact information.

## CLI debug log

Run the CLI with `--debug` to enable DEBUG/INFO logging and save a timestamped:

```text
OneDriveExplorerMessages_YYYY-MM-DDTHHMMSS.log
```

in the selected output directory.

---

# CStruct browser

CStruct definitions describe structured binary ODL parameter payloads.

Open **View > CStructs**.

![](./Images/cstructs.png)

The browser displays information such as:

- Code file
- Author
- Functions
- Version
- Internal GUID
- Description
- total CStruct count

Select a CStruct and click **Add'l. Info** to view the underlying function/structure definitions.

![](./Images/add_info.png)

Current CStruct metadata can include event-aware fields such as `Event_ID` and `Provider_GUID`, depending on the definition.

## CStruct location

By default, CStruct definitions are loaded from the application's CStruct directory. A different directory can be specified from the CLI with:

```powershell
OneDriveExplorer.exe --cstructs "C:\Path\To\CStructs"
```

## Validate/list CStructs

Use:

```powershell
OneDriveExplorer.exe --clist
```

or combine it with `--cstructs` to validate/list an alternate directory.

## Sync CStructs

Use the GUI **Options > Sync with Github** or CLI `--sync` to retrieve current definitions from:

```text
https://github.com/Beercow/ODEFiles
```

---

# Themes and fonts

OneDriveExplorer supports user-selectable fonts and `ttkthemes` skins.

## Change font

Use **Options > Font**.

Font changes are propagated to supported live views rather than requiring each view to be reloaded.

## Change theme

Use **Options > Skins** and select an installed theme.

The current build includes a bridge that applies the active ttk palette to PandasTable-based ODL log tabs, including:

- data-cell background/foreground;
- column-header background/foreground;
- row-number background/foreground;
- selection colors;
- grid/header colors;
- the specialized raw-remainder hex viewer.

![](./Images/theme.png)

Theme/font settings are stored in `ode.settings`.

---

# Exporting data

OneDriveExplorer supports several export paths depending on the active workflow.

## Automatic parsed-data export

Preferences can automatically save parsed OneDrive metadata as:

- JSON
- CSV
- HTML

The configured Auto Save Path controls the destination.

## OneDrive Folders visual export

Use **File > Export 'OneDrive Folders'** to export the reconstructed folder tree as:

- PNG
- PDF

## ODL export

ODL data can be automatically saved when **Auto Save ODL** is enabled. Parsed ODL CSV can later be re-imported through **OneDrive logs > Import CSV**.

## Thumbnail export

Thumbnail tabs support:

- export one image from the row context menu;
- export all images with **Export All Images**.

## Messages export

The Messages dialog can export application/parsing messages for troubleshooting or case notes.

---

# Command-line usage

Run without arguments or use `-h` to display the current command-line help:

```powershell
OneDriveExplorer.exe -h
```

The current CLI uses long-form source switches.

## Source modes

Only one primary source mode can be active at a time:

- `--LIVE`
- `--PROFILE`
- `--LOGS <path>`
- individual OneDrive database/settings inputs

A bare `--LOGS` may accompany `--LIVE` or `--PROFILE` to include discovered ODL folders.

## Source arguments

| Argument | Purpose |
| --- | --- |
| `--LIVE <directory>` | Recursively process a directory for profile artifacts; primarily used with KAPE-style collections |
| `--PROFILE <directory>` | Process a OneDrive profile root |
| `--SETTINGS_DAT <file>` | Parse `<UserCid>.dat` |
| `--SYNC_ENGINE <file>` | Parse `SyncEngineDatabase.db` |
| `--SAFE_DEL <file>` | Parse `SafeDelete.db` |
| `--LIST_SYNC <file>` | Parse `Microsoft.ListSync.db` |
| `--FILES_ON_DEMAND <file>` | Parse `Microsoft.FilesOnDemand.db` |
| `--FILE_USAGE_SYNC <file>` | Parse `Microsoft.FileUsageSync.db` |
| `--LIST_SYNC_THUMBNAILS <file>` | Parse `Microsoft.ListSync.Thumbnails.db` |
| `--REG_HIVE <file>` | Use `NTUSER.DAT` to resolve OneDrive mount points |
| `--RECYCLE_BIN <directory>` | Correlate `$Recycle.Bin` data; requires `--REG_HIVE` |
| `--LOGS [directory]` | Parse a standalone ODL directory, or use bare `--LOGS` with Profile/Live mode |

## Output arguments

| Argument | Purpose |
| --- | --- |
| `--output-dir <directory>` | Output destination; default is current directory |
| `--csv` | Save CSV output |
| `--html` | Save HTML output |
| `--json` | Save JSON output |
| `--pretty` | Pretty-print JSON |

## ODL performance arguments

```text
--odl-workers AUTO|N
--odl-parallel auto|on|off
```

`--odl-workers` accepts `auto` or an integer from 1 to 12.

## CStruct/diagnostic arguments

| Argument | Purpose |
| --- | --- |
| `--clist` | List/validate available CStructs and exit |
| `--cstructs <path>` | Use an alternate CStruct directory |
| `--sync` | Download current CStructs from ODEFiles and exit |
| `--debug` | Enable DEBUG/INFO logging and save a messages log |
| `--guids` | Generate 10 random GUIDs for CStruct development and exit |

## Examples

### Parse a profile and export CSV/JSON

```powershell
OneDriveExplorer.exe `
  --PROFILE "%LOCALAPPDATA%\Microsoft\OneDrive" `
  --csv --json `
  --output-dir "C:\Temp\ODE"
```

### Parse a profile and include discovered ODL logs

```powershell
OneDriveExplorer.exe `
  --PROFILE "C:\Evidence\OneDrive" `
  --LOGS `
  --csv `
  --output-dir "C:\Temp\ODE"
```

### Parse a SyncEngine database

```powershell
OneDriveExplorer.exe `
  --SYNC_ENGINE "C:\Evidence\SyncEngineDatabase.db" `
  --csv
```

### Parse a profile with registry and recycle-bin correlation

```powershell
OneDriveExplorer.exe `
  --PROFILE "C:\Evidence\OneDrive" `
  --REG_HIVE "C:\Evidence\NTUSER.DAT" `
  --RECYCLE_BIN "C:\Evidence\$Recycle.Bin" `
  --csv
```

### Parse ODL logs

```powershell
OneDriveExplorer.exe `
  --LOGS "C:\Evidence\OneDrive\logs\Business1" `
  --csv `
  --output-dir "C:\Temp\ODE"
```

### Force the single-process ODL reference path

```powershell
OneDriveExplorer.exe `
  --LOGS "C:\Evidence\OneDrive\logs\Business1" `
  --odl-parallel off `
  --csv
```

### Use four ODL workers

```powershell
OneDriveExplorer.exe `
  --LOGS "C:\Evidence\OneDrive\logs\Business1" `
  --odl-parallel on `
  --odl-workers 4 `
  --csv
```

## Argument restrictions

- `--RECYCLE_BIN` requires `--REG_HIVE`.
- `--LIVE` cannot be combined with `--REG_HIVE` or `--RECYCLE_BIN`.
- Bare `--LOGS` is valid only with `--LIVE` or `--PROFILE`.
- Do not combine multiple primary source modes.

---

# Forensic-use notes

## Preserve source evidence

Work from forensic copies whenever possible. Maintain acquisition hashes and chain-of-custody information outside OneDriveExplorer as required by your laboratory procedures.

## SQLite access

Supported SQLite evidence is opened read-only where implemented by the parser. The purpose is examination, not modification of source databases.

## Registry and Recycle Bin

`NTUSER.DAT` and `$Recycle.Bin` are correlation sources. Their presence can improve path/mount/deletion context but does not replace examination of the underlying OneDrive metadata.

## ODL interpretation

ODL is diagnostic/telemetry data. Field names and structures vary by OneDrive version, log version, event family, and available CStruct definitions.

Treat `Description`, `Params`, and recovered CStruct fields as decoded interpretation of the binary payload. Use `Schema_Match` and `RAW_REMAINDER_HEX` to understand whether a CStruct completely described the parameter buffer.

## `Event_ID` and `Provider_GUID`

These fields are populated for supported records where the ODL structure exposes the candidate event metadata. Empty values do not necessarily mean the record lacks forensic value.

## Partial CStruct data

Do not treat a `Partial schema` or `Partial EOF` record as a complete parameter decode. The status is intentionally preserved so an examiner can distinguish decoded fields from bytes that still require reverse engineering.

---

# Troubleshooting

## OneDrive logs menu is disabled

Open **Options > Preferences** and enable **Enable ODL log parsing**, then save Preferences.

## Log Entries is empty for a selected file

Check that:

1. ODL logs are loaded;
2. **Enable ODL log correlation** is enabled;
3. the selected file/folder has identifiers or values that can be correlated to available ODL records.

Correlation is not guaranteed for every item.

## ODL parsing is slow

Try the default `Auto` settings first.

If needed:

- confirm **Workers** is set to Auto or an appropriate explicit value;
- confirm **Parallel** is Auto or On;
- compare with Parallel Off when diagnosing a parser discrepancy;
- avoid verbose/debug logging unless needed because logging can add overhead.

## A CStruct record contains `RAW_REMAINDER_HEX`

This does not necessarily indicate a parser failure.

Read `Schema_Match`:

- `Partial schema` means the structure parsed successfully but extra bytes remained;
- `Partial EOF` means the structure ran out of payload bytes and ODE recovered completed fields before the failure.

Double-click `RAW_REMAINDER_HEX` to inspect the undecoded bytes.

## A Log cell looks truncated

The table intentionally limits long rendered cell text for performance. The underlying DataFrame keeps the full value. Double-click the cell to open the full cell-content viewer.

## Theme changes do not look correct

The current build refreshes ttk widgets and PandasTable cells/headers live. If a third-party or stale build does not update correctly:

1. confirm you are running the intended executable/source tree;
2. restart ODE after replacing modules;
3. verify that no stale source copy is being imported from another environment.

## Search returns a FileUsageSync or thumbnail result

Auxiliary results may navigate to a OneDrive item or to the native FileUsage/thumbnail view. Correlation uses stable identifiers first and falls back to path/name relationships when needed.

## Project save appears slow

Large projects can contain extensive tree, log, FileUsage, thumbnail, and image data. The current project saver performs a cooperative GUI snapshot followed by background serialization. Watch the progress/status area and allow the save to complete.

## Need to report an error

Useful items to provide include:

- OneDriveExplorer version;
- the generated `ODE_error_*.log`, if present;
- an exported Messages log;
- CLI `--debug` log, when applicable;
- artifact type and OneDrive version;
- exact steps used to reproduce the issue.

---

# Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+O` | Open/load OneDrive profile |
| `Ctrl+M` | Open Messages |
| `Alt+0` | Unload/clear OneDrive metadata |
| `Alt+2` | Load project |
| `Alt+S` | Save current project when a project/save target is active |
| `Alt+Down` | Expand folders for the selected navigation-tree item |
| `Alt+Up` | Collapse folders for the selected navigation-tree item |
| `Enter` in main search | Run global search |
| `Enter` in Log quick Filter | Apply quick filter |
| `Escape` in Log quick Filter | Clear quick filter |
| `Enter` in column filter popup | Apply the active Values/Text Filters tab |
| `Escape` in column filter popup | Close the popup |
| `Escape` in Filter Editor | Cancel/close the editor |
| `+` / `=` in Thumbnail Viewer | Zoom in |
| `-` in Thumbnail Viewer | Zoom out |
| `0` in Thumbnail Viewer | Reset to 100% |

---

# Credits

## Author / Maintainer

- **Brian Maloney** — OneDriveExplorer project author and maintainer  
  GitHub: <https://github.com/Beercow>

## ODL research / parser foundation

- **Yogesh Khatri** — OneDrive ODL parsing research and implementation that forms an important foundation for OneDriveExplorer's ODL parser  
  GitHub: <https://github.com/ydkhatri/OneDrive>

## Development assistance

- **OpenAI ChatGPT (GPT-5.6 Sol)** — used collaboratively during the 2026 development cycle for code review, refactoring, architecture design, debugging, testing, documentation, ODL/CStruct recovery work, log-filter design, PandasTable integration, and codebase cleanup assistance.

All final design decisions, integration choices, testing, releases, and project ownership remain with the OneDriveExplorer maintainer.
