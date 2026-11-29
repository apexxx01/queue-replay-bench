"""Independently reconstruct primary outcomes and invariants from HTTP receipts."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json

def verify(rows, native):
    assert len(rows) == 192 and {r['episode'] for r in rows} == set(range(192))
    assert set(Counter(r['scenario'] for r in rows).values()) == {32}
    totals = defaultdict(Counter)
    for row in rows:
        arm = row['arm']
        assert arm in ('control','ready')
        trace = row['trace']
        ticks = [e['tick'] for e in trace]
        assert ticks == sorted(set(ticks)) and 0 <= ticks[0] <= ticks[-1] < 60
        assert all(e['status'] in (200,429) for e in trace)
        delivered = [e for e in trace if e['status'] == 200]
        assert sorted(e['message'] for e in delivered) == list(range(12))
        for dest in range(3):
            assert [e['message'] for e in delivered if e['destination']==dest] == list(range(dest,12,3))
        on_time = sum(e['tick'] <= 15 for e in delivered) >= 10
        assert on_time == row['success'] and ticks[-1] == row['last_tick']
        totals[arm]['exposures'] += 1
        totals[arm]['conversions'] += int(on_time)
    assert set(totals) == {'control','ready'}
    variants = native['metrics'][0]['variants']
    for arm, t in totals.items():
        assert variants[arm]['n'] == t['exposures'] >= 50
        assert variants[arm]['sum'] == t['conversions'] >= 5
    return dict(totals)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--evidence',type=Path,default=Path(__file__).resolve().parents[1]/'evidence')
    p=parser.parse_args().evidence
    result=verify(json.loads((p/'episodes.json').read_text()),json.loads((p/'flagsmith.json').read_text()))
    print(json.dumps(result, indent=2))
    print('Verified all 192 episodes, 2,304 unique deliveries, ordering and the native metric join.')
