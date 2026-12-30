"""Recount the preserved judgements. Only Python's standard library is required."""
from collections import Counter
from pathlib import Path
import json

rows = json.loads(Path(__file__).with_name('evidence.json').read_text())['records']
assert len({r['source'] for r in rows}) == len({r['company'] for r in rows}) == len(rows) == 50
counts = Counter((r['shortlist'], r['audit']) for r in rows)
for decision in ('Review','Skip'):
    print(decision, {label:counts[decision,label] for label in ('Match','Outside','Unresolved')})
assert counts == {('Review','Match'):26, ('Review','Unresolved'):6,
                  ('Skip','Match'):3, ('Skip','Outside'):12, ('Skip','Unresolved'):3}
print('Misses:', ', '.join(r['company'] for r in rows if (r['shortlist'], r['audit']) == ('Skip','Match')))
print('Share of known matches found:', format(counts['Review','Match']/sum(r['audit']=='Match' for r in rows),'.1%'))
print('Recount complete. This checks saved labels, not current vacancies.')
