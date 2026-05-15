"""Mercury2 P0.1 — static-asset deploy contract test.

template.html references several JS files via `<script src="...">`. If any
of those files don't exist in `audit_dashboard/` AND aren't deployed by
`.github/workflows/audit-dashboard.yml`, the live /audit/ page 404s on
load and silently breaks operator filters (applyMoneyReady, hc_filter init).

This test asserts two things at CI time so the bug from 2026-05-14
(money_ready_filter.js + hc_filter.js exist locally but were never in the
FTP upload list) can't recur:

  1. Every `<script src="...">` reference in template.html points to a
     file that exists under audit_dashboard/.
  2. Every same-folder JS file referenced by template.html appears as an
     `ftp_upload(...)` line in audit-dashboard.yml site 1.

Pure-stdlib parsing — regex grep, not full HTML. Permissive: external
URLs (http/https///cdn) skipped.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = REPO_ROOT / "audit_dashboard" / "template.html"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "audit-dashboard.yml"
JS_DIR = REPO_ROOT / "audit_dashboard"

_SCRIPT_SRC = re.compile(r'<script[^>]*\bsrc=(["\'])([^"\']+)\1', re.IGNORECASE)


def _local_js_refs() -> set[str]:
    """Extract same-folder JS filenames referenced by template.html."""
    if not TEMPLATE.is_file():
        return set()
    html = TEMPLATE.read_text(encoding="utf-8", errors="replace")
    refs: set[str] = set()
    for _, src in _SCRIPT_SRC.findall(html):
        # Skip absolute/external/CDN paths
        if src.startswith(("http://", "https://", "//", "/")):
            continue
        # Same-folder JS only (no path traversal)
        if "/" in src or src.startswith(".."):
            continue
        if src.lower().endswith(".js"):
            refs.add(src)
    return refs


def test_template_js_refs_exist_locally() -> None:
    """Every same-folder JS in template.html must exist under audit_dashboard/."""
    refs = _local_js_refs()
    assert refs, "no local JS refs found in template.html — parse regression?"
    missing = sorted(r for r in refs if not (JS_DIR / r).is_file())
    assert not missing, (
        f"template.html references JS files that don't exist locally: {missing}. "
        f"Fix: either remove the <script src=> tag, or add the file to audit_dashboard/."
    )


def test_template_js_refs_are_deployed() -> None:
    """Every same-folder JS in template.html must appear in the site1 FTP
    upload list in audit-dashboard.yml. Mercury2 P0.1 protects against the
    2026-05-14 bug where money_ready_filter.js / hc_filter.js existed
    locally but were never in the upload list, so /audit/ 404'd."""
    refs = _local_js_refs()
    assert refs, "no local JS refs found — parse regression"
    workflow_text = WORKFLOW.read_text(encoding="utf-8", errors="replace")
    not_uploaded = sorted(r for r in refs if f'"{r}"' not in workflow_text)
    assert not not_uploaded, (
        f"template.html references JS not deployed in audit-dashboard.yml: {not_uploaded}. "
        f'Fix: add ftp_upload(ftp, "audit_dashboard/<file>", "...", "<file>", label) '
        f"for each site (findtorontoevents.ca, torontoevent.net, tdotevent.ca)."
    )
