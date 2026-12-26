"""API chỉ đọc dưới `/api`: khóa, khung phản hồi, ngôn ngữ, phân trang."""

from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.clock import VIETNAM
from tests.helpers.report_world import SESSION, SPEC, config, symbols
from tests.helpers.web_world import API_KEY, CANDIDATE, WebWorld

pytestmark = pytest.mark.enable_socket

KEY = {"X-API-Key": API_KEY}
FORECAST_ID = f"{SPEC}-MBB-{SESSION}-h5"
ENDPOINTS = (
    "/api/health",
    "/api/symbols",
    "/api/forecasts",
    "/api/forecasts/latest",
    f"/api/forecasts/{FORECAST_ID}",
    "/api/scorecard",
    "/api/monitor",
    "/api/approvals",
    "/api/experiments",
    "/api/backtests",
    "/api/data-status",
    "/api/history",
    "/api/comparison",
)


@pytest.fixture
def world(tmp_path: Path) -> WebWorld:
    found = WebWorld(tmp_path)
    found.seed()
    return found


@pytest.mark.parametrize("path", ENDPOINTS)
def test_an_endpoint_needs_a_key_or_a_session(world: WebWorld, path: str) -> None:
    app = world.app()
    client = world.client(app)

    assert client.get(path).status_code == 401
    assert client.get(path, headers={"X-API-Key": "sai"}).status_code == 401
    assert client.get(path, headers=KEY).status_code == 200
    assert world.signed_in(app).get(path).status_code == 200


def test_too_many_wrong_keys_are_blocked(world: WebWorld) -> None:
    client = world.client()
    for _ in range(world.config.delivery.dashboard.login_max_attempts):
        client.get("/api/health", headers={"X-API-Key": "sai"})

    assert client.get("/api/health", headers=KEY).status_code == 429


@pytest.mark.parametrize("path", ENDPOINTS)
def test_every_answer_names_its_language_and_carries_the_disclaimer(
    world: WebWorld, path: str
) -> None:
    client = world.client()

    for lang in ("vi", "en"):
        body = client.get(path, params={"lang": lang}, headers=KEY).json()
        assert body["lang"] == lang
        assert body["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}


def test_the_schema_lists_exactly_the_endpoints_and_the_fields_match(world: WebWorld) -> None:
    app = world.app()
    schema = app.openapi()
    client = world.client(app)
    templates = {path for path in schema["paths"] if path.startswith("/api")}

    assert templates == {
        *(path for path in ENDPOINTS if FORECAST_ID not in path),
        "/api/forecasts/{forecast_id}",
        "/api/backtests/{run_id}",
    }
    for path in ENDPOINTS:
        template = path.replace(FORECAST_ID, "{forecast_id}")
        operation = schema["paths"][template]["get"]
        reference = operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
        fields = set(schema["components"]["schemas"][reference.rpartition("/")[2]]["properties"])
        assert set(client.get(path, headers=KEY).json()) == fields, path


def test_forecasts_are_paged(tmp_path: Path) -> None:
    base = config()
    dashboard = base.delivery.dashboard.model_copy(update={"page_size": 5})
    world = WebWorld(
        tmp_path,
        config=base.model_copy(
            update={"delivery": base.delivery.model_copy(update={"dashboard": dashboard})}
        ),
    )
    world.seed()
    client = world.client()

    pages = [
        client.get("/api/forecasts", params={"page": page}, headers=KEY).json()
        for page in (1, 2, 3, 4)
    ]

    assert [len(page["items"]) for page in pages] == [5, 5, 2, 0]
    assert {page["total"] for page in pages} == {12}
    assert {page["page_size"] for page in pages} == {5}
    seen = [item["forecast_id"] for page in pages for item in page["items"]]
    assert len(set(seen)) == 12


def test_the_history_is_paged_and_filtered(tmp_path: Path) -> None:
    world = WebWorld(tmp_path)
    world.seed_months()
    client = world.client()
    query = {"symbol": "MBB", "from": "2024-05-06", "to": "2024-06-28"}

    first = client.get("/api/history", params=query, headers=KEY).json()
    last = client.get("/api/history", params={**query, "page": 99}, headers=KEY).json()

    size = world.config.delivery.dashboard.page_size
    assert first["page_size"] == size
    assert len(first["items"]) == min(size, first["total"])
    assert last["items"] == []
    assert {item["symbol"] for item in first["items"]} == {"MBB"}
    assert all("2024-05-06" <= item["as_of_date"] <= "2024-06-28" for item in first["items"])


def test_the_comparison_is_paged_and_has_the_shadow_sessions(tmp_path: Path) -> None:
    world = WebWorld(tmp_path)
    world.seed_months()
    client = world.client()

    found = client.get("/api/comparison", headers=KEY).json()
    beyond = client.get("/api/comparison", params={"page": 2}, headers=KEY).json()

    [item] = found["items"]
    assert (found["total"], item["model_spec_version"]) == (1, CANDIDATE)
    assert all(row["sessions"] > 0 and len(row["ci"]) == 2 for row in item["horizons"])
    assert beyond["items"] == []


@pytest.mark.parametrize("path", ["/api/history", "/api/comparison"])
@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_the_new_endpoints_refuse_a_write(world: WebWorld, path: str, method: str) -> None:
    assert world.client().request(method, path, headers=KEY).status_code == 405


def test_forecasts_can_be_filtered(world: WebWorld) -> None:
    client = world.client()

    found = client.get(
        "/api/forecasts", params={"symbol": "MBB", "session": str(SESSION)}, headers=KEY
    ).json()

    assert {(item["symbol"], item["as_of_date"]) for item in found["items"]} == {
        ("MBB", SESSION.isoformat())
    }
    assert found["total"] == 2


def test_the_latest_forecasts_are_those_of_the_last_session(world: WebWorld) -> None:
    found = world.client().get("/api/forecasts/latest", headers=KEY).json()

    assert found["total"] == 2 * len(symbols())
    assert {date.fromisoformat(item["as_of_date"]) for item in found["items"]} == {SESSION}


def test_one_forecast_has_its_explanation_in_both_languages(world: WebWorld) -> None:
    found = world.client().get(f"/api/forecasts/{FORECAST_ID}", headers=KEY).json()

    assert found["explanation"] == {
        "vi": "Giải thích MBB h5 UP.",
        "en": "Explanation MBB h5 UP.",
    }


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("/api/forecasts/khong-co", 404),
        ("/api/backtests/khong-co", 404),
        ("/api/forecasts?symbol=XXX", 404),
        ("/api/forecasts?page=0", 422),
        ("/api/forecasts?page=abc", 422),
        ("/api/forecasts?session=hom-qua", 422),
        ("/api/khong-co", 404),
        ("/api/history?symbol=XXX", 404),
        ("/api/history?from=hom-qua", 422),
        ("/api/comparison?page=0", 422),
    ],
)
def test_a_bad_request_is_json_with_the_disclaimer(world: WebWorld, path: str, status: int) -> None:
    answer = world.client().get(path, headers=KEY)

    assert answer.status_code == status
    body: dict[str, Any] = answer.json()
    assert body["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}
    assert body["error"]


def test_health_reports_old_data_when_the_pipeline_is_dead(world: WebWorld) -> None:
    client = world.client()

    world.later(datetime(2024, 7, 10, 22, 0, tzinfo=VIETNAM))
    found = client.get("/api/health", headers=KEY).json()

    assert found["healthy"] is False
    assert found["stale"] is True
    assert found["expected_session"] == "2024-07-10"
