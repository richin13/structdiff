import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from structdiff import git
from structdiff.cli import app


def run(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    run(tmp_path, "init", "-q")
    run(tmp_path, "config", "commit.gpgsign", "false")
    run(tmp_path, "config", "user.name", "Test")
    run(tmp_path, "config", "user.email", "test@example.com")
    (tmp_path / "example.py").write_text("def greet():\n    return 1\n")
    run(tmp_path, "add", ".")
    run(tmp_path, "commit", "-qm", "initial")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_root_commit_and_commit_range(repo):
    initial = run(repo, "rev-parse", "HEAD")
    initial_changes = git.changed_files(initial)
    assert [(f.old_path, f.path, f.before) for f in initial_changes] == [
        (None, "example.py", None)
    ]
    assert b"return 1" in initial_changes[0].after

    (repo / "example.py").write_text("def greet(name):\n    return name\n")
    run(repo, "add", ".")
    run(repo, "commit", "-qm", "change")
    for ref in ("HEAD", f"{initial}..HEAD"):
        files = git.changed_files(ref)
        assert len(files) == 1
        assert b"def greet():" in files[0].before
        assert b"def greet(name):" in files[0].after
        result = CliRunner().invoke(app, [ref])
        assert result.exit_code == 0, result.output
        assert "greet" in result.output
        assert "SIGNATURE" in result.output


def test_working_tree_includes_staged_and_unstaged(repo):
    (repo / "example.py").write_text("def greet(name):\n    return name\n")
    run(repo, "add", "example.py")
    (repo / "example.py").write_text("def greet(name, age):\n    return age\n")
    changes = git.changed_files()
    assert b"def greet():" in changes[0].before
    assert b"def greet(name, age):" in changes[0].after
    result = CliRunner().invoke(app, [])
    assert result.exit_code == 0, result.output
    assert "greet" in result.output


def test_rename_and_unusual_path(repo):
    run(repo, "mv", "example.py", "new\tname.py")
    change = git.changed_files()[0]
    assert change.old_path == "example.py"
    assert change.path == "new\tname.py"
    assert change.before == change.after


def test_clean_errors(repo, tmp_path, monkeypatch):
    result = CliRunner().invoke(app, ["missing-ref"])
    assert result.exit_code == 1
    assert "Invalid Git ref" in result.output
    result = CliRunner().invoke(app, ["--format", "json"])
    assert result.exit_code == 2
    assert "Unknown format" in result.output
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    monkeypatch.chdir(outside)
    result = CliRunner().invoke(app, [])
    assert result.exit_code == 1
    assert "Not inside a Git repository" in result.output


def test_hide_body_only_and_deleted_file(repo):
    (repo / "example.py").write_text("def greet():\n    return 2\n")
    result = CliRunner().invoke(app, ["--hide-body-only"])
    assert result.exit_code == 0, result.output
    assert "No structural changes" in result.output
    (repo / "example.py").unlink()
    result = CliRunner().invoke(app, [])
    assert result.exit_code == 0, result.output
    assert "greet" in result.output
    assert "DELETED" in result.output


def test_skip_unsupported_files_and_symlinks(repo):
    (repo / "example.py").unlink()
    (repo / "example.py").symlink_to("missing-target")
    (repo / "unsupported.txt").write_text("ignored")
    run(repo, "add", "unsupported.txt")
    assert git.changed_files(supports_path=lambda path: path.endswith(".py")) == []


def test_unborn_repository(tmp_path, monkeypatch):
    run(tmp_path, "init", "-q")
    (tmp_path / "new.py").write_text("def new():\n    pass\n")
    run(tmp_path, "add", "new.py")
    monkeypatch.chdir(tmp_path)
    changes = git.changed_files()
    assert len(changes) == 1
    assert changes[0].before is None
    assert changes[0].after == b"def new():\n    pass\n"
    result = CliRunner().invoke(app, [])
    assert result.exit_code == 0, result.output
    assert "new" in result.output
