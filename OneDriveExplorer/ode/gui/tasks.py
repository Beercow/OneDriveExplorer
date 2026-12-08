"""Tk-aware background task execution and UI dispatch."""
from __future__ import annotations

import queue
import threading
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class TaskHandle:
    thread: threading.Thread
    tag: str | None = None


class TkTaskRunner:
    """Run work on a daemon thread and marshal completion back to Tk.

    Existing commands can migrate to this incrementally.  The runner avoids
    duplicating the ``Thread + root.after`` polling pattern throughout the GUI.
    """

    def __init__(self, root, poll_ms: int = 200):
        self.root = root
        self.poll_ms = poll_ms

    def run(
        self,
        work: Callable[..., Any],
        *args: Any,
        on_complete: Callable[[TaskHandle], Any] | None = None,
        tag: str | None = None,
        daemon: bool = True,
        **kwargs: Any,
    ) -> TaskHandle:
        thread = threading.Thread(
            target=work,
            args=args,
            kwargs=kwargs,
            daemon=daemon,
        )
        handle = TaskHandle(thread=thread, tag=tag)
        thread.start()
        if on_complete is not None:
            self._poll(handle, on_complete)
        return handle

    def _poll(self, handle: TaskHandle, callback: Callable[[TaskHandle], Any]):
        if handle.thread.is_alive():
            self.root.after(self.poll_ms, self._poll, handle, callback)
            return
        callback(handle)


class TkDispatcher:
    """Marshal arbitrary callbacks onto the thread that owns the Tk root.

    Worker threads never call ``root.after`` directly.  They only enqueue work;
    a lightweight poller created on the Tk thread drains the queue.  ``call`` is
    synchronous and is useful when worker code needs a value from a widget,
    while ``post`` is fire-and-forget.
    """

    def __init__(self, root, poll_ms: int = 25):
        self.root = root
        self.poll_ms = poll_ms
        self.owner_thread = threading.get_ident()
        self._queue: queue.Queue = queue.Queue()
        self._active = True
        self.root.after(self.poll_ms, self._drain)

    def on_tk_thread(self) -> bool:
        return threading.get_ident() == self.owner_thread

    def post(self, callback: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        if self.on_tk_thread():
            callback(*args, **kwargs)
            return
        self._queue.put((callback, args, kwargs, None, None))

    def call(self, callback: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        if self.on_tk_thread():
            return callback(*args, **kwargs)

        done = threading.Event()
        outcome: dict[str, Any] = {}
        self._queue.put((callback, args, kwargs, done, outcome))
        done.wait()
        if "error" in outcome:
            raise outcome["error"]
        return outcome.get("result")

    def close(self) -> None:
        self._active = False

    def _drain(self) -> None:
        while True:
            try:
                callback, args, kwargs, done, outcome = self._queue.get_nowait()
            except queue.Empty:
                break

            try:
                result = callback(*args, **kwargs)
                if outcome is not None:
                    outcome["result"] = result
            except BaseException as exc:
                if outcome is not None:
                    outcome["error"] = exc
            finally:
                if done is not None:
                    done.set()

        if self._active:
            self.root.after(self.poll_ms, self._drain)
