from collections.abc import Sequence
from typing import Protocol

from rich.console import Console

from structdiff.models import ModuleDiff


class Formatter(Protocol):
    def render(self, diffs: Sequence[ModuleDiff], console: Console) -> None:
        """Print module changes to the console."""
