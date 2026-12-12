"""Observe F050's second calibration attempt without editing frozen production_wave.py."""
import json
import sys


def install(p):
    np = p.np
    simulate, retry, advance = p.simulate, p.calibration_retry, p.advance

    def capture_retry(solve, wipe, case, amp, factor):
        if case != 'F050':
            return retry(solve, wipe, case, amp, factor)

        def capture(graph, nodes, a, b, vals, kind, caps, damper):
            levels = np.array([0.] + [graph['xy'][j][1] for j in nodes])
            hi = np.diff(levels)
            hinges = [(i, j, k, int(np.argmin(abs(levels-graph['xy'][j][1]))))
                      for typ, i, j, k, *_ in graph['members'] if typ == 'hinge']
            assert kind == 'EQ' and len(nodes) == 11 and (hi > 0).all()
            assert {j for _, j, _, _ in hinges} == set(caps)
            assert all(abs(levels[l]-graph['xy'][j][1]) < 1e-6 and caps[j] > 0
                       for _, j, _, l in hinges)
            assert set(range(1, len(nodes)+1)) <= {l for _, _, _, l in hinges}
            drift, mu = np.zeros(len(nodes)), np.zeros(len(hinges))
            t, count = 0., 0

            def capture_advance(ops, dt, committed, report):
                def after_commit():
                    nonlocal t, count
                    committed()
                    u = [0.] + [ops.nodeDisp(j, 1) for j in nodes]
                    np.maximum(drift, abs(np.diff(u)/hi), out=drift)
                    np.maximum(mu, [abs(ops.nodeDisp(i, 3)-ops.nodeDisp(j, 3))*k/caps[j]
                                    for i, j, k, _ in hinges], out=mu)
                    t, count = float(ops.getTime()), count+1
                return advance(ops, dt, after_commit, report)

            p.advance = capture_advance
            try:
                return simulate(graph, nodes, a, b, vals, kind, caps, damper)
            except p.SolveFailure as exc:
                by_floor = {l: max(float(mu[h]) for h, (_, _, _, q) in enumerate(hinges) if q == l)
                            for l in {q for _, _, _, q in hinges}}
                record = dict(case=case, amplitude=amp, factor=factor, failure=str(exc),
                              last_committed_time_s=t, committed_steps=count, retry=1,
                              base_hinge_peak_mu=by_floor.get(0), median_hinge_peak_mu=float(np.median(mu)),
                              floors=[dict(floor=l, peak_drift_rad=float(drift[l-1]), peak_mu=by_floor[l])
                                      for l in range(1, len(nodes)+1)])
                payload = (json.dumps(record, allow_nan=False, indent=2)+'\n').encode()
                # Preserve scientific failure classification in the log even if the disk gate denies the table.
                try:
                    p.inventory(len(payload))
                    with (p.ROOT/'F050_second_failure_peaks.json').open('xb') as f:
                        f.write(payload)
                except p.WriteStop as stop:
                    p.emit(stage='calibration_retry_failed', case=case, amplitude=amp, factor=factor,
                           calibration_retries=1, error=str(exc))
                    raise stop from exc
                p.emit(stage='calibration_failure_peaks_saved', file='F050_second_failure_peaks.json', **record)
                raise
            finally:
                p.advance = advance

        def reset():
            wipe()
            p.simulate = capture

        try:
            return retry(solve, reset, case, amp, factor)
        finally:
            p.simulate = simulate

    p.calibration_retry = capture_retry


def main():
    import production_wave as p
    if sys.argv[1:]:
        raise SystemExit('invalid arguments')
    install(p)
    try:
        p.pilot()
    except p.WriteStop as exc:
        p.emit(stage='write_stop', cause=str(exc))
        raise SystemExit(14)


if __name__ == '__main__':
    main()
