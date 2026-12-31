"""Command-line interface for structural diffs."""

from typing import Annotated

import typer
from rich.console import Console

from structdiff import differ, formatters, git, parsers

app = typer.Typer(add_completion=False)


@app.command()
def main(
    ref_range: Annotated[
        str | None, typer.Argument(help="Commit, or base..head range.")
    ] = None,
    format_name: Annotated[
        str, typer.Option("--format", "-f", help="Output format.")
    ] = "tree",
    hide_body_only: Annotated[
        bool, typer.Option(help="Hide body-only changes.")
    ] = False,
) -> None:
    formatter = formatters.get_formatter(format_name)
    if formatter is None:
        typer.echo(f"Unknown format: {format_name}", err=True)
        raise typer.Exit(2)
    try:
        files = git.changed_files(
            ref_range, supports_path=lambda path: parsers.get_parser(path) is not None
        )
    except git.GitError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from exc

    diffs = []
    for file in files:
        before_parser = parsers.get_parser(file.old_path) if file.old_path else None
        after_parser = parsers.get_parser(file.path) if file.path else None
        before = (
            before_parser.parse(file.old_path, file.before)
            if before_parser and file.before is not None
            else None
        )
        after = (
            after_parser.parse(file.path, file.after)
            if after_parser and file.after is not None
            else None
        )
        if before is None and after is None:
            continue
        result = differ.diff_modules(before, after, hide_body_only=hide_body_only)
        if result is not None:
            diffs.append(result)
    formatter.render(diffs, Console())
