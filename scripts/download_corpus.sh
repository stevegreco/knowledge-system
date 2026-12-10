#!/usr/bin/env bash
# Downloads the GitLab handbook slice used as this project's corpus into data/raw/corpus.
# Safe to re-run: it updates the repo checkout and only fetches HTML pages it doesn't have yet.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO_DIR="$ROOT/data/raw/handbook-repo"
CORPUS="$ROOT/data/raw/corpus"
REPO_URL="https://gitlab.com/gitlab-com/content-sites/handbook.git"

# Sections ingested as Markdown. Legal is fetched as rendered HTML instead (see below).
MD_SECTIONS=(company people-group people-policies total-rewards finance leadership communication hiring tools-and-tips)
HTML_SECTION=legal
PDFS=(static/pdfs/legal/privacy/customer_dpa_05_01_26.pdf)

# 1. Shallow, sparse clone: only the folders we need, not all ~4,200 pages.
if [ ! -d "$REPO_DIR/.git" ]; then
  git clone --depth 1 --filter=blob:none --sparse "$REPO_URL" "$REPO_DIR"
fi
patterns=()
for s in "${MD_SECTIONS[@]}" "$HTML_SECTION"; do patterns+=("/content/handbook/$s/"); done
for p in "${PDFS[@]}"; do patterns+=("/$p"); done
git -C "$REPO_DIR" sparse-checkout set --no-cone "${patterns[@]}"
git -C "$REPO_DIR" pull --depth 1 --quiet

# 2. Markdown: mirror the chosen sections. --delete removes pages that left the source.
mkdir -p "$CORPUS/markdown"
for s in "${MD_SECTIONS[@]}"; do
  rsync -a --delete --include='*/' --include='*.md' --exclude='*' \
    "$REPO_DIR/content/handbook/$s/" "$CORPUS/markdown/$s/"
done

# 3. HTML: fetch the rendered page for each legal Markdown file from handbook.gitlab.com.
#    content/handbook/legal/a/b.md -> /handbook/legal/a/b/ ; .../_index.md -> the folder URL.
mkdir -p "$CORPUS/html/$HTML_SECTION"
fetched=0; failed=0
while IFS= read -r md; do
  rel="${md#content/}"; rel="${rel%.md}"; rel="${rel%_index}"; rel="${rel%/}"
  out="$CORPUS/html/${rel#handbook/}.html"
  [ -f "$out" ] && continue
  mkdir -p "$(dirname "$out")"
  if curl -sfL "https://handbook.gitlab.com/$rel/" -o "$out"; then
    fetched=$((fetched + 1)); sleep 0.3
  else
    rm -f "$out"; failed=$((failed + 1))
  fi
done < <(cd "$REPO_DIR" && find "content/handbook/$HTML_SECTION" -name '*.md')
echo "HTML: fetched $fetched new pages, $failed failed"

# 4. PDFs from the repo.
mkdir -p "$CORPUS/pdf"
for p in "${PDFS[@]}"; do cp "$REPO_DIR/$p" "$CORPUS/pdf/"; done

echo "Markdown files: $(find "$CORPUS/markdown" -name '*.md' | wc -l | tr -d ' ')"
echo "HTML files:     $(find "$CORPUS/html" -name '*.html' | wc -l | tr -d ' ')"
echo "PDF files:      $(find "$CORPUS/pdf" -name '*.pdf' | wc -l | tr -d ' ')"
if ! ls "$CORPUS/pdf" | grep -qi 10-k; then
  echo
  echo "Manual step: download GitLab's latest 10-K as PDF from https://ir.gitlab.com"
  echo "(the site blocks scripts) and save it as $CORPUS/pdf/gitlab-10-k.pdf"
fi
