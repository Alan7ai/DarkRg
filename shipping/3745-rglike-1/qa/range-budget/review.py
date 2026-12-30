"""Read one finished round's 3721 rolling window, without opening the player DB."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import runpy


CANDIDATE = Path(__file__).resolve().parents[2]
SLOT = CANDIDATE / 'runtime/lower-floor-3744/client-profile/Saved/SaveGames/DNDRange3721.sav'
READER = runpy.run_path(str(CANDIDATE.parents[1] / 'tools/read-range-3721.py'))['read_windows']
GROUPS = ('Controller', 'CrowdFollowing', 'UpdateRate', 'Brain', 'Movement', 'Animation', 'Sight', 'Steering')


def estimate(row):
    # Illustrative cost when two consecutive scans have identical memberships.
    # Each object is looked up twice and each hit costs its 1-based position.
    # Sight and steering additionally used Array_AddUnique on empty-to-full lists.
    paired = sum(row[k] * (row[k] + 1) for k in GROUPS)
    unique = sum(row[k] * (row[k] - 1) // 2 for k in ('Sight', 'Steering'))
    return dict(previousArrayComparisons=paired + unique,
                currentHashLookups=2 * sum(row[k] for k in GROUPS) + row['Sight'] + row['Steering'],
                currentHashInsertions=sum(row[k] for k in GROUPS) + row['Sight'] + row['Steering'])


def review(run, slot):
    directory = CANDIDATE / 'runtime/runs' / run
    events = [json.loads(line) for line in (directory / 'start-events.jsonl').read_text(encoding='utf-8-sig').splitlines()
              if line.strip()]
    stat = slot.stat()
    data = slot.read_bytes()
    if stat.st_mtime_ns != slot.stat().st_mtime_ns or stat.st_size != len(data):
        raise ValueError('Range slot changed during read')
    saved = datetime.fromtimestamp(stat.st_mtime, timezone.utc)
    # The legacy slot has no match ID. Refuse to attribute a new window to
    # an older match or to claim coverage before the first available sample.
    periods = [(begin, end) for begin, end in zip(events, events[1:])
               if begin['event'] == 'published' and end['event'] == 'released'
               and begin['generation'] == end['generation']
               and datetime.fromisoformat(begin['at']) <= saved <= datetime.fromisoformat(end['at'])]
    if len(periods) != 1:
        raise ValueError('Slot timestamp outside a single published and released round')
    rows = READER(data)
    if len(rows) < 2:
        raise ValueError('Need at least two scans')
    pairs = list(zip(rows, rows[1:]))
    if any(b['Scan'] != a['Scan'] + 1 or b['RealTime'] <= a['RealTime'] for a,b in pairs):
        raise ValueError('Non-sequential scans or real clock')
    peak = max(rows, key=lambda r: estimate(r)['previousArrayComparisons'])
    return dict(run=run, generation=periods[0][0]['generation'], binding='slot-modification-time-only',
                savedUTC=saved.isoformat(), slotSHA256=hashlib.sha256(data).hexdigest(),
                samples=len(rows), scan=[rows[0]['Scan'], rows[-1]['Scan']],
                maxRealInterval=round(max(b['RealTime']-a['RealTime'] for a,b in pairs), 6),
                maxNetControllerDrop=max([0]+[a['Controller']-b['Controller'] for a,b in pairs]),
                counts={k:[min(r[k] for r in rows), max(r[k] for r in rows)]
                        for k in (*GROUPS, 'CandidateBootstrapPasses')},
                unchangedMembershipEstimate=dict(scan=peak['Scan'], **estimate(peak)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run')
    parser.add_argument('--slot', type=Path, default=SLOT)
    args = parser.parse_args()
    print(json.dumps(review(args.run, args.slot), indent=2))
