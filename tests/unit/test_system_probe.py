"""Đo đĩa: tỉ lệ đã dùng của ổ chứa thư mục dữ liệu; hàm đo được tiêm vào nên không đo đĩa thật."""

from pathlib import Path

import pytest

from stock_analysis.adapters.system_probe import SystemDiskProbe


class FakeUsage:
    """Thay `shutil.disk_usage`: ghi lại đường dẫn được hỏi."""

    def __init__(self, total: int, free: int) -> None:
        self.total, self.free = total, free
        self.asked: list[Path] = []

    def __call__(self, path: Path) -> tuple[int, int, int]:
        self.asked.append(path)
        return self.total, self.total - self.free, self.free


def test_the_percentage_is_used_over_total(tmp_path: Path) -> None:
    probe = SystemDiskProbe(tmp_path, usage=FakeUsage(total=1000, free=250))

    assert probe.used_percent() == pytest.approx(75.0)


def test_an_empty_and_a_full_disk(tmp_path: Path) -> None:
    assert SystemDiskProbe(tmp_path, usage=FakeUsage(1000, 1000)).used_percent() == 0
    assert SystemDiskProbe(tmp_path, usage=FakeUsage(1000, 0)).used_percent() == 100


def test_it_measures_the_disk_that_holds_the_data_directory(tmp_path: Path) -> None:
    usage = FakeUsage(1000, 500)

    SystemDiskProbe(tmp_path, usage=usage).used_percent()

    assert usage.asked == [tmp_path]


def test_a_data_directory_not_created_yet_is_measured_through_its_nearest_parent(
    tmp_path: Path,
) -> None:
    usage = FakeUsage(1000, 500)

    SystemDiskProbe(tmp_path / "data" / "artifacts", usage=usage).used_percent()

    assert usage.asked == [tmp_path]


def test_a_disk_with_no_capacity_is_an_error(tmp_path: Path) -> None:
    probe = SystemDiskProbe(tmp_path, usage=FakeUsage(0, 0))

    with pytest.raises(OSError, match="dung lượng"):
        probe.used_percent()


def test_the_default_measure_works_on_a_real_directory(tmp_path: Path) -> None:
    assert 0 <= SystemDiskProbe(tmp_path).used_percent() <= 100
