#!/usr/bin/env bash
# Downloads the OKF bundles in ghchinoy/okf-bundles into data/raw/okf/<bundle>/, one catalog per bundle.
# Safe to re-run: if a download fails, the old files stay. The bundles are licensed CC0-1.0.
set -euo pipefail

# Pinned, so eval results stay comparable. To update, set this to a newer commit of the main branch (or to main for the latest).
COMMIT=1f3b8d06bf6970403e503f9aebe2c4c2410e1e48

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OKF="$ROOT/data/raw/okf"
REPO=ghchinoy/okf-bundles
STAGING="$(mktemp -d)"
trap 'rm -rf "$STAGING"' EXIT
fetch() { curl -fsSL --retry 5 --retry-delay 20 "$@"; }

# 1. Turn a branch name into the commit it points to, so VERSION records exactly what was loaded.
SHA="$(fetch "https://api.github.com/repos/$REPO/commits/$COMMIT" | sed -nE 's/^  "sha": "([0-9a-f]{40})",/\1/p')"
[[ "$SHA" =~ ^[0-9a-f]{40}$ ]] || { echo "Could not find commit $COMMIT of $REPO."; exit 1; }

# 2. One archive of the whole repo. It is small (about 500 KB).
fetch "https://codeload.github.com/$REPO/tar.gz/$SHA" -o "$STAGING/repo.tar.gz"
tar -xzf "$STAGING/repo.tar.gz" -C "$STAGING" --strip-components 1

# 3. Mirror the Markdown of each bundle. --delete removes concepts that left the source.
#    Files and folders starting with "." are not part of a bundle, per the OKF spec.
mkdir -p "$OKF"
for bundle in "$STAGING"/bundles/*/; do
  name="$(basename "$bundle")"
  rsync -a --delete --exclude='.*' --include='*/' --include='*.md' --exclude='*' "$bundle" "$OKF/$name/"
done

# 4. Written last, so if it exists, the download finished.
echo "$REPO $SHA" | tee "$OKF/VERSION"
echo "Bundles: $(find "$OKF" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')," \
  "Markdown files: $(find "$OKF" -name '*.md' | wc -l | tr -d ' ')"
