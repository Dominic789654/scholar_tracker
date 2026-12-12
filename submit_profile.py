"""Read the public profile locally. Send only validated publication statistics to Actions."""

import argparse
import json
import subprocess
from pathlib import Path

from src.scholar_tracker import ScholarTracker
from src.snapshot import verified_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--submit', action='store_true', help='Trigger the configured GitHub workflow')
    parser.add_argument('--repo', required=True, help='Owner/repository of the tracker')
    parser.add_argument('--ref', default='main')
    args = parser.parse_args()
    author_id = json.loads(Path('config.json').read_text())['author_id']
    tracker = ScholarTracker(author_id=author_id, use_free_proxy=False, max_retries=2)
    tracker.scraper_api_key = None
    record = tracker.get_author_stats()
    if not record:
        raise SystemExit('Failed to collect Scholar profile')
    snapshot = {'author_id': author_id, **record}
    verified_record(snapshot, author_id)
    print(record['date'], 'papers:', len(record['papers']), 'citations:', record['total_citations'],
          'h-index:', record['h_index'], 'i10-index:', record['i10_index'], flush=True)
    if args.submit:
        subprocess.run(['gh', 'workflow', 'run', 'update_citations.yml', '--repo', args.repo,
                        '--ref', args.ref, '--json'], text=True, check=True,
                       input=json.dumps({'snapshot': json.dumps(snapshot, ensure_ascii=False)}))


if __name__ == '__main__':
    main()
