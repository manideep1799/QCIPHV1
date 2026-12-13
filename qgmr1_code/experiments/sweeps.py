"""
Parameter sweeps behind the paper's "Further improvements" section, including
the ideas that did not help. Each sweep first checks the keystream and the
scratch of every variant on two random key/frame pairs ("FAIL" is prefixed to
the name otherwise), then prints its costs.

  python3 sweeps.py load     in-place loading: synthesis methods, with and without reuse
  python3 sweeps.py opts     reuse, pipelining, parallel output, rotation powers, counter
  python3 sweeps.py fan      fewer control copies than the depth-2 minimum
  python3 sweeps.py block    block size, clean and counter variants
  python3 sweeps.py shift    transvections for w = 0 instead of the folded clock
                             (first six rows: the repository's Algorithm 7, B = 1, 31, 250)
  python3 sweeps.py all      everything (several minutes)
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # qgmr1_code/
sys.path.insert(0, HERE)

import verify_experiments as V
from cost import BASE, measure, show

ROT = (1, 2, 3, 4, 5, 6, 7)

SWEEPS = {
    "load": [
        ("A7 clean_narrow (repo)", dict(block=1, clean=True)),
        ("  + inplace (gauss)", dict(block=1, clean=True, inplace=True)),
        ("  + inplace (pmh 3)", dict(block=1, clean=True, inplace=True, synth=3)),
        ("  + inplace (kms)", dict(block=1, clean=True, inplace=True, synth="kms")),
        ("A7 clean_balanced (repo)", dict(block=31, clean=True)),
        ("  + inplace (kms)", dict(block=31, clean=True, inplace=True, synth="kms")),
        ("  + inplace (kms) + reuse", dict(block=31, clean=True, inplace=True, reuse=True, synth="kms")),
        ("A7 oracle_fresh (repo)", dict(block=250, clean=False, fresh_clock=True)),
        ("  + inplace (kms)", dict(block=250, clean=False, fresh_clock=True, inplace=True, synth="kms")),
    ],
    "opts": [
        ("B1 inplace", dict(block=1, clean=True, inplace=True, synth="kms")),
        ("B1 inplace pipe", dict(block=1, clean=True, inplace=True, synth="kms", pipe=True)),
        ("B1 inplace pipe reuse", dict(BASE, block=1)),
        ("B1 inplace pipe reuse par_out", dict(BASE, block=1, par_out=True)),
        ("B31 inplace reuse", dict(block=31, clean=True, inplace=True, reuse=True, synth="kms")),
        ("B31 inplace reuse pipe", dict(BASE, block=31)),
        ("B31 ... rot 1-3", dict(BASE, block=31, rot=(1, 2, 3))),
        ("B31 ... rot 1-4", dict(BASE, block=31, rot=(1, 2, 3, 4))),
        ("acc31 inplace reuse pipe", dict(BASE, clean=False, acc=True, block=31)),
        ("acc31 ... rot 1-7", dict(BASE, clean=False, acc=True, block=31, rot=ROT)),
        ("oracle_fresh inplace pipe", dict(block=250, clean=False, fresh_clock=True, inplace=True,
                                           synth="kms", pipe=True)),
        ("oracle_fresh ... rot 1-7", dict(block=250, clean=False, fresh_clock=True, inplace=True,
                                          synth="kms", pipe=True, rot=ROT)),
    ],
    "fan": [(f"B1 fan={f}", dict(BASE, block=1, fan=f)) for f in (None, 6, 4, 2, 0)],
    "block": [(f"clean B={b} rot 1-7", dict(BASE, block=b, rot=ROT))
              for b in (1, 3, 7, 11, 15, 19, 23, 31, 63)]
             + [("clean B=15 rot 1-3", dict(BASE, block=15, rot=(1, 2, 3))),
                ("clean B=15 no rot", dict(BASE, block=15))]
             + [(f"counter B={b} rot 1-7", dict(BASE, clean=False, acc=True, block=b, rot=ROT))
                for b in (15, 31, 63, 125)],
    "shift": [(f"{lbl} B={b}", dict(block=b, clean=True, shift=sh))
              for b in (1, 31, 250)
              for lbl, sh in (("folded clock (A7)  ", "reversal"), ("transvections, w=0", "min"))]
             + [("E1 setup, folded clock", dict(BASE, block=15)),
                ("E1 setup, transvections w=0", dict(BASE, block=15, shift="min"))],
}


def run_sweep(name):
    random.seed(13)
    pairs = [(bytes(random.getrandbits(8) for _ in range(8)), random.getrandbits(19)) for _ in range(2)]
    rows = []
    for label, cfg in SWEEPS[name]:
        ok, dirty = V.check(cfg, pairs)
        rows.append(measure(("" if ok and not dirty else "FAIL ") + label, cfg, phases=True))
    print(f"== sweep: {name}")
    show(rows, phases=True)
    print()


def main(argv):
    which = argv[1] if len(argv) > 1 else "all"
    names = list(SWEEPS) if which == "all" else [which]
    for n in names:
        if n not in SWEEPS:
            print(__doc__)
            return 2
        run_sweep(n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
