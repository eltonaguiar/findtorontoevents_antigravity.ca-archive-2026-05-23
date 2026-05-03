#!/usr/bin/env python3
"""Validate worker JSON output against tools/swarm/schema_review.json.

Exit 0 = valid. Exit non-zero = invalid (errors printed to stderr).

Usage:
    python tools/swarm/schema_validate.py path/to/output.json
    python tools/swarm/schema_validate.py -                    # stdin

Falls back to a hand-rolled validator when `jsonschema` is unavailable.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO / "tools" / "swarm" / "schema_review.json"


def _load(path: str) -> dict:
    if path == "-":
        return json.loads(sys.stdin.read())
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _validate_with_jsonschema(data: dict, schema: dict) -> list[str]:
    try:
        import jsonschema  # type: ignore
    except ImportError:
        return _validate_handrolled(data, schema)
    errors: list[str] = []
    try:
        jsonschema.validate(data, schema)
    except jsonschema.ValidationError as e:
        errors.append(f"{list(e.absolute_path)}: {e.message}")
    return errors


def _validate_handrolled(data: dict, schema: dict) -> list[str]:
    errors: list[str] = []
    for k in schema.get("required", []):
        if k not in data:
            errors.append(f"missing required key: {k}")
    props = schema.get("properties", {})
    if "verdict" in data and "verdict" in props:
        if data["verdict"] not in props["verdict"]["enum"]:
            errors.append(f"verdict: '{data['verdict']}' not in {props['verdict']['enum']}")
    if "confidence" in data and "confidence" in props:
        if data["confidence"] not in props["confidence"]["enum"]:
            errors.append(f"confidence: '{data['confidence']}' not in {props['confidence']['enum']}")
    if "fabrication_risk" in data:
        fr = data["fabrication_risk"]
        if not isinstance(fr, dict):
            errors.append("fabrication_risk must be object")
        else:
            for rk in ("level", "notes"):
                if rk not in fr:
                    errors.append(f"fabrication_risk.{rk} missing")
            if fr.get("level") not in (None, "LOW", "MEDIUM", "HIGH"):
                errors.append(f"fabrication_risk.level: '{fr['level']}' invalid")
    for i, c in enumerate(data.get("concerns", [])):
        for rk in ("severity", "claim", "evidence", "requested_fix"):
            if rk not in c:
                errors.append(f"concerns[{i}].{rk} missing")
        if c.get("severity") in ("blocking", "major") and not (c.get("evidence") or "").strip():
            errors.append(f"concerns[{i}]: severity='{c['severity']}' requires non-empty evidence")
        if c.get("severity") not in ("blocking", "major", "minor", "question"):
            errors.append(f"concerns[{i}].severity: '{c.get('severity')}' invalid")
    for i, s in enumerate(data.get("strengths", [])):
        if not (s.get("evidence") or "").strip():
            errors.append(f"strengths[{i}]: missing evidence")
    return errors


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: schema_validate.py <path|->", file=sys.stderr)
        return 2
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        data = _load(sys.argv[1])
    except json.JSONDecodeError as e:
        print(f"invalid json: {e}", file=sys.stderr)
        return 3
    errs = _validate_with_jsonschema(data, schema)
    if errs:
        for e in errs:
            print(f"FAIL {e}", file=sys.stderr)
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
