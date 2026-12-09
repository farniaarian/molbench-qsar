#!/usr/bin/env bash
set -euo pipefail

# Pushes the 7 scientific Markdown pages in ./wiki/ to the GitHub Wiki tab
# of both farniaarian/molbench-qsar and ArianFR/molbench-qsar.
# Note: GitHub lazily creates *.wiki.git only after "Create the first page"
# is clicked once in the GitHub web UI for each repository.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

for pair in "farniaarian:farniaarian/molbench-qsar" "ArianFR:ArianFR/molbench-qsar"; do
  account="${pair%%:*}"
  repo="${pair##*:}"
  echo "Publishing Wiki to https://github.com/${repo}/wiki ..."
  gh auth switch --user "$account" >/dev/null
  CLONE_DIR="$(mktemp -d)"
  git -c credential.helper= -c credential.helper='!gh auth git-credential' \
    clone "https://github.com/${repo}.wiki.git" "$CLONE_DIR"
  cp "$ROOT_DIR"/wiki/*.md "$CLONE_DIR/"
  (
    cd "$CLONE_DIR"
    git add -A
    if ! git diff --cached --quiet; then
      git commit -m "docs: publish scientific MolBench Wiki"
      git -c credential.helper= -c credential.helper='!gh auth git-credential' push origin HEAD
    fi
  )
  rm -rf "$CLONE_DIR"
done

gh auth switch --user farniaarian >/dev/null
echo "Done! Both GitHub Wikis are live."
