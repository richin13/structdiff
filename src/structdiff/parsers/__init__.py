from pathlib import PurePath

from structdiff.parsers.base import LanguageParser
from structdiff.parsers.python import PythonParser

_PARSERS: dict[str, type[LanguageParser]] = {".py": PythonParser}


def get_parser(path: str) -> LanguageParser | None:
    parser = _PARSERS.get(PurePath(path).suffix)
    return parser() if parser else None
