#!/usr/bin/env bash
set -euo pipefail

# Remove audit_dashboard/data/dashboard_data.json and audit_trail/data/dashboard_payload.json
# from the ENTIRE git history. These files are auto-regenerated hourly by GitHub Actions
# and were committed every hour for months, adding ~100MB/hr of growth to git history.
#
# REQUIREMENTS:
#   - pip install git-filter-repo
#   - A FRESH clone (git filter-repo refuses to run on repos with uncommitted changes
#     or existing remotes unless --force is used)
#   - Enough disk space (~2x repo size during repack)
#   - After completion, you MUST force-push: git push --force --all origin
#   - All collaborators must re-clone after force push
#
# USAGE:
#   git clone git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git repo-clean
#   cd repo-clean
#   bash tools/clean_git_history.sh
#   git remote add origin git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git
#   git push --force --all origin
#   git push --force --tags origin
#
# NOTE: Using SSH (git@github.com:...) is STRONGLY recommended for the force push.
#       HTTPS has a ~2GB transfer limit per push which may fail on large repos.
#       If SSH also fails, contact GitHub Support to run server-side cleanup, or
#       delete and re-create the repository from the filtered local copy.

echo "=== Git History Cleanup ==="
echo "Removing: audit_dashboard/data/dashboard_data.json"
echo "Removing: audit_trail/data/dashboard_payload.json"
echo ""
echo "These files are auto-generated hourly and should never have been committed."
echo "They are already in .gitignore so they won't be re-added."
echo ""

if ! command -v git-filter-repo &>/dev/null; then
    echo "ERROR: git-filter-repo not found. Install with: pip install git-filter-repo"
    exit 1
fi

echo "Starting filter-repo (this may take 5-10 minutes on this repo)..."
git filter-repo \
    --invert-paths \
    --path audit_dashboard/data/dashboard_data.json \
    --path audit_trail/data/dashboard_payload.json \
    --force

echo ""
echo "=== Done! ==="
echo "History has been rewritten. The files no longer exist in any commit."
echo ""
echo "NEXT STEPS:"
echo "  1. Re-add remote:  git remote add origin git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git"
echo "  2. Force push:     git push --force --all origin && git push --force --tags origin"
echo "  3. All collaborators must re-clone the repository after force push."
echo ""
echo "WARNING: This rewrites ALL commit hashes. Any open PRs will be invalidated."
