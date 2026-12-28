"""Test helper for recording and stubbing Toga 0.6 Window.dialog calls."""

from __future__ import annotations

from typing import Any, Optional
from unittest.mock import AsyncMock

_DEFAULT_RESULTS: dict[str, Any] = {
    "ConfirmDialog": True,
    "QuestionDialog": True,
}


class DialogRecorder:
    """Stand-in for ``window.dialog`` that records dialog objects and returns stub results."""

    def __init__(self, results: Optional[list[Any]] = None, *, path: Any = None):
        self.calls: list[Any] = []
        self._results = list(results or [])
        self.path = path
        self.mock = AsyncMock(side_effect=self._handle)

    async def _handle(self, dialog: Any) -> Any:
        self.calls.append(dialog)
        kind = type(dialog).__name__
        if kind in ("OpenFileDialog", "SaveFileDialog", "SelectFolderDialog"):
            return self.path
        if self._results:
            return self._results.pop(0)
        return _DEFAULT_RESULTS.get(kind)

    def kinds(self) -> list[str]:
        return [type(dialog).__name__ for dialog in self.calls]

    def count(self, kind: Optional[str] = None) -> int:
        return len(self.calls) if kind is None else self.kinds().count(kind)

    def titles(self) -> list[str]:
        return [self._title(dialog) for dialog in self.calls]

    def messages(self) -> list[str]:
        return [self._message(dialog) for dialog in self.calls]

    @staticmethod
    def _native(dialog: Any) -> Any:
        return getattr(getattr(dialog, "_impl", None), "native", None)

    @classmethod
    def _title(cls, dialog: Any) -> str:
        native = cls._native(dialog)
        return getattr(native, "messageText", None) or getattr(native, "title", None)

    @classmethod
    def _message(cls, dialog: Any) -> str:
        return getattr(cls._native(dialog), "informativeText", None)


def install_dialog_recorder(window: Any, **kwargs: Any) -> DialogRecorder:
    """Install a :class:`DialogRecorder` on ``window.dialog`` and return it."""
    recorder = DialogRecorder(**kwargs)
    window.dialog = recorder.mock
    return recorder
