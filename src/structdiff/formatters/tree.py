from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import PurePosixPath

from rich.console import Console
from rich.text import Text
from rich.tree import Tree

from structdiff.models import ChangeKind, ModuleDiff, SymbolDiff, SymbolKind

_MARKERS = {
    ChangeKind.ADDED: ("+", "green"),
    ChangeKind.DELETED: ("-", "red"),
    ChangeKind.MODIFIED: ("~", "yellow"),
    ChangeKind.SIGNATURE_CHANGED: ("~", "yellow"),
    ChangeKind.BODY_ONLY: ("~", "dim yellow"),
    ChangeKind.RENAMED: ("~", "yellow"),
}
_MODULE_TAGS = {
    ChangeKind.ADDED: "NEW MODULE",
    ChangeKind.DELETED: "DELETED",
    ChangeKind.RENAMED: "RENAMED",
}
_SYMBOL_TAGS = {
    ChangeKind.DELETED: "DELETED",
    ChangeKind.SIGNATURE_CHANGED: "SIGNATURE",
    ChangeKind.BODY_ONLY: "BODY ONLY",
}
_SUMMARY_LABELS = (
    (ChangeKind.ADDED, "+", "added"),
    (ChangeKind.MODIFIED, "~", "modified"),
    (ChangeKind.DELETED, "-", "deleted"),
    (ChangeKind.RENAMED, "~", "renamed"),
)


def _label(content: str, change: ChangeKind, tag: str | None = None) -> Text:
    marker, style = _MARKERS[change]
    label = Text(f"{marker} {content}", style=style)
    if tag is not None:
        label.append(f" [{tag}]", style="dim cyan")
    return label


def _add_symbol(parent: Tree, symbol: SymbolDiff) -> None:
    signature = (
        symbol.before_signature
        if symbol.change == ChangeKind.DELETED
        else symbol.after_signature
    ) or ""
    if symbol.kind == SymbolKind.FIELD:
        content = f"field: {symbol.name}"
        if signature:
            content += f": {signature}"
    elif symbol.kind == SymbolKind.CLASS:
        content = f"class {symbol.name}{signature}"
    elif signature.startswith("async "):
        content = f"async def {symbol.name}{signature.removeprefix('async ')}"
    else:
        content = f"def {symbol.name}{signature}"

    branch = parent.add(_label(content, symbol.change, _SYMBOL_TAGS.get(symbol.change)))
    for child in symbol.children:
        _add_symbol(branch, child)


def _add_module(parent: Tree, diff: ModuleDiff) -> None:
    name = PurePosixPath(diff.path).name
    if diff.old_path and diff.old_path != diff.path:
        previous = PurePosixPath(diff.old_path)
        if previous.parent == PurePosixPath(diff.path).parent:
            name = f"{previous.name} -> {name}"
        else:
            name = f"{diff.old_path} -> {name}"
    branch = parent.add(_label(name, diff.status, _MODULE_TAGS.get(diff.status)))

    if diff.imports_added:
        imports = ", ".join(diff.imports_added)
        if diff.status == ChangeKind.ADDED:
            branch.add(Text(f"imports: {imports}"))
        else:
            branch.add(_label(f"imports: {imports}", ChangeKind.ADDED))
    if diff.imports_removed:
        branch.add(
            _label(f"imports: {', '.join(diff.imports_removed)}", ChangeKind.DELETED)
        )

    for symbol in diff.symbols:
        _add_symbol(branch, symbol)


class TreeFormatter:
    def render(self, diffs: Sequence[ModuleDiff], console: Console) -> None:
        if not diffs:
            console.print("No structural changes detected.")
            return

        directories: dict[PurePosixPath, list[ModuleDiff]] = defaultdict(list)
        for diff in diffs:
            directories[PurePosixPath(diff.path).parent].append(diff)

        for directory, modules in sorted(directories.items()):
            counts = Counter(module.status for module in modules)
            summary = ", ".join(
                f"{marker}{counts[change]} {label}"
                for change, marker, label in _SUMMARY_LABELS
                if counts[change]
            )
            noun = "file" if len(modules) == 1 else "files"
            root = Tree(
                Text(f"{directory}/ ({len(modules)} {noun} changed: {summary})")
            )
            for module in sorted(modules, key=lambda module: module.path):
                _add_module(root, module)
            console.print(root)
