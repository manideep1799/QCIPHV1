"""
Sampled verification of the experimental circuits.

For each configuration and each (key, frame) pair:
  * the keystream read from the circuit equals the classical reference;
  * scratch that is claimed clean (ckb, tr, fo, pad) is back at |0>;
and for the four paper circuits E1-E4 additionally:
  * every Gidney AND is valid: computes hit a |0> target, each erase meets the
    same controls with the same values and a target holding exactly their AND,
    open ANDs hit a |0> target, and the three tag sets are disjoint.

Sampling, not proof: 10 pairs for E1-E4, 6 pairs for the other configurations.

Run:  python3 verify_experiments.py      (about a minute)
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(HERE)
ROOT = os.path.dirname(CODE)
for p in (os.path.join(ROOT, "classical_ref", "a5_gmr1"), os.path.join(ROOT, "classical_ref"),
          os.path.join(CODE, "verification"), CODE, HERE):
    sys.path.insert(0, p)

import xbuild as X
import algorithm1_a5gmr1 as A1
import algorithm7_a5gmr1_min as A7
from a5_gmr1.cipher import A5GMR1
from test_algorithms_5_6 import run, compile_circuit, apply_gate
from cost import EXPERIMENTS, is_clean

CLEAN_REGS = ("ckb", "tr", "fo", "pad")


def ref(K, FN):
    c = A5GMR1(key=K, frame_number=FN)
    c.initialize()
    return "".join(map(str, c.generate_keystream(A1.kslen)))


def check(cfg, pairs):
    """(keystream matches on every pair, set of dirty registers claimed clean)."""
    ok, dirty = True, set()
    for K, FN in pairs:
        qc = X.build(K, FN, **cfg)
        st = run(qc)
        pos = {b: i for i, b in enumerate(qc.qubits)}
        ks = "".join(str(st[pos[q]]) for q in qc.metadata["ybits"])
        ok &= ks == ref(K, FN)
        if cfg.get("clean", True) or cfg.get("acc"):
            ybits = set(qc.metadata["ybits"])
            for r in qc.qregs:
                if r.name in CLEAN_REGS:
                    for b in r:
                        if b not in ybits and st[pos[b]]:
                            dirty.add(r.name)
    return ok, dirty


def and_pairs_valid(cfg, pairs):
    ok = True
    for K, FN in pairs:
        qc = X.build(K, FN, **cfg)
        comp, era, opn = set(A7.AND_C), set(A7.AND_E), set(A7.AND_OPEN)
        ok &= not (comp & era or comp & opn or era & opn) and len(comp) == len(era)
        st = [0] * qc.num_qubits
        live = {}
        for gi, (nm, q) in enumerate(compile_circuit(qc)):
            if gi in comp or gi in era or gi in opn:
                if nm != "ccx":
                    ok = False
                elif gi in opn or gi in comp:
                    ok &= st[q[2]] == 0
                    if gi in comp:
                        live[q[2]] = (q[0], q[1], st[q[0]], st[q[1]])
                else:
                    c0, c1, v0, v1 = live.pop(q[2], (None,) * 4)
                    ok &= (c0, c1) == (q[0], q[1]) and (v0, v1) == (st[q[0]], st[q[1]])
                    ok &= st[q[2]] == (st[q[0]] & st[q[1]])
            apply_gate(st, nm, q)
            if gi in era:
                ok &= st[q[2]] == 0
        ok &= not live
    return ok


def main():
    random.seed(2026)
    pairs = [(bytes([1, 0x23, 0x45, 0x67, 0x89, 0xab, 0xcd, 0xef]), 42), (bytes(8), 0),
             (bytes([255] * 8), 0x7FFFF), (bytes([0xDE, 0xAD, 0xBE, 0xEF, 0xCA, 0xFE, 0xBA, 0xBE]), 12345)] + \
            [(bytes(random.getrandbits(8) for _ in range(8)), random.getrandbits(19)) for _ in range(6)]
    allok = True

    print("Paper circuits E1-E4 (10 key/frame pairs each)")
    for name, cfg in EXPERIMENTS.items():
        ok, dirty = check(cfg, pairs)
        and_ok = and_pairs_valid(cfg, pairs[:2])
        res = ok and not dirty and and_ok
        allok &= res
        print(f"  {'PASS' if res else 'FAIL'}  {name:18} keystream == classical: {ok}   "
              f"scratch clean: {not dirty}   Gidney AND pairs valid: {and_ok}"
              + ("" if is_clean(cfg) else "   (oracle-only)"))

    print("Other switch combinations (6 pairs each)")
    other = [
        dict(block=1, clean=True),
        dict(block=1, clean=True, inplace=True),
        dict(block=31, clean=True, inplace=True, reuse=True),
        dict(block=31, clean=True, inplace=True, reuse=True, synth=3),
        dict(block=15, clean=True, inplace=True, reuse=True),
        dict(block=31, clean=False, acc=True, inplace=True, reuse=True),
        dict(block=31, clean=True, inplace=True, reuse=True, rot=(1, 2, 3)),
        dict(block=1, clean=True, inplace=True, fan=3),
        dict(block=1, clean=True, inplace=True, fan=0),
        dict(block=1, clean=True, inplace=True, synth="kms", pipe=True, reuse=True, par_out=True),
        dict(block=250, clean=False, inplace=True, fresh_clock=True),
        dict(block=31, clean=False, acc=True, inplace=True, reuse=True, rot=(1, 2, 3, 4)),
    ]
    for cfg in other:
        ok, dirty = check(cfg, pairs[:6])
        res = ok and not dirty
        allok &= res
        print(f"  {'PASS' if res else 'FAIL'}  {cfg}" + (f"  dirty: {sorted(dirty)}" if dirty else ""))

    print()
    print("ALL PASS" if allok else "SOME CHECKS FAILED")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
