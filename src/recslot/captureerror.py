"""Why recslot cannot record a window or a display itself."""

from recslot.i18n import catalog, t


class CaptureError(RuntimeError):
    """Nothing can be recorded, or the recording could not be saved.

    ``key`` is the message under ``error.capture``.
    """

    def __init__(self, key: str, **values: object) -> None:
        self.key = key
        self._values = values
        super().__init__(self.reason())

    def reason(self) -> str:
        """Why, in the display language."""
        return t(f"error.capture.{self.key}", **self._values)

    def reason_en(self) -> str:
        """Why, in English (log lines stay in English)."""
        return catalog("en")[f"error.capture.{self.key}"].format(**self._values)
