#!/bin/bash
# Run from a clean checkout on main, with the project environment activated.
set -euo pipefail
cd "$(dirname "$0")"
export TZ=Asia/Shanghai
if [[ "$(git branch --show-current)" != main ]] || ! git diff --cached --quiet; then
    echo 'Expected main and a clean staging area' >&2
    exit 1
fi
if [[ "${1:-}" != --publish-only ]]; then
    python3 run.py
fi
python3 - <<'PY'
from datetime import date
from pathlib import Path
import json

latest = json.loads(Path('data/latest.json').read_text())
profile = json.loads(Path('config.json').read_text())['author_id']
record = json.loads(Path('data/citation_history.json').read_text())[-1]
report = Path('data/citations.md').read_text()
if (record['date'] != date.today().isoformat() or not record['papers']
        or latest != {'author_id': profile, **record}
        or f"Last updated: {record['date']}\n" not in report
        or f"Total Citations: {record['total_citations']}\n" not in report):
    raise SystemExit('Missing, stale or inconsistent Scholar report')
PY
git add -- data/latest.json
git add -u -- data/citation_history.json data/citations.md data/README.md \
    data/dashboard.html data/{citation,paper}_trends.{png,html}
if ! git diff --cached --quiet; then
    git commit -m "Update citation statistics [$(date +%F)]"
    git push origin HEAD:main
fi
