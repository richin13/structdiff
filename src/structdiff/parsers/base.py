from typing import Protocol

from structdiff.models import ModuleSnapshot


class LanguageParser(Protocol):
    def parse(self, path: str, source: bytes) -> ModuleSnapshot:
        """Extract a module snapshot from source bytes."""
