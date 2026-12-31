"""Read changed files from Git without changing the working tree."""

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


class GitError(Exception):
    """An error that can be presented directly to a CLI user."""


class GitUnavailable(GitError):
    """Git is not installed or is not on PATH."""


@dataclass(frozen=True)
class ChangedFile:
    old_path: str | None
    path: str | None
    before: bytes | None
    after: bytes | None


def _run(root: Path, *args: str, input: bytes | None = None) -> bytes:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            input=input,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise GitUnavailable("Git executable not found.") from exc
    if result.returncode:
        message = result.stderr.decode(errors="replace").strip()
        raise GitError(message or "Git command failed.")
    return result.stdout


def _commit(root: Path, ref: str) -> str:
    if not ref or ref.startswith("-"):
        raise GitError(f"Invalid Git ref: {ref!r}")
    try:
        return _run(root, "rev-parse", "--verify", f"{ref}^{{commit}}").decode().strip()
    except GitUnavailable:
        raise
    except GitError as exc:
        raise GitError(f"Invalid Git ref: {ref}") from exc


def changed_files(
    ref: str | None = None,
    *,
    cwd: Path | None = None,
    supports_path: Callable[[str], bool] | None = None,
) -> list[ChangedFile]:
    """Get tracked changes for a range, a commit, or the working tree."""
    cwd = Path.cwd() if cwd is None else Path(cwd)
    try:
        root = Path(_run(cwd, "rev-parse", "--show-toplevel").decode().strip())
    except GitUnavailable:
        raise
    except GitError as exc:
        raise GitError("Not inside a Git repository.") from exc

    working_tree = ref is None
    if working_tree:
        try:
            base = _commit(root, "HEAD")
        except GitUnavailable:
            raise
        except GitError:
            base = (
                _run(root, "hash-object", "-t", "tree", "--stdin", input=b"")
                .decode()
                .strip()
            )
        head = None
    elif ".." in ref:
        if ref.count("..") != 1 or "..." in ref:
            raise GitError(f"Invalid Git range: {ref}")
        before_ref, after_ref = ref.split("..")
        base, head = (
            _commit(root, before_ref or "HEAD"),
            _commit(root, after_ref or "HEAD"),
        )
    else:
        head = _commit(root, ref)
        parents = _run(root, "rev-list", "--parents", "-n", "1", head).decode().split()
        base = (
            parents[1]
            if len(parents) > 1
            else _run(root, "hash-object", "-t", "tree", "--stdin", input=b"")
            .decode()
            .strip()
        )

    args = ["diff", "--name-status", "-z", "-M", base]
    if head is not None:
        args.append(head)
    args.append("--")
    entries = _run(root, *args).split(b"\0")
    changes = []
    i = 0
    while i < len(entries) and entries[i]:
        status = entries[i].decode("ascii")
        i += 1
        old_path = entries[i].decode("utf-8", errors="surrogateescape")
        i += 1
        path = old_path
        if status.startswith(("R", "C")):
            path = entries[i].decode("utf-8", errors="surrogateescape")
            i += 1
        if status.startswith("A"):
            old_path = None
        if status.startswith("D"):
            path = None
        if supports_path and not any(
            supports_path(p) for p in (old_path, path) if p is not None
        ):
            continue
        if working_tree and path is not None:
            target = root / path
            if any(
                part.is_symlink() for part in (target, *target.parents) if part != root
            ):
                continue
        before = (
            _run(root, "show", f"{base}:{old_path}") if old_path is not None else None
        )
        if path is None:
            after = None
        elif working_tree:
            try:
                after = (root / path).read_bytes()
            except OSError as exc:
                raise GitError(f"Cannot read {path}: {exc.strerror}") from exc
        else:
            after = _run(root, "show", f"{head}:{path}")
        changes.append(ChangedFile(old_path, path, before, after))
    return changes
