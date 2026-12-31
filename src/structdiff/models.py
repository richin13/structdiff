from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ChangeKind(str, Enum):
    ADDED = "added"
    DELETED = "deleted"
    MODIFIED = "modified"
    SIGNATURE_CHANGED = "signature_changed"
    BODY_ONLY = "body_only"
    RENAMED = "renamed"


class SymbolKind(str, Enum):
    CLASS = "class"
    FUNCTION = "function"
    METHOD = "method"
    FIELD = "field"


@dataclass
class Symbol:
    name: str
    kind: SymbolKind
    signature: str | None = None
    decorators: list[str] = field(default_factory=list)
    body_hash: str = ""
    children: list[Symbol] = field(default_factory=list)


@dataclass
class ModuleSnapshot:
    path: str
    imports: list[str]
    symbols: list[Symbol]


@dataclass
class SymbolDiff:
    name: str
    kind: SymbolKind
    change: ChangeKind
    before_signature: str | None = None
    after_signature: str | None = None
    children: list[SymbolDiff] = field(default_factory=list)


@dataclass
class ModuleDiff:
    path: str
    status: ChangeKind
    old_path: str | None = None
    imports_added: list[str] = field(default_factory=list)
    imports_removed: list[str] = field(default_factory=list)
    symbols: list[SymbolDiff] = field(default_factory=list)
