import re
from pathlib import Path

import yaml


def _deploy_inline_python() -> str:
    workflow = yaml.safe_load(
        Path(".github/workflows/audit-dashboard.yml").read_text(encoding="utf-8")
    )
    job = workflow["jobs"]["generate-and-deploy"]
    for step in job.get("steps", []):
        run = step.get("run", "")
        if "def deploy_findtorontoevents" not in run:
            continue
        match = re.search(r"python3 - <<'PYEOF'\n(.*)\nPYEOF", run, re.S)
        assert match, "deploy heredoc not found in audit-dashboard workflow"
        return match.group(1) + "\n"
    raise AssertionError("deploy step with inline Python not found")


def test_audit_dashboard_deploy_inline_python_compiles() -> None:
    compile(_deploy_inline_python(), "audit-dashboard-inline.py", "exec")


def test_audit_dashboard_remote_paths_stay_under_audit() -> None:
    code = _deploy_inline_python()
    assert '"/audit/data"' in code
    assert '"/audit_dashboard/data"' not in code
    assert 'f"/{SITE_ROOT}/audit/data"' in code
    assert 'f"/{SITE_ROOT}/audit_dashboard/data"' not in code
