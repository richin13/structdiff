from structdiff.formatters.base import Formatter
from structdiff.formatters.tree import TreeFormatter

_FORMATTERS: dict[str, type[Formatter]] = {"tree": TreeFormatter}


def get_formatter(name: str) -> Formatter | None:
    formatter = _FORMATTERS.get(name)
    return formatter() if formatter else None
