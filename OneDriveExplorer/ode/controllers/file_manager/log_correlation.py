"""ODL log correlation and Log Entries tab rendering.

Correlation used to rescan every ODL dataframe for every click while also
allowing several correlation threads to race each other.  This module keeps
ODL data access separate from Tk rendering:

* loaded log dataframes are discovered from the application's backing registry,
  not by walking Tk widgets;
* ``Params`` is normalized once per source-set and reused across clicks;
* query results are cached with a bounded LRU;
* selection changes are debounced and only one scan runs at a time;
* every request carries a generation number, so stale results can never replace
  the newest selection; and
* worker threads never touch Tk.  They publish results to a queue drained by
  the Tk thread.
"""

from __future__ import annotations

import base64
import logging
import queue
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Iterable

import pandas as pd

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class _LogSource:
    """Immutable snapshot of one loaded ODL dataframe reference."""

    key: str
    dataframe: pd.DataFrame


@dataclass(frozen=True)
class _CorrelationRequest:
    generation: int
    values: tuple[str, ...]
    sources: tuple[_LogSource, ...]


class LogCorrelationStore:
    """Reusable, UI-neutral ODL correlation store.

    The expensive ``Params`` string conversion/case-fold is done only when the
    loaded source set changes.  Individual searches remain a vectorized literal
    substring test, preserving the historical ODE correlation semantics while
    avoiding regex surprises and repeated dtype conversion.
    """

    def __init__(self, cache_size: int = 128):
        self.cache_size = max(1, int(cache_size))
        self._signature = None
        self._datasets: list[tuple[pd.DataFrame, pd.Series]] = []
        self._cache: OrderedDict[str, tuple[tuple[int, tuple[int, ...]], ...]] = OrderedDict()
        self._lock = threading.RLock()
        self.rebuild_count = 0
        self.cache_hits = 0

    @staticmethod
    def signature(sources: Iterable[_LogSource]):
        return tuple(
            (source.key, id(source.dataframe), len(source.dataframe))
            for source in sources
        )

    def _ensure_sources(self, sources: tuple[_LogSource, ...]) -> None:
        signature = self.signature(sources)
        if signature == self._signature:
            return

        datasets: list[tuple[pd.DataFrame, pd.Series]] = []
        for source in sources:
            dataframe = source.dataframe
            if dataframe is None or dataframe.empty or "Params" not in dataframe.columns:
                continue

            # This is intentionally materialized once.  Previously every click
            # ran astype('string') and case-insensitive matching from scratch on
            # every loaded log dataframe.
            params = dataframe["Params"].astype("string").fillna("").str.casefold()
            datasets.append((dataframe, params))

        self._datasets = datasets
        self._signature = signature
        self._cache.clear()
        self.rebuild_count += 1

    @property
    def current_signature(self):
        with self._lock:
            return self._signature

    def clear(self) -> None:
        with self._lock:
            self._signature = None
            self._datasets.clear()
            self._cache.clear()

    def prepare(self, sources: tuple[_LogSource, ...]) -> None:
        """Normalize a source-set without running a query.

        This is used by the GUI's idle pre-warm so the first user click does
        not have to pay the one-time Params conversion cost.
        """
        with self._lock:
            self._ensure_sources(sources)

    def query(self, sources: tuple[_LogSource, ...], term: str) -> pd.DataFrame:
        with self._lock:
            self._ensure_sources(sources)

            needle = str(term or "").strip().casefold()
            if not needle or not self._datasets:
                return pd.DataFrame()

            cached = self._cache.get(needle)
            if cached is not None:
                self.cache_hits += 1
                self._cache.move_to_end(needle)
                return self._materialize(cached)

            matches: list[tuple[int, tuple[int, ...]]] = []
            for dataset_index, (_dataframe, params) in enumerate(self._datasets):
                # regex=False is both faster and more correct for resource IDs and
                # hashes containing regex metacharacters.
                mask = params.str.contains(needle, regex=False, na=False)
                if bool(mask.any()):
                    positions = tuple(mask.to_numpy().nonzero()[0].tolist())
                    matches.append((dataset_index, positions))

            frozen = tuple(matches)
            self._cache[needle] = frozen
            self._cache.move_to_end(needle)
            while len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)

            return self._materialize(frozen)

    def _materialize(self, matches: tuple[tuple[int, tuple[int, ...]], ...]) -> pd.DataFrame:
        frames = []
        for dataset_index, positions in matches:
            dataframe, _params = self._datasets[dataset_index]
            if positions:
                frames.append(dataframe.iloc[list(positions)])

        if not frames:
            if self._datasets:
                return self._datasets[0][0].iloc[0:0].copy()
            return pd.DataFrame()

        if len(frames) == 1:
            return frames[0].copy()
        return pd.concat(frames, axis=0, copy=False)


class LogCorrelation:
    """Coordinate selection changes, background correlation, and Tk rendering."""

    def __init__(
        self,
        manager,
        root,
        info_frame,
        info_notebook,
        tree,
        stop_event,
        table_class,
        log_panel_class=None,
        user_logs=None,
        debounce_ms: int = 120,
    ):
        self.manager = manager
        self.root = root
        self.info_frame = info_frame
        self.info_notebook = info_notebook
        self.tree = tree
        # Retained for constructor compatibility.  Generation-based cancellation
        # replaces the old shared Event race.
        self.stop_event = stop_event
        self.table_class = table_class
        self.log_panel_class = log_panel_class
        self.user_logs = user_logs if user_logs is not None else {}
        self.debounce_ms = max(0, int(debounce_ms))

        self.store = LogCorrelationStore()
        self._generation = 0
        self._latest_request: _CorrelationRequest | None = None
        self._debounce_id = None
        self._worker_running = False
        self._warm_running = False
        self._warm_after_id = None
        self._result_queue: queue.Queue = queue.Queue()
        self._closed = False

        # Created on the Tk thread and continuously drains worker results there.
        self.root.after(25, self._drain_results)

    @property
    def tv2(self):
        return self.manager.tv2

    @property
    def parent(self):
        return self.manager.parent

    def cancel_pending(self, *, clear: bool = False) -> None:
        """Cancel pending/current-selection correlation without blocking Tk.

        The worker itself is intentionally not joined.  Incrementing the
        generation makes any result it eventually produces stale, allowing
        navigation to continue immediately.
        """
        self._generation += 1
        self._latest_request = None
        if self._debounce_id is not None:
            try:
                self.root.after_cancel(self._debounce_id)
            except Exception:
                pass
            self._debounce_id = None
        if clear:
            self._clear_rendered_info()
            try:
                self.info_notebook.tab(self.info_frame, text="Log Entries")
            except Exception:
                pass

    def invalidate(self) -> None:
        """Invalidate in-flight work and pre-warm the newest log registry.

        The store itself is signature-aware, so we do not synchronously clear
        it here.  That keeps the Tk thread from blocking if an older scan is
        currently holding the store lock.
        """
        self._generation += 1
        self._latest_request = None
        if self._debounce_id is not None:
            try:
                self.root.after_cancel(self._debounce_id)
            except Exception:
                pass
            self._debounce_id = None
        if self._warm_after_id is not None:
            try:
                self.root.after_cancel(self._warm_after_id)
            except Exception:
                pass
        # Collapse several log-tab additions into one idle index build.
        self._warm_after_id = self.root.after(300, self._start_warm)

    def close(self) -> None:
        self._closed = True
        if self._debounce_id is not None:
            try:
                self.root.after_cancel(self._debounce_id)
            except Exception:
                pass
        if self._warm_after_id is not None:
            try:
                self.root.after_cancel(self._warm_after_id)
            except Exception:
                pass
        self._generation += 1
        self._latest_request = None

    def _start_warm(self) -> None:
        self._warm_after_id = None
        if self._closed or self._warm_running or self._worker_running:
            return
        sources = self._snapshot_sources()
        if not sources:
            # Release references to unloaded, potentially very large log
            # DataFrames without blocking the Tk thread on a scan lock.
            threading.Thread(
                target=self.store.clear,
                name="odl_correlation_clear",
                daemon=True,
            ).start()
            return
        self._warm_running = True
        threading.Thread(
            target=self._warm_worker,
            args=(sources,),
            name="odl_correlation_index",
            daemon=True,
        ).start()

    def _warm_worker(self, sources: tuple[_LogSource, ...]) -> None:
        try:
            self.store.prepare(sources)
        except Exception as exc:
            log.debug("Unable to pre-warm ODL correlation index: %s", exc)
        finally:
            self._result_queue.put(("warm", None, None))

    def _snapshot_sources(self) -> tuple[_LogSource, ...]:
        sources = []
        for key, table in tuple(self.user_logs.items()):
            try:
                dataframe = getattr(table, "_ode_source_dataframe", table.model.df)
            except (AttributeError, ReferenceError):
                continue
            if isinstance(dataframe, pd.DataFrame):
                sources.append(_LogSource(str(key), dataframe))
        return tuple(sources)

    @staticmethod
    def _extract_prefixed_value(values: tuple[str, ...], prefix: str) -> str:
        prefix_cf = prefix.casefold()
        for raw in values:
            value = str(raw)
            if value.casefold().startswith(prefix_cf):
                return value.split(":", 1)[1].strip() if ":" in value else ""
        return ""

    @classmethod
    def _correlation_term(cls, values: tuple[str, ...]) -> str:
        lowered = tuple(value.casefold() for value in values)
        in_recycle_bin = any("inrecyclebin" in value for value in lowered)

        if in_recycle_bin:
            resource_id = cls._extract_prefixed_value(values, "resourceID:")
            if resource_id:
                return resource_id.split("+", 1)[0].strip()

            for raw in values:
                value = str(raw)
                low = value.casefold()
                if "sha1(" in low or "quickxor(" in low:
                    try:
                        encoded = value.split("(", 1)[1].rsplit(")", 1)[0].strip()
                    except IndexError:
                        continue
                    if "quickxor(" in low:
                        try:
                            return base64.b64decode(encoded).hex()
                        except Exception:
                            return ""
                    return encoded
            return ""

        if any("status:" in value for value in lowered):
            resource_id = cls._extract_prefixed_value(values, "resourceID:")
            if resource_id:
                return resource_id.split("+", 1)[0].strip()

        # Never search for an empty string.  pandas treats contains("") as a
        # match for every row, which previously produced apparently unrelated
        # log entries when a selected item had Status but no ResourceID.
        return ""

    def get_info(self, event):
        """Schedule correlation for the current selection.

        This method is intentionally cheap and must be called on the Tk thread.
        It snapshots only immutable values/DataFrame references, then debounces
        expensive scanning.  Rapid clicks therefore collapse into the newest
        request instead of creating one scan thread per click.
        """
        try:
            selection = event.widget.selection()
        except Exception:
            return
        if not selection:
            return

        iid = selection[0]
        try:
            if event.widget is self.manager.tv3:
                raw_values = self.tv2.item(iid, "values")
            else:
                raw_values = event.widget.item(iid, "values")
        except Exception:
            return

        values = tuple(str(value) for value in raw_values)
        sources = self._snapshot_sources()

        self._generation += 1
        generation = self._generation
        self._latest_request = _CorrelationRequest(generation, values, sources)

        if self._debounce_id is not None:
            try:
                self.root.after_cancel(self._debounce_id)
            except Exception:
                pass
            self._debounce_id = None

        if not sources or len(values) <= 3 or not self._correlation_term(values):
            self._latest_request = None
            self._clear_rendered_info()
            self.info_notebook.tab(self.info_frame, text="Log Entries")
            return

        self._debounce_id = self.root.after(
            self.debounce_ms,
            self._begin_request,
            generation,
        )

    def _begin_request(self, generation: int) -> None:
        self._debounce_id = None
        request = self._latest_request
        if request is None or request.generation != generation or generation != self._generation:
            return

        # Keep a single scanner.  If another selection arrives while it is
        # running, _finish_result immediately launches only the newest pending
        # request after the old scan completes.
        if self._worker_running:
            return

        self._worker_running = True
        self._clear_rendered_info()
        self.info_notebook.tab(self.info_frame, text="Loading... ")
        self.root.update_idletasks()

        thread = threading.Thread(
            target=self._worker,
            args=(request,),
            name="odl_correlation",
            daemon=True,
        )
        thread.start()

    def _worker(self, request: _CorrelationRequest) -> None:
        try:
            term = self._correlation_term(request.values)
            result = self.store.query(request.sources, term)
            self._result_queue.put((request.generation, result, None))
        except BaseException as exc:
            self._result_queue.put((request.generation, None, exc))

    def _drain_results(self) -> None:
        if self._closed:
            return

        while True:
            try:
                generation, result, error = self._result_queue.get_nowait()
            except queue.Empty:
                break
            if generation == "warm":
                self._warm_running = False
                # If more log tabs were added while the old source-set was
                # warming, schedule one final warm for the current registry.
                current_sources = self._snapshot_sources()
                if (
                    current_sources
                    and self.store.current_signature
                    != self.store.signature(current_sources)
                ):
                    self._warm_after_id = self.root.after(50, self._start_warm)
                continue
            self._finish_result(generation, result, error)

        try:
            self.root.after(25, self._drain_results)
        except Exception:
            self._closed = True

    def _finish_result(self, generation: int, result, error) -> None:
        self._worker_running = False

        if error is not None:
            log.error("ODL correlation failed: %s", error, exc_info=(type(error), error, error.__traceback__))

        # Only the current generation may modify the Log Entries tab.  This is
        # the race fix: an old, slow scan can finish after several newer clicks
        # but its result is simply discarded.
        if generation == self._generation:
            if error is None and result is not None and not result.empty:
                self._render_result(result)
            else:
                self._clear_rendered_info()
                self.info_notebook.tab(self.info_frame, text="Log Entries")

        latest = self._latest_request
        if latest is not None and latest.generation > generation:
            # The debounce for the newer click may already have fired while the
            # worker was busy.  Start the newest request now; intermediate
            # selections are intentionally skipped.
            self._begin_request(latest.generation)

    def _clear_rendered_info(self) -> None:
        # PandasTable binds its resize handler to the reusable parent frame.
        # Remove that binding before destroying the current table so a later
        # pane resize cannot call into a dead canvas.  ``MyTable.resized`` also
        # guards already-queued Configure events, so both sides of the teardown
        # race are covered.
        try:
            self.info_frame.unbind("<Configure>")
        except Exception:
            pass

        for child in tuple(self.info_frame.winfo_children()):
            try:
                child.destroy()
            except Exception:
                pass

    def _render_result(self, dataframe: pd.DataFrame) -> None:
        self._clear_rendered_info()

        if self.log_panel_class is not None:
            # Correlation uses the same column-filter engine as normal Log tabs,
            # but intentionally omits the quick-search toolbar.  The active
            # filter strip appears only after a column filter is applied.
            panel = self.log_panel_class(
                self.info_frame,
                dataframe=dataframe,
                maxcellwidth=900,
                show_search=False,
                show_filter_bar=True,
                hide_empty_filter_bar=True,
            )
            panel.pack(fill="both", expand=True)
        else:
            # Compatibility fallback for callers that do not inject the panel.
            pt = self.table_class(
                self.info_frame,
                dataframe=dataframe,
                maxcellwidth=900,
                showtoolbar=False,
                showstatusbar=False,
                enable_menus=True,
                editable=False,
            )
            pt.adjustColumnWidths()
            pt.show()
            pt.redraw()
        self.info_notebook.tab(self.info_frame, text="Log Entries")
