"""Non-blocking QThreadPool runner bridging background HTTP calls to Qt signals."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _WorkerSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(object)


class _CallableWorker(QRunnable):
    def __init__(self, fn: Callable[[], Any]) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.fn = fn
        self.signals = _WorkerSignals()

    def run(self) -> None:
        try:
            result = self.fn()
        except Exception as exc:
            try:
                self.signals.failed.emit(exc)
            except RuntimeError:
                pass
        else:
            try:
                self.signals.succeeded.emit(result)
            except RuntimeError:
                pass


class AsyncTaskRunner(QObject):
    """Dispatches blocking I/O onto QThreadPool and delivers results on the Qt UI thread."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance()
        self._active: set[_CallableWorker] = set()
        self._cancelled = False

    def shutdown(self, wait_ms: int = 2000) -> None:
        """Stop accepting new callbacks and wait briefly for in-flight workers."""
        self._cancelled = True
        self._pool.waitForDone(wait_ms)
        self._active.clear()

    def submit(
        self,
        fn: Callable[[], Any],
        on_success: Callable[[Any], None],
        on_error: Callable[[Exception], None],
    ) -> None:
        if self._cancelled:
            return
        worker = _CallableWorker(fn)
        self._active.add(worker)

        def _cleanup() -> None:
            self._active.discard(worker)

        def _ok(res: Any) -> None:
            _cleanup()
            if not self._cancelled:
                on_success(res)

        def _err(exc: Exception) -> None:
            _cleanup()
            if not self._cancelled:
                on_error(exc)

        worker.signals.succeeded.connect(_ok)
        worker.signals.failed.connect(_err)
        self._pool.start(worker)
