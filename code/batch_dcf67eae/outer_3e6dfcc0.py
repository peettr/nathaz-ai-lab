import csv
GATE='Kaimal ensemble chi-square PSD gate'
class AdjustedEnd(Exception): pass

def run(p):
    plan=p.KEYS.copy(); pending=list(plan); skips=[]; done=[]; last={}
    emit=p.emit; loaded=set(); events={k:[] for k in ('load','solve_complete','written')}
    rows={r['geometry_id']:r for r in csv.DictReader(open(root/'geometry_manifest.csv'))}
    def observe(**r):
        nonlocal last
        emit(**r); last=r; stage=r['stage']; c=r.get('case')
        if stage in events: events[stage].append((c,r['kind'],r['index']))
        if stage=='loader': loaded.add(r['kind'])
        if stage=='solve_failed': raise RuntimeError('solve_failed')
        if stage=='geometry_end':
            if pending[0]!=c or r['written']!=20: raise RuntimeError('geometry inventory')
            done.append(pending.pop(0))
            if skips and not pending: raise AdjustedEnd
    p.emit=observe
    try:
        while pending:
            p.KEYS={c:plan[c] for c in pending}
            try: p.pilot()
            except AdjustedEnd: break
            except ValueError as e:
                if not pending or type(e)!=ValueError or e.args!=(GATE,): raise
                c=pending[0]
                if rows[c]['split']!='train' or last.get('stage')!='spectrum_gate' or last['case']!=c or last['passed'] is not False: raise
                if len(last['seeds'])!=9 or not last['by_band_floor'] or not last['bands']: raise
                if any(f.name.startswith(c) for f in root.rglob('*')) or any(k[0]==c for v in events.values() for k in v): raise
                inventory(); skips.append(pending.pop(0))
                emit(**dict(last,stage='psd_skip',reason=GATE,geometry_seed=rows[c]['seed'])); sync()
                if len(skips)+1>3: raise RuntimeError('training exclusion stop including F083')
            else:
                if pending or last.get('stage')!='end': raise RuntimeError('missing end')
                break
        expected={(c,k,j) for c in done for k in plan[c] for j in plan[c][k]}
        n=20*(len(plan)-len(skips))
        if len(expected)!=n or any(len(v)!=n or set(v)!=expected for v in events.values()) or (n and loaded!={'WIND','EQ'}): raise RuntimeError('adjusted inventory')
        if any(not (root/f'{c}_{k}_{j:02}.npy').is_file() for c,k,j in expected): raise RuntimeError('missing file')
        if skips: emit(stage='end',planned=20*len(plan),skipped=skips,attempted=n,written=n,failed=0,geometries_completed=len(done),inventory=inventory())
        return 23 if skips else 0
    finally:
        p.KEYS=plan; p.emit=emit
        emit(stage='skip_summary',skipped=skips,completed=done,pending=pending)

if __name__=='__main__':
    if sys.argv[1:]: raise SystemExit('invalid arguments')
    sys.stdout=Mirror()
    import production_wave as p
    try: sys.exit(run(p))
    except WriteStop as e:
        p.emit(stage='write_stop',cause=str(e)); raise SystemExit(14)
