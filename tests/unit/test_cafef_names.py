"""Địa chỉ và tên file của CafeF (`contracts/cafef-files.md`)."""

from datetime import date

import pytest

from stock_analysis.adapters.datasource.cafef_names import (
    csv_name,
    download_url,
    parse_zip_name,
    zip_name,
)
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import Dataset

DAY = date(2026, 12, 8)
NAMES: dict[Dataset, tuple[str, str]] = {
    "raw": ("CafeF.SolieuGD.Raw.Upto08122026.zip", "CafeF.RAW_HSX.Upto08.12.2026.csv"),
    "adjusted": ("CafeF.SolieuGD.Upto08122026.zip", "CafeF.HSX.Upto08.12.2026.csv"),
    "index": ("CafeF.Index.Upto08122026.zip", "CafeF.INDEX.Upto08.12.2026.csv"),
}


@pytest.mark.parametrize("dataset", sorted(NAMES))
def test_names_for_a_day(dataset: Dataset) -> None:
    assert (zip_name(dataset, DAY), csv_name(dataset, DAY)) == NAMES[dataset]


def test_download_address() -> None:
    assert download_url("https://example.test/ami_data/", "raw", DAY) == (
        "https://example.test/ami_data/20261208/CafeF.SolieuGD.Raw.Upto08122026.zip"
    )


@pytest.mark.parametrize("dataset", sorted(NAMES))
def test_dataset_and_day_are_recognised_from_a_file_name(dataset: Dataset) -> None:
    assert parse_zip_name(NAMES[dataset][0]) == (dataset, DAY)


@pytest.mark.parametrize(
    "name",
    [
        "CafeF.CCNN.Upto18122026.zip",
        "CafeF.CCNN.Index.Upto18122026.zip",
        "CafeF.SolieuGD.18122026.zip",
        "CafeF.SolieuGD.Upto31022026.zip",
        "CafeF.SolieuGD.Upto18122026 (1).zip",
        "gia.zip",
    ],
)
def test_unknown_file_name_is_an_error(name: str) -> None:
    with pytest.raises(SourceDataError, match="tên file"):
        parse_zip_name(name)
