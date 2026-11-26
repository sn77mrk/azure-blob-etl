#!/usr/bin/env bash
# macOS: venv -> deps -> Azurite (local copy via npm) -> tests -> demo -> results/DEMO.md
#   bash run_all_mac.sh        (first run ~5-10 min: PySpark and Azurite download)
set -euo pipefail
cd "$(dirname "$0")"

command -v node >/dev/null || { echo "Node.js is needed for the Azure Blob emulator: brew install node"; exit 1; }
for v in 17 21; do JH=$(/usr/libexec/java_home -v $v 2>/dev/null || true); [ -n "$JH" ] && break; done
[ -z "${JH:-}" ] && { echo "Java 17 or 21 is needed for Spark: brew install openjdk@17"; exit 1; }
export JAVA_HOME="$JH"

PY=$(command -v python3.12 || command -v python3.11 || command -v python3.10 || command -v python3)
[ -d .venv ] || "$PY" -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt

[ -x .azurite/node_modules/.bin/azurite-blob ] || npm install --no-audit --no-fund --prefix .azurite azurite >/dev/null
export AZURITE_BIN="$PWD/.azurite/node_modules/.bin/azurite-blob"

echo "==> Tests (Azurite starts automatically)"
python -m pytest -q

echo "==> Demo"
"$AZURITE_BIN" --silent --location "$(mktemp -d)" --blobPort 10000 >/dev/null 2>&1 &
AZ=$!
trap 'kill $AZ 2>/dev/null || true' EXIT
for _ in $(seq 1 40); do (echo >/dev/tcp/127.0.0.1/10000) 2>/dev/null && break; sleep 0.5; done
python scripts/run_demo.py > /dev/null
echo "Done. Open results/DEMO.md"
