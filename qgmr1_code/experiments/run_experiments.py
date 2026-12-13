"""
Costs of the experimental circuits E1-E4 (paper, "Further improvements").

Prints, for each circuit: Toffoli, T, T-depth, depth, qubits, DW, the
measurement-assisted T count, and the depth of each phase (loading, mixing,
keystream); then the Grover cost with pi/4 * 2^32 iterations and with the dead
key bit removed (pi/4 * 2^31.5).

Run:  python3 run_experiments.py      (about a minute)
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # qgmr1_code/
sys.path.insert(0, HERE)

import resources as R
import xbuild as X
from cost import EXPERIMENTS, BASE, measure, show


def grover_line(name, cfg):
    qc = X.build(R.KEY, R.FN, **cfg)
    p = R.profile(name, qc)
    o = R.oracle(p)
    og, od, ow = o["clifford"] + o["t"], o["full_depth"], o["qubits"]
    lg = math.log2
    out = f"  {name:20}"
    for bits in (64, 63):
        it = math.pi / 4 * 2 ** (bits / 2)
        out += f"{lg(it * o['t']):8.2f}{lg(it * og):8.2f}{lg(it * od):8.2f}{lg(it * od * ow):8.2f}"
        out += f"{lg((math.pi / 4) ** 2 * 2 ** bits * og * od):9.2f}   "
    return out


def main():
    rows = [measure(n, c, phases=True) for n, c in EXPERIMENTS.items()]
    rows.append(measure("in-place only, B=1", dict(block=1, clean=True, inplace=True, synth="kms"),
                        phases=True))
    rows.append(measure("in-place+reuse+pipe, B=1", dict(BASE, block=1), phases=True))
    print("Cost of ENC (1 Toffoli = 7 T; T meas = Gidney AND + Jones Toffoli)")
    show(rows, phases=True)
    print()
    print("Grover, log2 of: T, G, D, DW, G_MD x MAXDEPTH     (left: 2^64 keys, right: 63 live bits)")
    for n, c in EXPERIMENTS.items():
        print(grover_line(n, c))


if __name__ == "__main__":
    main()
