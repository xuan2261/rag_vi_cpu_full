import json
import re
from pathlib import Path


GOLDEN_DIR = Path(__file__).parent / "_golden" / "rag_accuracy"
SCHEMA_PATH = GOLDEN_DIR / "schema.json"
CATALOG_PATH = GOLDEN_DIR / "catalog.json"
ID_PATTERN = re.compile(r"^[a-z0-9]+(?:[_-][a-z0-9]+)*$")


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def validate_case(case: dict, schema: dict) -> list[str]:
    errors = []
    properties = schema["items"]["properties"]
    required = set(schema["items"]["required"])
    allowed = set(properties)

    missing = required - set(case)
    if missing:
        errors.append(f"missing required fields: {sorted(missing)}")

    unknown = set(case) - allowed
    if unknown:
        errors.append(f"unknown fields: {sorted(unknown)}")

    for field, value in case.items():
        expected_type = properties.get(field, {}).get("type")
        if expected_type == "string" and not isinstance(value, str):
            errors.append(f"{field} must be string")
        elif expected_type == "boolean" and not isinstance(value, bool):
            errors.append(f"{field} must be boolean")
        elif expected_type == "array" and not isinstance(value, list):
            errors.append(f"{field} must be array")

    return errors


def test_golden_schema_and_catalog_exist():
    assert SCHEMA_PATH.exists()
    assert CATALOG_PATH.exists()


def test_schema_rejects_unknown_fields_with_clear_message():
    schema = load_json(SCHEMA_PATH)
    invalid_case = {
        "id": "bad_case",
        "question": "Câu hỏi?",
        "kb": "daotao",
        "answerable": True,
        "tags": ["legal"],
        "unexpected": "not allowed",
    }

    errors = validate_case(invalid_case, schema)

    assert "unknown fields: ['unexpected']" in errors
    assert schema["items"]["additionalProperties"] is False


def test_catalog_cases_match_schema_and_quality_rules():
    schema = load_json(SCHEMA_PATH)
    catalog = load_json(CATALOG_PATH)

    assert isinstance(catalog, list)
    assert len(catalog) >= 20

    ids = [case["id"] for case in catalog]
    assert len(ids) == len(set(ids))

    for case in catalog:
        errors = validate_case(case, schema)
        assert errors == [], f"{case.get('id', '<missing-id>')}: {errors}"
        assert ID_PATTERN.match(case["id"])
        assert case["question"].strip()
        assert case["kb"].strip()
        assert case["tags"]
        assert all(isinstance(tag, str) and tag.strip() for tag in case["tags"])


def test_answerable_false_cases_do_not_require_expected_articles():
    catalog = load_json(CATALOG_PATH)
    negative_cases = [case for case in catalog if case["answerable"] is False]

    assert negative_cases
    for case in negative_cases:
        assert case.get("expected_articles", []) == []
