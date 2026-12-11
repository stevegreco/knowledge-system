#!/usr/bin/env bash
# Downloads the slice of GitLab's product docs used as the gitlab-docs catalog into data/raw/gitlab-docs.
# Safe to re-run: if a download fails, the old files stay. The docs are licensed CC BY-SA 4.0.
set -euo pipefail

# Docs describe a version, and so do answers from them. A release branch only gets fixes for that release;
# the main branch describes features nobody has yet. After a change here, also change the version in config.py.
BRANCH=19-6-stable-ee
SECTIONS=(user ci security subscriptions)

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DOCS="$ROOT/data/raw/gitlab-docs"
PROJECT="https://gitlab.com/gitlab-org/gitlab"
API="https://gitlab.com/api/v4/projects/gitlab-org%2Fgitlab"
STAGING="$(mktemp -d)"
trap 'rm -rf "$STAGING"' EXIT
fetch() { curl -fsSL --retry 5 --retry-delay 20 "$@"; }

# 1. Look up the branch's commit once, so that every section comes from the same one.
COMMIT="$(fetch "$API/repository/branches/$BRANCH" | sed -E 's/.*"commit":\{"id":"([0-9a-f]{40})".*/\1/')"
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || { echo "Could not find the latest commit of $BRANCH."; exit 1; }

# 2. One archive per section. A sparse git clone would also do, but this repo is so large that GitLab
#    often refuses one. Page by page would be 1,200 requests, and get rate-limited.
for s in "${SECTIONS[@]}"; do
  echo "Downloading doc/$s"
  fetch "$PROJECT/-/archive/$COMMIT/docs.tar.gz?path=doc/$s" -o "$STAGING/$s.tar.gz"
  mkdir "$STAGING/$s"
  tar -xzf "$STAGING/$s.tar.gz" -C "$STAGING/$s" --strip-components 1
done

# 3. Mirror the Markdown, now that everything has arrived. --delete removes pages that left the source.
mkdir -p "$DOCS/markdown"
for s in "${SECTIONS[@]}"; do
  rsync -a --delete --include='*/' --include='*.md' --exclude='*' "$STAGING/$s/doc/$s/" "$DOCS/markdown/$s/"
done

# 4. Written last, so if it exists, the download finished.
echo "$BRANCH $COMMIT" | tee "$DOCS/VERSION"
echo "Markdown files: $(find "$DOCS/markdown" -name '*.md' | wc -l | tr -d ' ')"
