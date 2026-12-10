"""Validate requests against the shared OpenAPI contract."""
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
SPEC = json.loads((ROOT / "docs" / "openapi.json").read_text(encoding="utf-8"))
SCHEMAS = SPEC["components"]["schemas"]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def uid(prefix):
    return f"{prefix}-{uuid4().hex}"


class APIError(Exception):
    def __init__(self, status, code, message, fields=()):
        self.status = status
        self.detail = dict(code=code, message=message, fields=list(fields), retryable=status == 503)


def invalid(field, message):
    return APIError(422, "VALIDATION_ERROR", "Check the highlighted inputs.", [
        {"field": field, "message": message},
    ])


def clean(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    return value


def validate(schema, value, field="body"):
    validator = Draft202012Validator(
        {**schema, "components": SPEC["components"]}, format_checker=FormatChecker(),
    )
    issues = []
    for error in validator.iter_errors(value):
        path = ".".join(map(str, error.absolute_path)) or field
        if error.validator == "required":
            issues.extend({"field": key, "message": "This field is required."}
                          for key in error.validator_value if key not in error.instance)
        elif error.validator == "additionalProperties":
            issues.extend({"field": key, "message": "Unknown field."}
                          for key in error.instance if key not in error.schema.get("properties", {}))
        else:
            issues.append({"field": path, "message": "Value has an invalid type, format, or length."})
    if issues:
        raise APIError(422, "VALIDATION_ERROR", "Check the highlighted inputs.", issues)


def check_range(params):
    start, end = (params.get(name) for name in ("created_from", "created_to"))
    if start and end and timestamp(start) >= timestamp(end):
        raise invalid("created_to", "The end must be later than the start.")


def in_range(value, params):
    if not value:
        return not (params.get("created_from") or params.get("created_to"))
    date = timestamp(value)
    start, end = (params.get(name) for name in ("created_from", "created_to"))
    return (not start or date >= timestamp(start)) and (not end or date < timestamp(end))
