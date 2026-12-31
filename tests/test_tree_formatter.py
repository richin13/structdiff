from io import StringIO

from rich.console import Console

from structdiff.formatters import get_formatter
from structdiff.models import ChangeKind, ModuleDiff, SymbolDiff, SymbolKind


def test_tree_groups_modules_and_prints_change_tags():
    output = StringIO()
    console = Console(file=output, width=120)
    formatter = get_formatter("tree")
    assert formatter is not None
    formatter.render(
        [
            ModuleDiff(
                "billing/service.py",
                ChangeKind.MODIFIED,
                imports_added=["billing.webhooks"],
                symbols=[
                    SymbolDiff(
                        "charge",
                        SymbolKind.FUNCTION,
                        ChangeKind.SIGNATURE_CHANGED,
                        after_signature="async (amount: int) -> Receipt",
                    ),
                    SymbolDiff(
                        "cancel",
                        SymbolKind.FUNCTION,
                        ChangeKind.BODY_ONLY,
                        after_signature="() -> list[str]",
                    ),
                    SymbolDiff(
                        "refund",
                        SymbolKind.FUNCTION,
                        ChangeKind.DELETED,
                        before_signature="() -> None",
                    ),
                ],
            ),
            ModuleDiff(
                "billing/[green].py", ChangeKind.ADDED, imports_added=["stripe"]
            ),
            ModuleDiff(
                "billing/models.py", ChangeKind.RENAMED, old_path="legacy/models.py"
            ),
        ],
        console,
    )

    rendered = output.getvalue()
    assert "billing/ (3 files changed: +1 added, ~1 modified, ~1 renamed)" in rendered
    assert "├── + [green].py [NEW MODULE]" in rendered
    assert "imports: stripe" in rendered
    assert "legacy/models.py -> models.py [RENAMED]" in rendered
    assert "+ imports: billing.webhooks" in rendered
    assert "~ async def charge(amount: int) -> Receipt [SIGNATURE]" in rendered
    assert "~ def cancel() -> list[str] [BODY ONLY]" in rendered
    assert "- def refund() -> None [DELETED]" in rendered


def test_tree_handles_empty_diff():
    output = StringIO()
    formatter = get_formatter("tree")
    assert formatter is not None
    formatter.render([], Console(file=output))
    assert output.getvalue() == "No structural changes detected.\n"
    assert get_formatter("json") is None
