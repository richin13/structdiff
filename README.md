# structdiff

`structdiff` shows structural changes in Python files tracked by Git. It reports changes to imports, classes, fields, functions, and methods as a tree.

## Install

Install the `git-structdiff` package with [uv](https://docs.astral.sh/uv/) to make the `structdiff` command available globally. Python 3.12 or later and Git are required.

```bash
uv tool install git-structdiff
```

For an editable install from a local checkout, run `uv tool install --editable .` in the project directory.

To install with pip instead, activate a virtual environment and run `pip install git-structdiff`. For an editable install in that environment, run `pip install -e .` in the project directory.

## Usage

Run `structdiff` inside a Git repository to compare tracked working tree changes, including staged changes, with `HEAD`.

```bash
structdiff
structdiff HEAD
structdiff main..HEAD
structdiff --hide-body-only
structdiff --format tree
```

A single commit is compared with its first parent. A root commit compares with an empty tree. `--hide-body-only` hides changes limited to function or method bodies. The tree format is the only output format in this release.

For example, changing `greet()` to `greet(name)` can produce this output.

```text
./ (1 file changed: ~1 modified)
└── ~ example.py
    └── ~ def greet(name) [SIGNATURE]
```

## Limitations

- Only Python files are parsed.
- Untracked files are omitted. Stage a new file to include it.
- Working tree symlinks are skipped.
- The output describes structural changes and does not replace a line diff.

## Development

Install [uv](https://docs.astral.sh/uv/) and run the tests from the project directory.

```bash
uv sync
uv run pytest
```
