"""
Cost helpers for the experimental circuits, in the conventions of resources.py
(1 Toffoli = 7 T, full parallelism, DW = full depth x qubits) plus the
measurement-assisted T count ("T meas", Gidney AND + Jones Toffoli).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # qgmr1_code/
sys.path.insert(0, HERE)

from qiskit import QuantumCircuit

import resources as R
import xbuild as X
import algorithm7_a5gmr1_min as A7

# The four circuits reported in the paper (Section "Further improvements").
BASE = dict(clean=True, inplace=True, synth="kms", pipe=True, reuse=True)
EXPERIMENTS = {
    "E1 clean b15": dict(BASE, block=15, rot=(1, 2, 3)),
    "E2 clean b31": dict(BASE, block=31, rot=(1, 2, 3, 4)),
    "E3 counter b31": dict(BASE, clean=False, acc=True, block=31, rot=(1, 2, 3, 4, 5, 6, 7)),
    "E4 oracle_fresh+": dict(block=250, clean=False, fresh_clock=True, inplace=True,
                             synth="kms", pipe=True, rot=(1, 2, 3, 4, 5, 6, 7)),
}


def is_clean(cfg):
    """E3 is oracle-only: its counters stay dirty."""
    return cfg.get("clean", True) and not cfg.get("acc", False)


def wdepth(qc, upto=None):
    sub = QuantumCircuit(*qc.qregs)
    for ins in qc.data[:upto]:
        sub.append(ins)
    g = R.expand(sub)
    return R.weighted_depth(g, {"ccx": R.DEPTH_PER_TOF, "cx": 1, "x": 1})


def measure(name, cfg, phases=False):
    qc, st = X.build(R.KEY, R.FN, return_stats=True, **cfg)
    p = R.profile(name, qc)
    m = R.profile_measured(name, qc, A7.AND_C, A7.AND_E, A7.AND_OPEN)
    out = dict(name=name, tof=p['toffoli'], t=p['t'], tdep=p['t_depth'], dep=p['full_depth'],
               w=p['qubits'], dw=p['dw_cost'], tm=m['t'], tdm=m['t_depth'], st=st)
    if phases:
        a, b, c = st['phase_end']
        out['dload'] = wdepth(qc, a)
        out['dmix'] = wdepth(qc, b) - out['dload']
        out['dks'] = p['full_depth'] - out['dload'] - out['dmix']
    return out


def show(rows, phases=False):
    h = f"{'variant':34}{'Tof':>7}{'T(7T)':>9}{'Tdep':>7}{'depth':>8}{'W':>6}{'DW':>12}{'T meas':>9}"
    if phases:
        h += f"{'d.load':>8}{'d.mix':>8}{'d.ks':>8}"
    print(h)
    for r in rows:
        s = (f"{r['name']:34}{r['tof']:>7,}{r['t']:>9,}{r['tdep']:>7,}{r['dep']:>8,}{r['w']:>6}"
             f"{r['dw']:>12,}{r['tm']:>9,}")
        if phases:
            s += f"{r['dload']:>8,}{r['dmix']:>8,}{r['dks']:>8,}"
        print(s)
