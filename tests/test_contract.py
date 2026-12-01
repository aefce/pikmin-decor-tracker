"""契約測試：實際回應必須符合 docs/03-openapi.yaml 定義的 Schema。"""
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from app.main import app
from app.recognition import MockScenario
from tests.conftest import by_order, screenshot_files

SPEC = yaml.safe_load((Path(__file__).parents[1] / "docs" / "03-openapi.yaml").read_text(encoding="utf-8"))
_REGISTRY = Registry().with_resource("urn:oas", Resource.from_contents(SPEC, default_specification=DRAFT202012))


def assert_matches(schema_name: str, instance) -> None:
    validator = Draft202012Validator(
        {"$ref": f"urn:oas#/components/schemas/{schema_name}"}, registry=_REGISTRY, format_checker=FormatChecker()
    )
    errors = [f"{list(e.path)}: {e.message}" for e in validator.iter_errors(instance)]
    assert not errors, errors


def test_implemented_routes_match_contract_paths():
    designed = {(path, method) for path, ops in SPEC["paths"].items() for method in ops if method != "parameters"}
    generated = app.openapi()["paths"]
    implemented = {(path, method) for path, ops in generated.items() for method in ops if path.startswith("/scans")}
    assert implemented == designed


def test_responses_match_schemas(client, create_scan, use_scenario):
    use_scenario(MockScenario.WITH_PENDING)
    created = client.post("/scans", files=screenshot_files(2))
    assert_matches("Scan", created.json())

    scan = create_scan(MockScenario.WITH_PENDING)
    assert_matches("ScanDetail", scan)

    url = f"/scans/{scan['scanId']}/detections/{by_order(scan, 7)['detectionId']}"
    reviewed = client.patch(url, json={"reviewStatus": "confirmed"})
    assert_matches("Detection", reviewed.json())

    advice = client.get(f"/scans/{scan['scanId']}/advice")
    assert_matches("Advice", advice.json())

    protected = create_scan(MockScenario.WITH_PROTECTED)
    protected_advice = client.get(f"/scans/{protected['scanId']}/advice").json()
    assert protected_advice["protectedItems"]
    assert_matches("Advice", protected_advice)


@pytest.mark.parametrize(
    "request_kwargs",
    [
        {"method": "post", "url": "/scans", "files": screenshot_files(21)},
        {"method": "get", "url": "/scans/not-a-uuid"},
    ],
)
def test_error_responses_match_error_schema(client, request_kwargs):
    res = client.request(**request_kwargs)
    assert res.status_code >= 400
    assert_matches("Error", res.json())


def test_review_and_advice_errors_match_error_schema(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    url = f"/scans/{scan['scanId']}/detections/{by_order(scan, 1)['detectionId']}"
    for res in (
        client.patch(url, json={"reviewStatus": "maybe"}),
        client.patch(url, json={"reviewStatus": "confirmed"}),
        client.get(f"/scans/{scan['scanId']}/advice"),
    ):
        assert_matches("Error", res.json())
