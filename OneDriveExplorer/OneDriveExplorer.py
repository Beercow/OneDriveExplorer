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

import os
import sys
import argparse
import time
import logging
import uuid
import pandas as pd
import warnings
import threading
import traceback
import queue
from io import StringIO
from datetime import datetime
from ode.parsers.odl import load_cparser
from ode.app_meta import AUTHOR, EMAIL, VERSION, install_investigate_level
from ode.utils import update_from_repo
from ode.services.cli import CLIParsingManager
from ode.console import ConsoleProgressRenderer, QueueConsoleLogHandler
from ode.evidence import get_ledger, set_wal_recovery, set_work_root, summarise_failures, wal_recovery_enabled

warnings.filterwarnings("ignore", category=UserWarning)
warnings.simplefilter(action='ignore', category=FutureWarning)
pd.set_option('future.no_silent_downcasting', True)

install_investigate_level()

log_capture_string = StringIO()

logging.basicConfig(level=logging.INFO,
                    format='\n\n%(asctime)s, %(levelname)s, %(message)s\n',
                    datefmt='%Y-%m-%d %H:%M:%S',
                    handlers=[logging.StreamHandler(log_capture_string)]
                    )

__author__ = AUTHOR
__version__ = VERSION
__email__ = EMAIL

parsing_complete = threading.Event()
q = queue.Queue()
stop = threading.Event()
running_threads = []

fatal_error_event = threading.Event()
fatal_error_message = None

if getattr(sys, 'frozen', False):
    application_path = os.path.dirname(sys.executable)
else:
    application_path = os.path.dirname(os.path.abspath(__file__))


def log_error_and_exit(error_msg: str, title="Unhandled Exception"):
    log_date = datetime.now().strftime("%Y-%m-%dT%H%M%S")
    log_file = os.path.join(application_path, f'ODE_error_{log_date}.log')

    try:
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write('The following error has occurred and ODE is shutting down.\n')
            f.write(f'For further assistance: {__email__}\n')
            f.write(f'OneDriveExplorer v{__version__}\n\n')
            f.write(error_msg)
    except Exception as file_err:
        print("Failed to write error to file:", file_err)

    print(f"\n\n[{title}] See {log_file} for details.\n")

    # Stop all tracked threads gracefully
    stop.set()

    current = threading.current_thread()
    for t in running_threads:
        if t is current:
            continue
        if t.is_alive():
            t.join(timeout=5)

    if threading.current_thread() is threading.main_thread():
        sys.exit(1)
    else:
        return


def report_callback_exception(exc, val, tb):
    error_msg = ''.join(traceback.format_exception(exc, val, tb))
    log_error_and_exit(error_msg, title="Tkinter Exception")


def thread_exception_handler(args):
    global fatal_error_message
    fatal_error_message = ''.join(traceback.format_exception(
        args.exc_type, args.exc_value, args.exc_traceback
    ))
    fatal_error_event.set()
    parsing_complete.set()  # unblock main loop


def global_exception_handler(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    error_msg = ''.join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    log_error_and_exit(error_msg, title="CLI Exception")


# Activate global exception hooks
threading.excepthook = thread_exception_handler
sys.excepthook = global_exception_handler


def spinning_cursor():
    while True:
        for cursor in '|/-\\':
            yield cursor


def odl_workers_arg(value):
    """argparse validator for --odl-workers."""
    text = str(value).strip().lower()
    if text == "auto":
        return "auto"
    try:
        workers = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "--odl-workers must be 'auto' or an integer from 1 to 61"
        ) from exc
    if workers < 1 or workers > 61:
        raise argparse.ArgumentTypeError(
            "--odl-workers must be 'auto' or an integer from 1 to 61"
        )
    return workers


def guid():
    print('\033[1;35mGenerating 10 random GUIDs\033[1;0m\n')
    count = 0
    while True:
        print(f'\033[1;37m{uuid.uuid4()}\033[1;0m')
        count += 1
        if count == 10:
            print()
            break


def thread_parser(Parser):
    Parser.start_parsing()
    parsing_complete.set()  # Signal that parsing is complete


def report_log(args):
    log_data = log_capture_string.getvalue()

    log_data = '\n'.join(
        line for line in log_data.splitlines()
        if line.strip()
    )

    log_path = os.path.join(
        args.output_dir,
        'OneDriveExplorerMessages_' + datetime.now().strftime("%Y-%m-%dT%H%M%S.log"),
    )
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(log_data)
    return log_path


def report_evidence(output_dir):
    """Write the evidence manifest and print any failures.

    Returns True if the run had evidence failures or the manifest could not be
    written, so the caller can exit non-zero.
    """
    ledger = get_ledger()
    failed = False
    try:
        json_path, _csv_path = ledger.write_manifest(output_dir, tool_version=__version__)
        print(f"Evidence manifest saved to {json_path}")
        if wal_recovery_enabled():
            recovered_path = ledger.write_recovered_rows(output_dir)
            count = sum(len(result.rows) for result in ledger.recoveries())
            print(f"{count} row(s) recovered from superseded WAL frames saved to {recovered_path}")
    except OSError as exc:
        print(f"\033[1;31mError: could not write the evidence manifest: {exc}\033[1;0m")
        failed = True

    problems = summarise_failures(ledger.records())
    if problems:
        failed = True
        print(f"\033[1;31m{len(problems)} evidence problem(s); results may be incomplete:\033[1;0m")
        for line in problems:
            print(f"  {line}")
    return failed


def main():
    fields_to_check = [
        'SETTINGS_DAT',
        'SYNC_ENGINE',
        'SAFE_DEL',
        'LIST_SYNC',
        'FILES_ON_DEMAND',
        'FILE_USAGE_SYNC',
        'LIST_SYNC_THUMBNAILS'
    ]

    banner = r'''
     _____                ___                           ___                 _
    (  _  )              (  _`\        _               (  _`\              (_ )
    | ( ) |  ___     __  | | ) | _ __ (_) _   _    __  | (_(_)       _ _    | |    _    _ __   __   _ __
    | | | |/' _ `\ /'__`\| | | )( '__)| |( ) ( ) /'__`\|  _)_ (`\/')( '_`\  | |  /'_`\ ( '__)/'__`\( '__)
    | (_) || ( ) |(  ___/| |_) || |   | || \_/ |(  ___/| (_( ) >  < | (_) ) | | ( (_) )| |  (  ___/| |
    (_____)(_) (_)`\____)(____/'(_)   (_)`\___/'`\____)(____/'(_/\_)| ,__/'(___)`\___/'(_)  `\____)(_) v{}
                                                                    | |        by @bmmaloney97
                                                                    (_)
    '''.format(__version__)

    print(f'\033[1;37m{banner}\033[1;0m')
    parser = argparse.ArgumentParser()

    parser.add_argument("--LIVE", help="Directory to recursively process, looking for <UserCid>.dat, NTUSER hive, $Recycle.Bin, and ODL logs. This mode is primarily used with KAPE.")
    parser.add_argument("--PROFILE", help=r"Profile folder to process. Default location: %%APPDATALOCAL%%\Microsoft\OneDrive")
    parser.add_argument("--SETTINGS_DAT", help="<UserCid>.dat file to be parsed", default='')
    parser.add_argument("--SYNC_ENGINE", help="SyncEngineDatabase.db file to load.", default='')
    parser.add_argument("--SAFE_DEL", help="SafeDelete.db file to load.", default='')
    parser.add_argument("--LIST_SYNC", help="Microsoft.ListSync.db file to load.", default='')
    parser.add_argument("--FILES_ON_DEMAND", help="Microsoft.FilesOnDemand.db file to load.", default='')
    parser.add_argument("--FILE_USAGE_SYNC", help="Microsoft.FileUsageSync.db file to load.", default='')
    parser.add_argument("--LIST_SYNC_THUMBNAILS", help="Microsoft.ListSync.Thumbnails.db file to load.", default='')
    parser.add_argument("--REG_HIVE", help="If a registry hive is provided then the mount points of the SyncEngines will be resolved.")
    parser.add_argument("--RECYCLE_BIN", help="$Recycle.Bin folder to load.")
    parser.add_argument("--LOGS", help="Directory to recursively process for ODL logs.", nargs='?', const=True)
    parser.add_argument(
        "--odl-workers",
        default="auto",
        type=odl_workers_arg,
        metavar="AUTO|N",
        help=(
            "ODL parser worker processes (1-61). Default: auto (select from CPU, memory, "
            "and discovered log workload)."
        ),
    )
    parser.add_argument(
        "--odl-parallel",
        choices=("auto", "on", "off"),
        default="auto",
        help=(
            "ODL process parallelism: auto, on, or off. Default: auto. "
            "Use off to force the single-process reference path."
        ),
    )
    parser.add_argument("--recover-wal", action='store_true', help="Also recover older and deleted rows from superseded -wal frames of the SQLite databases. Results go to OneDriveExplorer_wal_recovered.csv; they are leads to verify, not the database as SQLite shows it.")
    parser.add_argument("--work-dir", help="Existing folder for temporary working copies of SQLite databases. Default: the system temp folder. Must be outside the evidence.")
    parser.add_argument("--output-dir", help="Directory to save results to. Be sure to include the full path in double quotes.", default=".")
    parser.add_argument("--csv", action='store_true', help="Save CSV formatted results.")
    parser.add_argument("--html", action='store_true', help="Save html formatted results.")
    parser.add_argument("--json", action='store_true', help="Save json formatted results. Use --pretty for a more human readable layout.")
    parser.add_argument("--pretty", help="When exporting to json, use a more human readable layout. Default is FALSE", action='store_true')
    parser.add_argument("--clist", help="List available cstructs. Defaults to 'cstructs' folder where program was executed. Use --cstructs for different cstruct folder.", action='store_true')
    parser.add_argument("--cstructs", help="The path where ODL cstructs are located. Defaults to 'cstructs' folder where program was executed.")
    parser.add_argument("--sync", help="If true, OneDriveExplorer will download the latest Cstrucs from https://github.com/Beercow/ODEFiles prior to running. Default is FALSE", action='store_true')
    parser.add_argument("--debug", help="Show DEBUG/INFO logging during processing and save a OneDriveExplorerMessages_*.log file.", action='store_true')
    parser.add_argument("--guids", help="OneDriveExplorer will generate 10 GUIDs and exit. Useful when creating new Cstructs. Default is FALSE", action='store_true')
    parser.add_argument("--gui", help=argparse.SUPPRESS, action='store_true')

    if len(sys.argv) == 1:
        parser.print_help()
        parser.exit()

    args = parser.parse_args()
    console = ConsoleProgressRenderer()

    if args.sync:
        update_from_repo(args.gui)
        sys.exit()

    if args.guids:
        guid()
        sys.exit()

    if args.clist:
        load_cparser(args.cstructs, args.clist)
        sys.exit()

    # Select one source mode. A bare --LOGS flag may accompany --LIVE or
    # --PROFILE to include discovered ODL folders; --LOGS <path> is its own
    # standalone source mode.
    live_mode = bool(args.LIVE)
    profile_mode = bool(args.PROFILE)
    fields_mode = any(getattr(args, f) for f in fields_to_check)
    log_path_mode = bool(args.LOGS and args.LOGS is not True)

    active_modes = sum((live_mode, profile_mode, fields_mode, log_path_mode))

    if active_modes > 1:
        parser.error(
            "Only one of --LIVE, --PROFILE, --LOGS <path>, or the individual "
            "OneDrive database/settings inputs can be used at a time."
        )

    if args.LOGS is True and not (live_mode or profile_mode):
        parser.error("--LOGS without a path is only valid with --LIVE or --PROFILE.")

    # An input named on the command line must exist; a missing one is an
    # error, not an empty result.  FileUsageSync and Thumbnails also accept
    # the folder that holds the database.
    folder_ok = ('FILE_USAGE_SYNC', 'LIST_SYNC_THUMBNAILS')
    for field in fields_to_check:
        value = getattr(args, field)
        if not value or os.path.isfile(value):
            continue
        if field in folder_ok and os.path.isdir(value):
            continue
        parser.error(f"--{field}: file not found: {value}")

    if args.work_dir:
        # Not created automatically: a mistyped path could otherwise create a
        # folder inside the evidence.
        if not os.path.isdir(args.work_dir):
            parser.error(f"--work-dir: folder not found: {args.work_dir}")
        set_work_root(args.work_dir)

    set_wal_recovery(args.recover_wal)

    # Enforce dependency: --RECYCLE_BIN requires --REG_HIVE
    if args.RECYCLE_BIN and not args.REG_HIVE:
        parser.error("--RECYCLE_BIN requires --REG_HIVE to be specified.")

    # --PROFILE allows --REG_HIVE and --RECYCLE_BIN; --LIVE does not
    if args.LIVE and (args.REG_HIVE or args.RECYCLE_BIN):
        parser.error("--LIVE cannot be used with --REG_HIVE or --RECYCLE_BIN.")

    root_logger = logging.getLogger()
    live_log_handler = None
    if args.debug:
        # --debug means actual DEBUG logging, both live and in the timestamped
        # OneDriveExplorerMessages_*.log file.  Route live records through the
        # console queue so logging never competes with the progress renderer.
        root_logger.setLevel(logging.DEBUG)
        for handler in root_logger.handlers:
            handler.setLevel(logging.DEBUG)
        live_log_handler = QueueConsoleLogHandler(q, level=logging.DEBUG)
        live_log_handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s %(name)s: %(message)s',
            datefmt='%H:%M:%S',
        ))
        root_logger.addHandler(live_log_handler)
        logging.getLogger(__name__).debug(
            'Debug logging enabled (output directory: %s)', args.output_dir
        )
    else:
        root_logger.setLevel(logging.CRITICAL)

    if args.output_dir:
        if not os.path.exists(args.output_dir):
            try:
                os.makedirs(args.output_dir)
            except OSError:
                print(r'Error: Remove trailing \ from directory.' + '\n' + r'Example: --output-dir "c:\temp"')
                sys.exit()

    if sys.argv[-1] == '--LOGS':
        args.LOGS = True

    should_parse = (
        live_mode
        or profile_mode
        or fields_mode
        or log_path_mode
    )

    if should_parse:
        Parser = CLIParsingManager(args, q)

        t = threading.Thread(target=thread_parser,
                             args=(Parser,),
                             daemon=True)
        running_threads.append(t)
        t.start()

        # The main thread is the sole owner of the mutable console line.
        # Worker/parser threads enqueue status/progress events instead of
        # writing their own carriage-return progress bars.
        while not parsing_complete.is_set() or not q.empty():
            handled = False
            while True:
                try:
                    event = q.get_nowait()
                except queue.Empty:
                    break
                console.handle(event)
                handled = True

            if not handled:
                console.tick()
            time.sleep(0.08)

        console.finish_line()

        if fatal_error_event.is_set():
            if args.debug:
                if live_log_handler is not None:
                    root_logger.removeHandler(live_log_handler)
                    live_log_handler.close()
                    live_log_handler = None
                log_path = report_log(args)
                print(f"Debug log saved to {log_path}")
            # Keep the hashes and results of everything read before the crash.
            report_evidence(args.output_dir)
            log_error_and_exit(fatal_error_message, title="Thread Exception")

    evidence_failed = report_evidence(args.output_dir) if should_parse else False

    if args.debug:
        if live_log_handler is not None:
            root_logger.removeHandler(live_log_handler)
            live_log_handler.close()
        log_path = report_log(args)
        print(f"Debug log saved to {log_path}")

    sys.exit(1 if evidence_failed else 0)


if __name__ == '__main__':
    main()
