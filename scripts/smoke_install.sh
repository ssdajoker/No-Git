#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"

tmp="$(mktemp -d)"
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT

python3 -m venv "$tmp/venv"

# shellcheck disable=SC1091
source "$tmp/venv/bin/activate"
python -m pip install --upgrade pip >/dev/null

cd "$repo_root"
export PIP_CACHE_DIR="$tmp/pip-cache"
mkdir -p "$PIP_CACHE_DIR"
pip install . >/dev/null

nogit --help >/dev/null
nogit --version >/dev/null

work="$tmp/work"
mkdir -p "$work"
cd "$work"

git init -q
git config user.email "smoke@example.com"
git config user.name "Smoke"
printf "hello\n" > file.txt
git add -A
git commit -qm "chore: seed"

cat > nogit_state.yaml <<'YAML'
project: Smoke Demo
lineage: main
version: 0.0.1
phase: 3
status: ready
backend:
  type: git
  trunk: main
  repo_path: .
  tag_prefix: v
gates:
  tests_command: python -c "print('ok')"
  require_green_for_release: true
  require_clean_worktree_for_release: true
derivation:
  timezone: UTC
  ignore_types: [chore]
  section_order: [Added, Changed, Fixed, Removed]
YAML

nogit --state nogit_state.yaml fix >/dev/null
nogit --state nogit_state.yaml verify >/dev/null
nogit --state nogit_state.yaml gauntlet --tier 0 >/dev/null

# Failure case 1: drift detected
printf "\nDRIFT\n" >> README.md
set +e
out="$(nogit --mommy --state nogit_state.yaml verify 2>&1)"
code=$?
set -e
echo "$out" | grep -q "Drift detected"
echo "$out" | grep -q "Mommy mode engaged"
test "$code" -ne 0

# Failure case 2: dirty tree blocks release
set +e
out="$(nogit --mommy --state nogit_state.yaml release 2>&1)"
code=$?
set -e
echo "$out" | grep -q "Working tree is not clean"
echo "$out" | grep -Eqi "working tree is dirty|commit or stash"
test "$code" -ne 0

# Failure case 3: missing git (simulate by removing git from PATH)
set +e
out="$(PATH="$tmp/venv/bin" nogit --mommy --state nogit_state.yaml doctor 2>&1)"
code=$?
set -e
echo "$out" | grep -Eqi "git executable not found|install git"
echo "$out" | grep -Eqi "take a breath"
test "$code" -ne 0

pip uninstall -y nogit >/dev/null
if [ -e "$tmp/venv/bin/nogit" ]; then
  echo "Expected $tmp/venv/bin/nogit to be removed after uninstall." >&2
  exit 1
fi

echo "smoke ok"
