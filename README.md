# structdiff

structdiff shows how Python imports, classes, and functions change in Git. It prints a terminal tree grouped by directory and file.

## Install

Use Python 3.12 or later and uv. Run this command in the structdiff checkout to install the CLI.

```sh
uv tool install .
```

## Use

Run structdiff inside the Git repository you want to compare.

| Command | Comparison |
| --- | --- |
| `structdiff` | Tracked and staged changes against `HEAD` |
| `structdiff main..HEAD` | Two commits |
| `structdiff HEAD` | One commit against its first parent |
| `structdiff --hide-body-only` | Working tree changes with function and method body changes hidden |

Use `--format tree` or `-f tree` to select the default tree format.

```text
billing/ (2 files changed: +1 added, ~1 modified)
├── ~ service.py
│   └── ~ class BillingService
│       └── ~ def charge(amount: int) -> Receipt [SIGNATURE]
└── + webhooks.py [NEW MODULE]
    ├── imports: stripe
    └── + def handle_event(event: dict) -> None
```

## Scope

structdiff reads `.py` files. It reports top-level imports and definitions, class methods, and annotated class fields. It skips untracked files, unannotated assignments, and definitions inside functions or control flow blocks.

## Develop

Run the test suite from the checkout.

```sh
uv run pytest
```
