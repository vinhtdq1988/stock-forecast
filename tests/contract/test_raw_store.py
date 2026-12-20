"""Contract test cho port `RawStore`: file gốc bất biến, nhận diện theo nội dung."""

import hashlib
import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import RawFile
from tests.helpers.clock import VIETNAM

FETCHED = datetime(2024, 6, 28, 21, 45, tzinfo=VIETNAM)


@pytest.fixture
def store(tmp_path: Path) -> FileRawStore:
    return FileRawStore(tmp_path / "raw")


def add(store: FileRawStore, content: bytes = b"abc", **changes: Any) -> RawFile:
    values: dict[str, Any] = {
        "source": "csv_cafef",
        "dataset": "raw",
        "file_date": date(2024, 6, 28),
        "file_name": "CafeF.SolieuGD.Raw.Upto28062024.zip",
        "fetched_at": FETCHED,
        "origin": "download",
    }
    return store.add(content=content, **{**values, **changes})


def stored_files(store: FileRawStore) -> list[Path]:
    return sorted(p for p in store.root.rglob("*") if p.is_file() and p.suffix == ".zip")


def test_file_is_kept_byte_for_byte_in_the_documented_layout(store: FileRawStore) -> None:
    saved = add(store)
    digest = hashlib.sha256(b"abc").hexdigest()

    path = Path(saved.path)
    assert path == store.root / "csv_cafef" / "20240628" / (
        f"{digest[:16]}_CafeF.SolieuGD.Raw.Upto28062024.zip"
    )
    assert path.read_bytes() == store.read(saved) == b"abc"
    assert saved.file_id == f"csv_cafef:raw:{digest[:16]}"
    assert (saved.sha256, saved.size_bytes, saved.fetched_at) == (digest, 3, FETCHED)
    meta = json.loads(path.with_name(f"{path.name}.meta.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == digest


def test_two_contents_with_the_same_name_give_two_files(store: FileRawStore) -> None:
    add(store, b"first")
    add(store, b"second")

    assert [p.read_bytes() for p in stored_files(store)] != []
    assert len(stored_files(store)) == 2


def test_same_content_is_not_stored_again(store: FileRawStore) -> None:
    first = add(store)
    again = add(
        store,
        fetched_at=FETCHED + timedelta(days=3),
        file_date=date(2024, 7, 1),
        file_name="CafeF.SolieuGD.Raw.Upto01072024.zip",
    )

    assert again == first
    assert len(stored_files(store)) == 1


def test_same_content_in_another_dataset_is_a_separate_file(store: FileRawStore) -> None:
    add(store)
    add(store, dataset="adjusted", file_name="CafeF.SolieuGD.Upto28062024.zip")

    assert len(store.list()) == 2


def test_a_stored_file_is_never_overwritten(store: FileRawStore) -> None:
    saved = add(store)

    with pytest.raises(SourceDataError, match="ghi đè"):
        add(store, dataset="adjusted")

    assert store.list() == [saved]


def test_corrupted_file_is_detected_when_read(store: FileRawStore) -> None:
    saved = add(store)
    Path(saved.path).write_bytes(b"abd")

    with pytest.raises(SourceDataError, match="mã băm"):
        store.read(saved)


def test_an_interrupted_write_leaves_nothing_behind(
    store: FileRawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(*args: object) -> None:
        raise OSError("mất điện")

    monkeypatch.setattr(os, "replace", interrupted)

    with pytest.raises(OSError, match="mất điện"):
        add(store)

    assert [p for p in store.root.rglob("*") if p.is_file()] == []
    assert store.list() == []


def test_catalogue_is_rebuilt_from_meta_files(store: FileRawStore) -> None:
    saved = add(store, last_modified="Fri, 28 Jun 2024 14:40:00 GMT")
    other = add(
        store, b"xyz", dataset="index", fetched_at=FETCHED - timedelta(hours=1), origin="manual"
    )

    rebuilt = FileRawStore(store.root)

    assert rebuilt.list() == [other, saved]  # theo thời điểm tải
    assert rebuilt.list(dataset="raw") == [saved]
    assert rebuilt.list(source="khác") == []


def test_earliest_and_latest_file_covering_a_session(store: FileRawStore) -> None:
    files = [
        add(store, f"{day}".encode(), file_date=date(2024, 6, day), fetched_at=FETCHED + delta)
        for day, delta in ((28, timedelta(0)), (24, timedelta(days=1)), (26, timedelta(days=2)))
    ]
    latest_date, earliest_date, middle = files

    assert store.earliest_covering("csv_cafef", "raw", date(2024, 6, 25)) == middle
    assert store.earliest_covering("csv_cafef", "raw", date(2024, 6, 20)) == earliest_date
    assert store.latest_covering("csv_cafef", "raw", date(2024, 6, 20)) == latest_date
    assert store.earliest_covering("csv_cafef", "raw", date(2024, 7, 1)) is None
    assert store.latest_covering("csv_cafef", "index", date(2024, 6, 20)) is None


def test_describe_gives_the_same_identity_without_storing(
    store: FileRawStore, tmp_path: Path
) -> None:
    source_file = tmp_path / "CafeF.SolieuGD.Raw.Upto28062024.zip"
    source_file.write_bytes(b"abc")

    described = store.describe(
        source_file,
        source="csv_cafef",
        dataset="raw",
        file_date=date(2024, 6, 28),
        fetched_at=FETCHED,
    )

    assert not store.root.exists()
    assert store.read(described) == b"abc"
    assert described.file_id == add(store).file_id
