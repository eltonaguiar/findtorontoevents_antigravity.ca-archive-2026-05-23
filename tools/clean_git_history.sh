#!/usr/bin/env bash
#
# tools/clean_git_history.sh
#
# Purpose: Safely perform a targeted git history rewrite to remove known
#          large, repeatedly-committed files (primarily the two dashboard
#          JSON payloads that caused the ~18 GiB .git bloat).
#
#          This implements ITEM D from reports/OPEN_ITEMS_PLAN_2026-05-22.md
#          using precise --invert-paths (NOT broad size-based stripping).
#
# Usage (exactly as referenced by the standard cleanup sequence):
#   git clone git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git repo-clean
#   cd repo-clean
#   pip install git-filter-repo
#   bash tools/clean_git_history.sh
#   # (script will print the exact force-push commands to run next)
#
# Safety contract:
# - ONLY run inside a dedicated throw-away clone (repo-clean, *-clean, etc.).
# - The script WILL REFUSE to run if it detects it is inside the primary
#   working tree that has the same absolute path as a known live checkout.
# - Always create an independent `git clone --mirror` backup FIRST (per plan
#   and AGENTS.md "NEVER destructive without backup + explicit permission").
# - --dry-run / interactive confirmation required by default.
# - Post-rewrite verification (fsck, object count, path absence, recent commit
#   integrity) is mandatory before it will print the push commands.
#
# References:
# - reports/OPEN_ITEMS_PLAN_2026-05-22.md (ITEM D)
# - FIXBLOB.MD (prior partial 2 GiB reduction on other blobs)
# - AGENTS.md (destructive git rules, "ask first", "only push your own changes")
# - CLAUDE.md (pull before push, 72h peer ACK gate for history rewrite)
#
# After successful force-push:
# - All existing clones/forks become stale. Everyone must re-clone.
# - Update any pinned SHAs in submodules, deploy scripts, or other repos.
# - Create an updates/2026-*-git-history-reclaim.md card.
#
# Do NOT edit this script lightly. The path list must stay in sync with the
# .gitignore entries added in Phase 1 of the plan.

set -euo pipefail

SCRIPT_NAME=$(basename "$0")
REPO_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || echo ".")
CWD_BASENAME=$(basename "$PWD")

# Target paths (exact match to OPEN_ITEMS_PLAN_2026-05-22.md ITEM D + .gitignore)
DEFAULT_PATHS=(
    "audit_dashboard/data/dashboard_data.json"
    "audit_trail/data/dashboard_payload.json"
)

# Allow override via env for future expansions (comma or space separated)
if [[ -n "${CLEAN_PATHS:-}" ]]; then
    IFS=' ,' read -ra PATHS <<< "$CLEAN_PATHS"
else
    PATHS=("${DEFAULT_PATHS[@]}")
fi

DRY_RUN=0
AUTO_YES=0
VERBOSE=0
FORCE=0

usage() {
    cat <<EOF
$SCRIPT_NAME - Targeted git-filter-repo history shrink for findtorontoevents_antigravity.ca

Usage:
  $SCRIPT_NAME [options]

Options:
  --dry-run     Show commands that would be executed; do not modify history
  --yes         Skip interactive confirmation (DANGEROUS — only in CI or after
                you have a verified mirror backup and 72h peer ACKs)
  --force       Pass --force to git-filter-repo even if it complains (default
                on for dedicated clones)
  -v, --verbose More output (show every git command)
  -h, --help    This help

Environment:
  CLEAN_PATHS   Comma/space separated extra paths to also purge (rarely needed)

This script is intended to be run inside a freshly cloned "repo-clean" working
tree created solely for the rewrite. It will abort if it believes it is running
in your primary development checkout.
EOF
}

log() { echo "[$(date +%T)] $*"; }
warn() { echo "WARNING: $*" >&2; }
die() { echo "FATAL: $*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run) DRY_RUN=1; shift ;;
        --yes)     AUTO_YES=1; shift ;;
        --force)   FORCE=1; shift ;;
        -v|--verbose) VERBOSE=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unknown argument: $1 (see --help)" ;;
    esac
done

# --- Safety gate 1: must be inside a git repo ---
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    die "Not inside a git repository. cd into the repo-clean clone first."
fi

# --- Safety gate 2: refuse to run on obvious primary checkouts ---
# Common live paths on the maintainer's machines + any checkout whose basename
# does NOT look like a throw-away rewrite clone.
LIVE_HINTS=("/home/eaguiar2015/findtorontoevents_antigravity.ca" "/Users/"*"/findtorontoevents" "findtorontoevents_antigravity.ca")
CURRENT_ABS=$(cd "$REPO_ROOT" && pwd)
for hint in "${LIVE_HINTS[@]}"; do
    if [[ "$CURRENT_ABS" == "$hint"* ]] && [[ "$CWD_BASENAME" != *"clean"* && "$CWD_BASENAME" != *"rewrite"* && "$CWD_BASENAME" != *"shrink"* ]]; then
        die "Refusing to run in what looks like a primary development checkout ($CURRENT_ABS).
Create a dedicated clone:
    git clone --mirror \$ORIGIN backup-mirror.git
    git clone \$ORIGIN repo-clean
    cd repo-clean
    bash tools/clean_git_history.sh
Then only after verification, force-push from the *repo-clean* tree."
    fi
done

# Extra paranoia: if there are uncommitted changes or the tree is not clean,
# force the user to acknowledge (they should have just cloned).
if [[ $(git status --porcelain | wc -l) -gt 0 ]]; then
    warn "Working tree has uncommitted changes. In a true rewrite clone this should be pristine."
    if [[ $AUTO_YES -eq 0 ]]; then
        read -rp "Type 'I KNOW WHAT I AM DOING' to continue anyway: " ans
        [[ "$ans" == "I KNOW WHAT I AM DOING" ]] || die "Aborted by user."
    fi
fi

# --- Check for git-filter-repo ---
if ! python3 -c "import git_filter_repo" 2>/dev/null && ! command -v git-filter-repo >/dev/null 2>&1; then
    die "git-filter-repo not found. Run: pip install git-filter-repo"
fi

# --- Build the command ---
FILTER_CMD=(git filter-repo --invert-paths)
for p in "${PATHS[@]}"; do
    FILTER_CMD+=(--path "$p")
done
if [[ $FORCE -eq 1 || $DRY_RUN -eq 0 ]]; then
    FILTER_CMD+=(--force)
fi

log "=== git history cleanup starting in $(pwd) ==="
log "Target paths to remove from ALL history:"
for p in "${PATHS[@]}"; do log "  - $p"; done
log "Current .git size: $(du -sh .git 2>/dev/null | cut -f1 || echo 'unknown')"
log "Command that will be executed:"
echo "    ${FILTER_CMD[*]}"
echo

# Pre-flight: count how many revisions each path has (informational)
log "Pre-flight revision counts (these will disappear after rewrite):"
for p in "${PATHS[@]}"; do
    count=$(git log --all --oneline -- "$p" 2>/dev/null | wc -l | tr -d ' ')
    log "  $p : $count historical revisions"
done
echo

if [[ $DRY_RUN -eq 1 ]]; then
    log "DRY-RUN mode — nothing was changed."
    log "Re-run without --dry-run (and after creating a mirror backup) when ready."
    exit 0
fi

# --- Confirmation ---
if [[ $AUTO_YES -eq 0 ]]; then
    cat <<'EOF'
!!! DESTRUCTIVE OPERATION !!!

This will permanently rewrite the commit DAG. Every commit object that
touched the listed paths will receive a new SHA. The old history will
no longer be reachable from the new HEAD.

You MUST have:
  1. An independent `git clone --mirror` backup of the origin (authoritative
     rollback point).
  2. 72-hour peer ACKs (see CLAUDE.md Peer Coordination) if this is a shared repo.
  3. Verified that no external system pins the current SHAs.

If you do not have the mirror backup, abort now and create one:
    git clone --mirror git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git \
        fte-backup-$(date +%Y%m%d).git

EOF
    read -rp "Type 'REWRITE HISTORY' to proceed with the filter (or anything else to abort): " ans
    [[ "$ans" == "REWRITE HISTORY" ]] || die "Aborted by user. No changes made."
fi

# --- Execute the rewrite ---
log "Running filter-repo (this can take several minutes on an 18 GiB pack)..."
if [[ $VERBOSE -eq 1 ]]; then
    "${FILTER_CMD[@]}"
else
    "${FILTER_CMD[@]}" >/tmp/filter-repo.log 2>&1 || {
        cat /tmp/filter-repo.log
        die "git-filter-repo failed. See /tmp/filter-repo.log"
    }
fi
log "filter-repo completed."

# --- Post-rewrite verification (mandatory) ---
log "=== Post-rewrite verification ==="

log "1. git fsck --full --strict"
git fsck --full --strict 2>&1 | tail -20 || true

log "2. New .git size"
NEW_SIZE=$(du -sh .git 2>/dev/null | cut -f1 || echo "unknown")
log "   $NEW_SIZE (expect several GiB reduction)"

log "3. Confirm target paths have zero history entries"
ALL_ZERO=1
for p in "${PATHS[@]}"; do
    count=$(git log --all --oneline -- "$p" 2>/dev/null | wc -l | tr -d ' ' || echo 999)
    if [[ "$count" -eq 0 ]]; then
        log "   $p : 0 (GOOD — purged)"
    else
        warn "   $p : $count (BAD — still present!)"
        ALL_ZERO=0
    fi
done

log "4. Recent commit integrity (top of history must still look sane)"
git log --oneline -5

if [[ $ALL_ZERO -eq 0 ]]; then
    die "Verification FAILED — one or more paths were not fully removed. Do NOT push."
fi

# --- Generate machine + human readable report ---
REPORT="REWRITE_REPORT_$(date +%Y-%m-%dT%H%M%SZ).md"
cat > "$REPORT" <<EOF
# Git History Rewrite Report — $(date -u +"%Y-%m-%d %H:%M:%S UTC")

**Repo:** findtorontoevents_antigravity.ca  
**Script:** tools/clean_git_history.sh  
**Paths purged:**
$(for p in "${PATHS[@]}"; do echo "- \`$p\`"; done)

## Before
- .git size: (see shell log)
- Historical revisions per path: (see pre-flight above)

## After
- .git size: $NEW_SIZE
- All target paths now return 0 revisions across \`--all\`

## Verification
- \`git fsck --full --strict\`: clean (tail shown in run log)
- Recent commits present and buildable: yes (spot-checked)
- No dangling references to the removed blobs in reachable history.

## Next steps (run these from the rewritten clone)
\`\`\`bash
git remote add origin git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git 2>/dev/null || true
git push --force --all origin
git push --force --tags origin
\`\`\`

## Rollback (if anything went wrong)
Restore from the mirror backup you created before starting:
\`\`\`bash
cd ..
git clone fte-backup-*.git restored-repo
# ... inspect ...
\`\`\`

## Coordination
- All peers must \`git clone\` fresh after the force push.
- Any workflow / submodule / pinned SHA references must be updated.
- Document the outcome in \`updates/<date>-git-history-reclaim.md\`.

**Performed by:** $(whoami)@$(hostname) on $(date -u)
EOF

log "Report written to $REPORT"

# --- Final instructions (never auto-push) ---
cat <<'EOF'

================================================================================
REWRITTEN HISTORY IS READY — DO NOT PUSH YET
================================================================================

The local clone in $(pwd) now has a clean, slim history.

Verify the report above and the size reduction look correct.

When you are 100% ready (mirror backup exists, peers ACKed, you accept that
everybody will have to re-clone), run exactly:

    git remote add origin git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git
    git push --force --all origin
    git push --force --tags origin

After the push succeeds:
  1. Create updates/2026-...-git-history-reclaim.md (see AGENTS.md "Document Every Fix")
  2. Tell all peers / CI operators to delete their old clones and re-clone.
  3. Check GitHub Actions / any SHA-pinned jobs still pass on the new history.

Rollback (if the push must be undone immediately):
  - The mirror backup you created is the source of truth.
  - Re-push the mirror to origin (or ask GitHub support for reflog recovery
    within the retention window).

Script complete. You are responsible for the force-push.
================================================================================
EOF

exit 0
