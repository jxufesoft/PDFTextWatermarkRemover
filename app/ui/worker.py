# -*- coding: utf-8 -*-
"""后台批处理线程（Qt 线程 + 信号）。"""

from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QThread, Signal

from ..core.batch import BatchOptions, BatchRunner

LOGGER = logging.getLogger(__name__)

EVENT_ERROR = "error"


class WatermarkWorker(QThread):
    """在后台线程里跑 BatchRunner，通过 notify 信号把事件送回界面线程。"""

    notify = Signal(str, object)

    def __init__(self, options: BatchOptions, inputs, parent=None) -> None:
        super().__init__(parent)
        self._options = options
        self._inputs = list(inputs)
        self._cancel_event = threading.Event()

    def cancel(self) -> None:
        """请求取消（线程安全）。"""
        self._cancel_event.set()

    def is_cancelled(self) -> bool:
        return self._cancel_event.is_set()

    def run(self) -> None:  # noqa: D401 - QThread 入口
        runner = BatchRunner(self._options)

        def on_event(event, payload) -> None:
            self.notify.emit(event, payload)

        def cancel() -> bool:
            return self._cancel_event.is_set()

        try:
            runner.run(self._inputs, on_event=on_event, cancel=cancel)
        except Exception as exc:  # noqa: BLE001 - 线程内兜底
            LOGGER.exception("批处理线程出现未预料的异常")
            self.notify.emit(EVENT_ERROR, {"message": str(exc)})
