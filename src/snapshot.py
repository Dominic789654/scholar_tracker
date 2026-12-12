"""Validate a full Scholar profile before rendering it on the public site."""

from datetime import date


def verified_record(snapshot, author_id):
    if not author_id or snapshot.get('author_id') != author_id:
        raise ValueError('Wrong Scholar profile')
    if snapshot.get('date') != date.today().isoformat():
        raise ValueError('Snapshot must be from today')
    papers = snapshot['papers']
    if not isinstance(papers, list) or not papers:
        raise ValueError('Expected a full list of papers')
    for paper in papers:
        if (set(paper) != {'title', 'citations', 'year'} or not isinstance(paper['title'], str)
                or not paper['title'].strip() or not isinstance(paper['year'], (str, int))
                or type(paper['citations']) is not int or paper['citations'] < 0):
            raise ValueError('Malformed paper')
    counts = sorted((paper['citations'] for paper in papers), reverse=True)
    expected = {
        'total_citations': sum(counts),
        'h_index': sum(count >= rank for rank, count in enumerate(counts, 1)),
        'i10_index': sum(count >= 10 for count in counts),
    }
    if any(type(snapshot[key]) is not int or snapshot[key] != value for key, value in expected.items()):
        raise ValueError('Scholar summary does not match the paper list')
    return {'date': snapshot['date'], **expected, 'papers': papers}
