# FOLLOW-UP: Sports Picks Manual Grading Endpoint — Security Audit

**Priority:** CRITICAL
**SLA:** Triage within 24h
**Opened by:** 48h code review (`updates/2026-04-27-code-review-48h.md`)
**Related commits:** `76740e7136`, `4f76693ffe`

## Context

Two recent commits introduced a manual grading endpoint in `live-monitor/api/sports_picks.php` that allows an admin to override the auto-settled outcome of a sports pick. Manual-override endpoints on shared hosting are a classic foot-gun and must be confirmed secure before they can be treated as trusted.

## Audit Checklist

Please walk through each item and tick it off, or open a fix PR for any that are red.

### 1. Authentication
- [ ] The endpoint rejects requests without a valid admin credential (server-side).
- [ ] `.htaccess` is NOT the sole protection (direct `.php` hits bypass it on 50webs).
- [ ] Credential is a long random secret rotated at least quarterly, not a guessable password.
- [ ] Credential is compared with `hash_equals()` (PHP 5.6+) or equivalent constant-time compare — PHP 5.2 requires a manual constant-time string compare.

### 2. CSRF / replay protection
- [ ] POST body requires a per-session CSRF token that is verified server-side.
- [ ] Or the endpoint requires a nonce that cannot be replayed.

### 3. Transport
- [ ] Endpoint only accessible via HTTPS (redirect or 403 on HTTP).
- [ ] No credential ever appears in query string (`$_GET`).

### 4. Audit log
- [ ] Every successful override appends `{timestamp, pick_id, old_outcome, new_outcome, admin_id, source_ip, user_agent}` to an append-only log.
- [ ] Log file is **not** served by the web root.
- [ ] Failed auth attempts are also logged, ideally with a rate-limit alert after N failures.

### 5. Rate limiting
- [ ] Endpoint rejects more than N requests/min from the same IP or credential.
- [ ] Brute-force protection on the admin credential itself.

### 6. Input validation
- [ ] `pick_id` is validated as a known pick (no ID enumeration to write arbitrary rows).
- [ ] `new_outcome` is constrained to an enum (`WIN`, `LOSS`, `PUSH`, `VOID`).
- [ ] No SQL/injection vector into the DB or JSON backing store.

### 7. Blast radius
- [ ] An override is reversible — either via a second manual action or by re-running settlement.
- [ ] Overrides can't retroactively change closed P&L snapshots that downstream systems have already consumed (or if they can, consumers are idempotent).

## Decision

- [ ] ✅ All items green — close this ticket.
- [ ] ⚠️ Items 1–3 green, others amber — OK for now, open separate tickets for the amber items.
- [ ] 🔴 Items 1–3 have any red — **disable the endpoint immediately** (comment out the route) and reopen once fixed.

## Verification note for the reviewer

If the endpoint is already gated by an `ADMIN_KEY` env var compared with `hash_equals` and logs to a non-web-accessible file, this ticket can be closed as approved. A short confirmation in the ticket body is enough — no need for a new doc unless the audit turns up a finding.
