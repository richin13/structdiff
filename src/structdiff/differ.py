from collections import defaultdict, deque

from .models import (
    ChangeKind,
    ModuleDiff,
    ModuleSnapshot,
    Symbol,
    SymbolDiff,
    SymbolKind,
)


def diff_modules(
    before: ModuleSnapshot | None,
    after: ModuleSnapshot | None,
    *,
    hide_body_only: bool = False,
) -> ModuleDiff | None:
    if before is None and after is None:
        return None

    if before is None:
        assert after is not None
        return ModuleDiff(
            after.path,
            ChangeKind.ADDED,
            imports_added=sorted(set(after.imports)),
            symbols=[
                _whole_symbol(symbol, ChangeKind.ADDED) for symbol in after.symbols
            ],
        )

    if after is None:
        return ModuleDiff(
            before.path,
            ChangeKind.DELETED,
            imports_removed=sorted(set(before.imports)),
            symbols=[
                _whole_symbol(symbol, ChangeKind.DELETED) for symbol in before.symbols
            ],
        )

    added = sorted(set(after.imports) - set(before.imports))
    removed = sorted(set(before.imports) - set(after.imports))
    symbols = _diff_symbols(
        before.symbols, after.symbols, hide_body_only=hide_body_only
    )
    renamed = before.path != after.path
    if not (renamed or added or removed or symbols):
        return None

    return ModuleDiff(
        after.path,
        ChangeKind.RENAMED if renamed else ChangeKind.MODIFIED,
        old_path=before.path if renamed else None,
        imports_added=added,
        imports_removed=removed,
        symbols=symbols,
    )


def _whole_symbol(symbol: Symbol, change: ChangeKind) -> SymbolDiff:
    return SymbolDiff(
        symbol.name,
        symbol.kind,
        change,
        before_signature=symbol.signature if change == ChangeKind.DELETED else None,
        after_signature=symbol.signature if change == ChangeKind.ADDED else None,
        children=[_whole_symbol(child, change) for child in symbol.children],
    )


def _diff_symbols(
    before: list[Symbol], after: list[Symbol], *, hide_body_only: bool
) -> list[SymbolDiff]:
    # Pair matching signatures and decorators first so that adding a
    # property setter or overload does not displace an existing definition.
    old_by_signature = defaultdict(deque)
    for index, symbol in enumerate(before):
        key = (symbol.kind, symbol.name, symbol.signature, tuple(symbol.decorators))
        old_by_signature[key].append(index)

    matches = {}
    matched_before = set()
    for index, symbol in enumerate(after):
        key = (symbol.kind, symbol.name, symbol.signature, tuple(symbol.decorators))
        if old_by_signature[key]:
            old_index = old_by_signature[key].popleft()
            matches[index] = old_index
            matched_before.add(old_index)

    old_by_name = defaultdict(deque)
    for index, symbol in enumerate(before):
        if index not in matched_before:
            old_by_name[symbol.kind, symbol.name].append(index)

    changes = []
    for index, symbol in enumerate(after):
        old_index = matches.get(index)
        remaining = old_by_name[symbol.kind, symbol.name]
        if old_index is None and remaining:
            old_index = remaining.popleft()
            matched_before.add(old_index)
        if old_index is None:
            changes.append(_whole_symbol(symbol, ChangeKind.ADDED))
            continue
        change = _diff_symbol(before[old_index], symbol, hide_body_only=hide_body_only)
        if change is not None:
            changes.append(change)

    changes.extend(
        _whole_symbol(symbol, ChangeKind.DELETED)
        for index, symbol in enumerate(before)
        if index not in matched_before
    )
    return changes


def _diff_symbol(
    before: Symbol, after: Symbol, *, hide_body_only: bool
) -> SymbolDiff | None:
    signature_changed = before.signature != after.signature
    decorators_changed = before.decorators != after.decorators
    children = _diff_symbols(
        before.children, after.children, hide_body_only=hide_body_only
    )

    if after.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD) and signature_changed:
        change = ChangeKind.SIGNATURE_CHANGED
    elif signature_changed or decorators_changed or children:
        change = ChangeKind.MODIFIED
    elif (
        after.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD)
        and not hide_body_only
        and before.body_hash != after.body_hash
    ):
        change = ChangeKind.BODY_ONLY
    else:
        return None

    return SymbolDiff(
        after.name,
        after.kind,
        change,
        before_signature=before.signature,
        after_signature=after.signature,
        children=children,
    )
