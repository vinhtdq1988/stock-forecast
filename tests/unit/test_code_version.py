"""Git commit và cờ “có thay đổi chưa commit” của mã đang chạy."""

import subprocess
from pathlib import Path

import pytest

from stock_analysis.adapters.code_version import read_code_version
from stock_analysis.core.errors import StockAnalysisError


def git(directory: Path, *args: str) -> str:
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid"]
    done = subprocess.run(
        ["git", *identity, *args], cwd=directory, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Không cho git tìm lên trên thư mục tạm.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    directory = tmp_path / "repo"
    directory.mkdir()
    git(directory, "init", "--quiet")
    (directory / "file.txt").write_text("một\n", encoding="utf-8")
    git(directory, "add", "file.txt")
    git(directory, "commit", "--quiet", "--no-gpg-sign", "-m", "đầu tiên")
    return directory


def test_a_clean_tree_gives_the_commit(repo: Path) -> None:
    version = read_code_version(repo)

    assert version.commit == git(repo, "rev-parse", "HEAD")
    assert not version.dirty


@pytest.mark.parametrize("name", ["file.txt", "new.txt"])
def test_uncommitted_changes_set_the_flag(repo: Path, name: str) -> None:
    (repo / name).write_text("hai\n", encoding="utf-8")

    assert read_code_version(repo).dirty


def test_a_directory_outside_git_is_an_error(repo: Path) -> None:
    outside = repo.parent / "outside"
    outside.mkdir()

    with pytest.raises(StockAnalysisError, match="git"):
        read_code_version(outside)


def test_a_missing_git_program_is_an_error(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "")

    with pytest.raises(StockAnalysisError, match="git"):
        read_code_version(repo)
