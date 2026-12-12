import json
from unittest.mock import Mock

import pytest
import requests

import run
from src.dashboard_generator import DashboardGenerator
from src.exceptions import DataFetchError
from src.scholar_tracker import ScholarTracker


def test_failed_fetch_does_not_publish(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)
    monkeypatch.setattr(ScholarTracker, 'update_history', lambda _: False)
    assert run.main() != 0
    assert not (tmp_path / 'data/latest.json').exists()


def test_forbidden_has_no_retry(monkeypatch):
    response = requests.Response()
    response.status_code = 403
    get = Mock(return_value=response)
    monkeypatch.setattr(requests, 'get', get)
    tracker = ScholarTracker(author_id='me', use_free_proxy=False)
    tracker.scraper_api_key = None
    assert tracker.get_author_stats(max_retries=3, retry_delay=0) is None
    assert get.call_count == 1


@pytest.mark.parametrize('problem', ['profile', 'metrics', 'count', 'more', 'login'])
def test_reject_incomplete_response(monkeypatch, problem):
    tracker = ScholarTracker(author_id='me', use_free_proxy=False)
    markup = '''<div id="gsc_prf_in">Name</div><table id="gsc_rsb_st">
    <tr><th>Metric</th><th>All</th></tr><tr><td>Citations</td><td>13</td></tr>
    <tr><td>h</td><td>1</td></tr><tr><td>i10</td><td>1</td></tr></table>
    <tr class="gsc_a_tr"><a class="gsc_a_at" href="?user=me">A</a>
    <a class="gsc_a_ac">13</a></tr><span id="gsc_a_nn">1-1</span>'''
    invalid = {'profile': markup.replace('user=me', 'user=other'),
               'metrics': markup.replace('>13<', '>?<'),
               'count': markup.replace('1-1', '1-2'),
               'more': markup + '<button id="gsc_bpf_more"></button>',
               'login': '<form>Sign in</form>'}
    monkeypatch.setattr(tracker, '_make_request', Mock(return_value=Mock(status_code=200, text=invalid[problem])))
    with pytest.raises(DataFetchError):
        tracker._manual_fetch_author_data('me')


def test_multiday_gap_is_not_monthly_growth(tmp_path):
    history = tmp_path / 'history.json'
    history.write_text(json.dumps([{'date': d, 'total_citations': n, 'papers': []}
                                  for d, n in [('2026-10-22', 1490), ('2026-12-12', 1658)]]))
    payload = DashboardGenerator(str(history), str(tmp_path / 'report.html'))._build_payload()
    assert payload['summary']['last_30_growth'] is None
    assert payload['summary']['latest_growth'] == 168


def test_check_submitted_counts_and_date():
    from datetime import date
    from src.snapshot import verified_record

    data = {'date': date.today().isoformat(), 'author_id': 'me', 'total_citations': 13,
            'h_index': 1, 'i10_index': 1, 'papers': [{'title': 'A', 'year': '2025', 'citations': 13}]}
    assert verified_record(data, 'me')['total_citations'] == 13
    for change in [{'author_id': 'wrong'}, {'date': '2000-01-01'}, {'total_citations': 1},
                   {'h_index': 2}, {'i10_index': 0}, {'papers': []}]:
        with pytest.raises(ValueError):
            verified_record({**data, **change}, 'me')
