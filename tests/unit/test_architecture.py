"""Lõi không được dùng adapter, `cli`, `sqlite3` hay `httpx` (constitution, nguyên tắc VI)."""

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "stock_analysis"
CORE_PACKAGES = ("core", "indicators", "analyzers", "aggregators", "backtest")
FORBIDDEN = (
    "stock_analysis.adapters",
    "stock_analysis.cli",
    "stock_analysis.ops",
    "stock_analysis.web",
    "stock_analysis.reporting",
    "sqlite3",
    "httpx",
)
# Chỉ hai file này được biết FastAPI; phần còn lại của `web/` là hàm thuần, test không cần nó.
FASTAPI_USERS = ("stock_analysis.web.app", "stock_analysis.web.api")
# Chỉ `web/auth.py` biết cách băm mật khẩu và ký phiên.
HASHING_MODULES = ("hmac", "hashlib.scrypt", "hashlib.pbkdf2_hmac")
HASHING_USER = "stock_analysis.web.auth"
# `ops/` là công cụ của người vận hành: chỉ được dựa vào lỗi chung và bộ che bí mật.
OPS_MAY_IMPORT = ("stock_analysis.core", "stock_analysis.logging_setup", "stock_analysis.ops")
OPS_SSH_ADAPTER = "stock_analysis.ops.deploy.paramiko_remote"
OPS_COMPOSITION_ROOT = "cli.py"


def imported_modules(source: str, package: str) -> set[str]:
    """Tên đầy đủ của mọi thứ được import trong `source`, thuộc gói `package`."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            parents = package.split(".")[: len(package.split(".")) - node.level + 1]
            base = ".".join([*(parents if node.level else []), node.module or ""]).strip(".")
            found.update(f"{base}.{alias.name}" for alias in node.names)
    return found


def violations(source: str, package: str) -> list[str]:
    return sorted(
        module
        for module in imported_modules(source, package)
        if any(module == name or module.startswith(f"{name}.") for name in FORBIDDEN)
    )


def test_core_packages_do_not_import_forbidden_modules() -> None:
    files = [path for name in CORE_PACKAGES for path in (PACKAGE / name).rglob("*.py")]
    found = {}
    for path in files:
        parts = path.relative_to(PACKAGE.parent).parent.parts
        if bad := violations(path.read_text(encoding="utf-8"), ".".join(parts)):
            found[path.relative_to(PACKAGE).as_posix()] = bad

    assert files, "không tìm thấy mã nguồn của lõi"
    assert found == {}


def module_of(path: Path) -> str:
    return ".".join(path.relative_to(PACKAGE.parent).with_suffix("").parts)


def imports_of(path: Path) -> set[str]:
    package = module_of(path) if path.name == "__init__.py" else module_of(path).rpartition(".")[0]
    return imported_modules(path.read_text(encoding="utf-8"), package)


def is_inside(module: str, name: str) -> bool:
    return module == name or module.startswith(f"{name}.")


def test_nothing_outside_ops_imports_ops() -> None:
    found = {
        module_of(path): sorted(m for m in imports_of(path) if is_inside(m, "stock_analysis.ops"))
        for path in PACKAGE.rglob("*.py")
        if not is_inside(module_of(path), "stock_analysis.ops")
    }

    assert {name: modules for name, modules in found.items() if modules} == {}


def test_ops_depends_only_on_core_errors_and_the_secret_mask() -> None:
    files = list((PACKAGE / "ops").rglob("*.py"))
    found = {}
    for path in files:
        bad = sorted(
            module
            for module in imports_of(path)
            if is_inside(module, "stock_analysis")
            and not any(is_inside(module, allowed) for allowed in OPS_MAY_IMPORT)
        )
        if bad:
            found[module_of(path)] = bad

    assert files, "không tìm thấy mã nguồn của ops"
    assert found == {}


def test_only_the_ssh_adapter_imports_paramiko() -> None:
    scripts = PACKAGE.parents[1] / "scripts"
    importers = sorted(
        [module_of(path) for path in PACKAGE.rglob("*.py")]
        + [f"scripts.{path.stem}" for path in scripts.rglob("*.py")]
    )
    uses = {module_of(path): imports_of(path) for path in PACKAGE.rglob("*.py")} | {
        f"scripts.{path.stem}": imported_modules(path.read_text(encoding="utf-8"), "scripts")
        for path in scripts.rglob("*.py")
    }

    found = [name for name in importers if any(is_inside(m, "paramiko") for m in uses[name])]

    assert found == [OPS_SSH_ADAPTER]


def test_paramiko_is_imported_lazily_so_tests_need_no_ssh_library() -> None:
    tree = ast.parse(
        (PACKAGE / "ops" / "deploy" / "paramiko_remote.py").read_text(encoding="utf-8")
    )

    top_level: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            top_level += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_level.append(node.module)

    assert [name for name in top_level if is_inside(name, "paramiko")] == []


def test_only_the_composition_root_of_deploy_knows_the_ssh_adapter() -> None:
    users = sorted(
        path.name
        for path in (PACKAGE / "ops").rglob("*.py")
        if any(is_inside(module, OPS_SSH_ADAPTER) for module in imports_of(path))
    )

    assert users == [OPS_COMPOSITION_ROOT]


def test_only_the_web_app_and_api_import_fastapi() -> None:
    found = sorted(
        module_of(path)
        for path in PACKAGE.rglob("*.py")
        if any(is_inside(m, "fastapi") or is_inside(m, "starlette") for m in imports_of(path))
    )

    assert set(found) <= set(FASTAPI_USERS)


def test_only_the_auth_module_knows_how_to_hash_and_sign() -> None:
    found = sorted(
        module_of(path)
        for path in PACKAGE.rglob("*.py")
        if any(is_inside(m, name) for m in imports_of(path) for name in HASHING_MODULES)
        or "scrypt" in path.read_text(encoding="utf-8")
    )

    assert found == [HASHING_USER]


def test_the_web_package_never_reaches_into_adapters_or_the_cli() -> None:
    """`web/` đọc qua port; việc nối với SQLite là của `cli/composition.py`."""
    found = {
        module_of(path): sorted(
            m
            for m in imports_of(path)
            if is_inside(m, "stock_analysis.adapters") or is_inside(m, "stock_analysis.cli")
        )
        for path in (PACKAGE / "web").rglob("*.py")
    }

    assert {name: modules for name, modules in found.items() if modules} == {}


US4_PURE_FILES = ("core/reconcile.py", "core/quality/gate.py", "core/extra_data.py")
SOURCE_LIBRARY = "httpx"
SOURCE_LIBRARY_HOME = "stock_analysis.adapters.datasource"
TELEGRAM_CHANNEL = "stock_analysis.adapters.notifier.telegram"


def test_the_reconcile_and_gate_rules_are_pure_functions_of_the_core() -> None:
    """Hàm đối chiếu và cổng chất lượng không biết báo cáo, adapter hay thư viện HTTP."""
    found = {}
    for name in US4_PURE_FILES:
        path = PACKAGE / name
        assert path.exists(), f"thiếu {name}"
        found[name] = violations(path.read_text(encoding="utf-8"), module_of(path))

    assert found == {name: [] for name in US4_PURE_FILES}


def test_only_datasource_adapters_and_the_telegram_channel_import_the_http_library() -> None:
    """Thư viện gọi mạng chỉ nằm trong `adapters/datasource/` và đúng một kênh gửi."""
    users = sorted(
        module_of(path)
        for path in PACKAGE.rglob("*.py")
        if any(is_inside(m, SOURCE_LIBRARY) for m in imports_of(path))
    )

    assert users
    assert [name for name in users if not is_inside(name, SOURCE_LIBRARY_HOME)] == [
        TELEGRAM_CHANNEL
    ]


US5_PURE_BACKTEST = ("significance", "ablation", "sensitivity", "pattern_stats")
US5_FORBIDDEN = (*FORBIDDEN, "stock_analysis.pipeline")
# Mỗi phương pháp là một plugin: không import phương pháp khác (chỉ module trợ giúp).
ANALYZER_METHODS = (
    "trend",
    "momentum",
    "volatility_breakout",
    "volume_wyckoff",
    "quant",
    "patterns",
    "ml_trend",
    "market_context",
    "fundamental",
)


def test_significance_is_pure_and_the_other_validation_modules_stay_clear_of_the_outer_layers() -> (
    None
):
    """`significance.py` bắt buộc có; ablation, độ nhạy, thống kê mô hình kiểm khi đã được thêm."""
    assert (PACKAGE / "backtest" / "significance.py").exists()
    found = {}
    for name in US5_PURE_BACKTEST:
        path = PACKAGE / "backtest" / f"{name}.py"
        if not path.exists():
            continue
        found[name] = sorted(
            module
            for module in imports_of(path)
            if any(is_inside(module, bad) for bad in US5_FORBIDDEN)
        )

    assert found["significance"] == []
    assert {name: bad for name, bad in found.items() if bad} == {}


US6_PURE_FILES = (
    "core/learned.py",
    "core/ml_features.py",
    "core/linear_model.py",
    "core/regime.py",
    "backtest/softmax_fit.py",
    "backtest/ml_training.py",
    "backtest/meta_learning.py",
    "backtest/regime_learning.py",
    "backtest/learning.py",
    "backtest/calibration.py",
    "backtest/refit.py",
    "backtest/drift.py",
    "backtest/walk_forward_learning.py",
)


def test_learning_and_drift_are_pure_functions() -> None:
    """Hàm học và hàm đo drift không biết kho, báo cáo hay pipeline (file chưa có thì bỏ qua)."""
    paths = [PACKAGE / name for name in US6_PURE_FILES if (PACKAGE / name).exists()]
    found = {
        module_of(path): sorted(
            module
            for module in imports_of(path)
            if any(is_inside(module, bad) for bad in US5_FORBIDDEN)
        )
        for path in paths
    }

    assert {name: bad for name, bad in found.items() if bad} == {}


PROMOTION_PURE_FILES = (
    "core/challenger.py",
    "core/severity.py",
    "core/notification.py",
    "backtest/comparison.py",
    "backtest/sequential.py",
)


SIMULATION_PURE_FILES = (
    "core/trading_rules.py",
    "backtest/simulation.py",
    "backtest/simulation_risk.py",
    "backtest/simulation_metrics.py",
    "backtest/simulation_benchmarks.py",
    "backtest/simulation_decision.py",
)


def test_the_simulation_rules_are_pure_functions() -> None:
    found = {
        name: sorted(
            module
            for module in imports_of(PACKAGE / name)
            if any(is_inside(module, bad) for bad in US5_FORBIDDEN)
        )
        for name in SIMULATION_PURE_FILES
    }

    assert found == {name: [] for name in SIMULATION_PURE_FILES}


def test_the_promotion_and_monitoring_rules_are_pure_functions() -> None:
    found = {
        name: sorted(
            module
            for module in imports_of(PACKAGE / name)
            if any(is_inside(module, bad) for bad in US5_FORBIDDEN)
        )
        for name in PROMOTION_PURE_FILES
    }

    assert found == {name: [] for name in PROMOTION_PURE_FILES}


def test_analyzer_methods_do_not_import_each_other() -> None:
    found = {}
    for name in ANALYZER_METHODS:
        path = PACKAGE / "analyzers" / f"{name}.py"
        if not path.exists():
            continue
        others = [
            f"stock_analysis.analyzers.{other}" for other in ANALYZER_METHODS if other != name
        ]
        found[name] = sorted(
            module
            for module in imports_of(path)
            if any(is_inside(module, other) for other in others)
        )

    assert found
    assert {name: bad for name, bad in found.items() if bad} == {}


def test_the_check_catches_every_form_of_forbidden_import() -> None:
    sample = """
import sqlite3
import httpx._client
from stock_analysis import adapters, config
from stock_analysis.cli.app import app
from ..adapters.storage import raw_store
from .errors import ConfigError
"""

    assert violations(sample, "stock_analysis.core") == [
        "httpx._client",
        "sqlite3",
        "stock_analysis.adapters",
        "stock_analysis.adapters.storage.raw_store",
        "stock_analysis.cli.app.app",
    ]
