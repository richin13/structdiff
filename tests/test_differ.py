from structdiff.differ import diff_modules
from structdiff.models import ChangeKind, ModuleSnapshot, Symbol, SymbolDiff, SymbolKind


def test_added_and_deleted_module():
    child = Symbol("id", SymbolKind.FIELD, "int")
    user = Symbol("User", SymbolKind.CLASS, "(Base)", children=[child])
    snapshot = ModuleSnapshot("models.py", ["typing"], [user])

    added = diff_modules(None, snapshot)
    assert added is not None
    assert added.status == ChangeKind.ADDED
    assert added.imports_added == ["typing"]
    assert added.symbols[0].children == [
        SymbolDiff("id", SymbolKind.FIELD, ChangeKind.ADDED, after_signature="int")
    ]

    deleted = diff_modules(snapshot, None)
    assert deleted is not None
    assert deleted.status == ChangeKind.DELETED
    assert deleted.imports_removed == ["typing"]
    assert deleted.symbols[0].children == [
        SymbolDiff("id", SymbolKind.FIELD, ChangeKind.DELETED, before_signature="int")
    ]


def test_class_children_and_import_changes():
    before = ModuleSnapshot(
        "service.py",
        ["old", "stable"],
        [
            Symbol(
                "Service",
                SymbolKind.CLASS,
                "(Base)",
                children=[
                    Symbol("signature", SymbolKind.METHOD, "(self)", body_hash="x"),
                    Symbol("body", SymbolKind.METHOD, "(self)", body_hash="x"),
                    Symbol("timeout", SymbolKind.FIELD, "int = 1"),
                    Symbol("stable", SymbolKind.METHOD, "(self)"),
                ],
            ),
        ],
    )
    after = ModuleSnapshot(
        "service.py",
        ["stable", "new", "new"],
        [
            Symbol(
                "Service",
                SymbolKind.CLASS,
                "(Base)",
                children=[
                    Symbol(
                        "signature", SymbolKind.METHOD, "(self, arg)", body_hash="y"
                    ),
                    Symbol("body", SymbolKind.METHOD, "(self)", body_hash="y"),
                    Symbol("timeout", SymbolKind.FIELD, "int = 2"),
                    Symbol("stable", SymbolKind.METHOD, "(self)"),
                ],
            ),
        ],
    )

    diff = diff_modules(before, after)
    assert diff is not None
    assert diff.imports_added == ["new"]
    assert diff.imports_removed == ["old"]
    cls = diff.symbols[0]
    assert cls.change == ChangeKind.MODIFIED
    assert [(child.name, child.change) for child in cls.children] == [
        ("signature", ChangeKind.SIGNATURE_CHANGED),
        ("body", ChangeKind.BODY_ONLY),
        ("timeout", ChangeKind.MODIFIED),
    ]

    filtered = diff_modules(before, after, hide_body_only=True)
    assert filtered is not None
    assert filtered.symbols[0].after_signature == "(Base)"
    assert [child.name for child in filtered.symbols[0].children] == [
        "signature",
        "timeout",
    ]


def test_omit_class_when_only_body_only_child_is_hidden():
    before_method = Symbol("method", SymbolKind.METHOD, "(self)", body_hash="x")
    after_method = Symbol("method", SymbolKind.METHOD, "(self)", body_hash="y")
    before = ModuleSnapshot(
        "service.py",
        [],
        [
            Symbol("Service", SymbolKind.CLASS, children=[before_method]),
        ],
    )
    after = ModuleSnapshot(
        "service.py",
        [],
        [
            Symbol("Service", SymbolKind.CLASS, children=[after_method]),
        ],
    )

    assert diff_modules(before, before) is None
    assert diff_modules(before, after, hide_body_only=True) is None
    assert diff_modules(None, None) is None


def test_rename_and_decorator_changes():
    before = ModuleSnapshot("old.py", [], [Symbol("f", SymbolKind.FUNCTION, "()")])
    renamed = diff_modules(before, ModuleSnapshot("new.py", [], before.symbols))
    assert renamed is not None
    assert renamed.status == ChangeKind.RENAMED
    assert renamed.old_path == "old.py"
    assert renamed.symbols == []

    after = ModuleSnapshot(
        "new.py",
        [],
        [
            Symbol("f", SymbolKind.FUNCTION, "()", decorators=["cached"]),
        ],
    )
    changed = diff_modules(before, after, hide_body_only=True)
    assert changed is not None
    assert changed.symbols == [
        SymbolDiff("f", SymbolKind.FUNCTION, ChangeKind.MODIFIED, "()", "()")
    ]


def test_match_property_getter_and_setter_independently():
    getter = Symbol("price", SymbolKind.METHOD, "(self)", ["property"], "x")
    changed_getter = Symbol("price", SymbolKind.METHOD, "(self)", ["property"], "y")
    setter = Symbol("price", SymbolKind.METHOD, "(self, value)", ["price.setter"])
    before = ModuleSnapshot(
        "model.py",
        [],
        [
            Symbol("Item", SymbolKind.CLASS, children=[getter, setter]),
        ],
    )
    after = ModuleSnapshot(
        "model.py",
        [],
        [
            Symbol("Item", SymbolKind.CLASS, children=[changed_getter]),
        ],
    )

    diff = diff_modules(before, after)
    assert diff is not None
    assert diff.symbols[0].children == [
        SymbolDiff(
            "price", SymbolKind.METHOD, ChangeKind.BODY_ONLY, "(self)", "(self)"
        ),
        SymbolDiff("price", SymbolKind.METHOD, ChangeKind.DELETED, "(self, value)"),
    ]
