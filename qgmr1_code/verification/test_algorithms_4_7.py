"""
verification/test_algorithms_4_7.py
==================================================

Verifies Algorithm 4 (oracle-only, no internal uncomputation) and every
Algorithm 7 configuration (minimum-Toffoli building blocks, chunked batched
mixing) against Algorithm 3 AND against the classical reference.

Uses the exact bit-level simulator of test_algorithms_5_6.py: every gate maps
a basis state to a basis state, so a circuit can be walked gate by gate.

Tests
  1  Alg.4 keystream == Alg.3 and == classical reference
  2  Alg.7, every preset: keystream == Alg.3 and == classical reference
  3  Alg.7 clean presets (and shift="min"): every scratch qubit back to |0>
  4  Alg.7 Gidney AND pairs valid, open ANDs hit |0>, tag sets disjoint
  5  Alg.7 controlled M^(2^w) uses exactly rank(M^(2^w) XOR I) = L Toffolis
     and equals repeated clocking for every count 0..255, both shift forms
  6  Alg.7 round-based carry-save popcount exact (1..32 and 250 bits)
  7  Alg.7 phase stats add up to the Toffoli-class gates actually emitted

Run a subset with:  python test_algorithms_4_7.py 2 3
"""

import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "classical_ref"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "classical_ref", "a5_gmr1"))

from qiskit import QuantumCircuit, QuantumRegister

import algorithm1_a5gmr1 as A1
import algorithm3_a5gmr1_opt as A3
import algorithm4_a5gmr1_dagger as A4
import algorithm5_a5gmr1_par as A5
import algorithm7_a5gmr1_min as A7
import gf2_transvect as GT
from a5_gmr1.cipher import A5GMR1
from test_algorithms_5_6 import compile_circuit, apply_gate, sim, run, keystream

FAILURES = []

# scratch registers that a CLEAN Algorithm 7 circuit must return to |0>
SCRATCH = ("ck", "fo", "ckb", "tr")


def check(name, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    print("  " + tag + "  " + name + ("   " + detail if detail else ""))
    if not ok:
        FAILURES.append(name)


def classical_keystream(K, FN):
    c = A5GMR1(key=K, frame_number=FN)
    c.initialize()
    return "".join(str(b) for b in c.generate_keystream(A1.kslen))


def dirty_scratch(qc, st):
    bad = []
    for reg in qc.qregs:
        if reg.name in SCRATCH:
            o = qc.find_bit(reg[0]).index
            if any(st[o:o + reg.size]):
                bad.append(reg.name)
    return bad


# configurations exercised by tests 2-4: every preset, plus the "min" shift
# form and two block sizes that do not divide 250
CONFIGS = [(name, dict(cfg)) for name, cfg in A7.PRESETS.items()] + [
    ("min_shift_b31", dict(block=31, clean=True, shift="min", fresh_clock=False)),
    ("clean_b7", dict(block=7, clean=True, shift="reversal", fresh_clock=False)),
    ("clean_b63", dict(block=63, clean=True, shift="reversal", fresh_clock=False)),
]


# --- 1 ----------------------------------------------------------------------
def t1_alg4(pairs):
    ok = True
    for K, FN in pairs:
        ks = keystream(A4.build(K, FN))
        ok = ok and ks == keystream(A3.build(K, FN)) == classical_keystream(K, FN)
    check("Alg.4 keystream == Alg.3 == classical reference (%d pairs)" % len(pairs), ok)


# --- 2 + 3 --------------------------------------------------------------------
def t2_t3_alg7(pairs):
    ok_ks, ok_clean = True, True
    bad = []
    for K, FN in pairs:
        ref = classical_keystream(K, FN)
        ok_ks = ok_ks and keystream(A3.build(K, FN)) == ref
        for name, cfg in CONFIGS:
            qc = A7.build(K, FN, **cfg)
            st = run(qc)
            o = qc.find_bit(A1.y[0]).index
            ks = "".join(str(st[o + i]) for i in range(A1.kslen))
            if ks != ref:
                ok_ks = False
                bad.append(name)
            if cfg["clean"] and dirty_scratch(qc, st):
                ok_clean = False
                bad.append(name + " (dirty)")
    check("Alg.7 keystream == Alg.3 == classical, %d configurations x %d pairs"
          % (len(CONFIGS), len(pairs)), ok_ks, ", ".join(sorted(set(bad))))
    check("Alg.7 clean configurations leave ck, fo, ckb, tr at |0>", ok_clean)


# --- 4 ----------------------------------------------------------------------
def t4_and_tags(pairs):
    """Same conditions as test 4/11 of test_algorithms_5_6.py, on Algorithm 7:
    a paired AND compute writes into |0>; its erase sees the same controls with
    the same values and a target holding exactly their AND, and leaves |0>;
    an open AND writes into |0>; every tagged gate is a Toffoli."""
    ok = True
    counts = {}
    for name, cfg in CONFIGS:
        for K, FN in pairs:
            qc = A7.build(K, FN, **cfg)
            comp, era, opn = set(A7.AND_C), set(A7.AND_E), set(A7.AND_OPEN)
            if (comp & era) or (comp & opn) or (era & opn) or len(comp) != len(era):
                ok = False
            counts[name] = (len(comp), len(opn))
            st = [0] * qc.num_qubits
            live = {}
            for gi, (nm, q) in enumerate(compile_circuit(qc)):
                if gi in comp or gi in era or gi in opn:
                    if nm != "ccx":
                        ok = False
                    elif gi in opn or gi in comp:
                        if st[q[2]] != 0:
                            ok = False
                        if gi in comp:
                            live[q[2]] = (q[0], q[1], st[q[0]], st[q[1]])
                    else:
                        c0, c1, v0, v1 = live.pop(q[2], (None, None, None, None))
                        if (c0, c1) != (q[0], q[1]) or (v0, v1) != (st[q[0]], st[q[1]]):
                            ok = False
                        if st[q[2]] != (st[q[0]] & st[q[1]]):
                            ok = False
                apply_gate(st, nm, q)
                if gi in era and st[q[2]] != 0:
                    ok = False
            if live:
                ok = False
    check("Alg.7 AND pairs valid, open ANDs hit |0>, tag sets disjoint "
          "(%d configurations x %d pairs)" % (len(CONFIGS), len(pairs)), ok)
    print("        info: (AND pairs, open ANDs) per configuration: %s" % counts)


# --- 5 ----------------------------------------------------------------------
def t5_controlled_powers():
    """Every controlled power Algorithm 7 can emit, in both shift forms, for
    every count n = 0..255 composed from them, against plain repeated
    clocking; and the Toffoli count equals rank(M^(2^w) XOR I) = L."""
    random.seed(5)
    ok_val, ok_cnt = True, True
    for shift in ("reversal", "min"):
        for k in (0, 1, 2):
            n = A5.L[k]
            off = A1.keylen % n
            A5.off = [0, 0, 0, 0]
            A5.off[k] = off
            ctl = QuantumRegister(8, "c")
            cps = QuantumRegister(n // 2 - 1, "p")
            qc = QuantumCircuit(A5.R[k], ctl, cps)
            saved = A5.cps_for
            A5.cps_for = lambda kk, cps=cps: list(cps)
            try:
                for w in range(8):
                    before = sum(1 for ins in qc.data if ins.operation.name in ("ccx", "cswap"))
                    used = A7.controlled_power(qc, k, off, w, ctl[w], shift)
                    after = sum(1 for ins in qc.data if ins.operation.name in ("ccx", "cswap"))
                    rank = GT.rank_minus_identity(A7.barrel_matrix(k, off, w), n)
                    ok_cnt = ok_cnt and used == after - before == rank == n
            finally:
                A5.cps_for = saved
            gates = compile_circuit(qc)
            for cnt in range(256):
                x = [random.randint(0, 1) for _ in range(n)]
                cbits = [(cnt >> w) & 1 for w in range(8)]
                got = sim(gates, x + cbits + [0] * (n // 2 - 1))
                want = list(x)
                for _ in range(cnt):
                    want = A7.step_phys(want, k, off)
                ok_val = ok_val and got[:n] == want and got[n:n + 8] == cbits
                ok_val = ok_val and not any(got[n + 8:])
    A5.off = [0, 0, 0, 0]
    check("Alg.7 controlled powers == repeated clocking, every count 0..255, "
          "both shift forms", ok_val)
    check("Alg.7 every controlled M^(2^w) uses exactly rank(M^(2^w)+I) = L Toffolis", ok_cnt)


# --- 6 ----------------------------------------------------------------------
def t6_popcount_rounds():
    random.seed(6)
    ok = True
    cases = 0
    for nb in list(range(1, 33)) + [A1.mixrounds]:
        _ops, ncar, _out = A7.tree_plan_rounds(nb)
        breg = QuantumRegister(nb, "b")
        areg = QuantumRegister(max(ncar, 1), "a")
        qc = QuantumCircuit(breg, areg)
        rec = A7.Rec()
        out = A7.popcount_rec(rec, list(breg), list(areg))
        A7.emit(qc, rec, True, "open")
        ok = ok and sum(1 for op in rec.ops if op[0] == "ccx") == ncar
        pos = {q: i for i, q in enumerate(qc.qubits)}
        gates = compile_circuit(qc)
        if nb <= 10:
            pats = [[(v >> i) & 1 for i in range(nb)] for v in range(2 ** nb)]
        else:
            pats = [[0] * nb, [1] * nb]
            pats += [[random.randint(0, 1) for _i in range(nb)] for _j in range(100)]
        for bits in pats:
            st = sim(gates, bits + [0] * len(areg))
            val = sum(st[pos[q]] << w for w, q in out.items() if q is not None)
            ok = ok and val == sum(bits)
            cases += 1
    check("Alg.7 round-based popcount exact, n - H(n) Toffolis "
          "(%d patterns, 1..32 and 250 bits)" % cases, ok)


# --- 7 ----------------------------------------------------------------------
def t7_stats(pairs):
    ok = True
    K, FN = pairs[0]
    for name, cfg in CONFIGS:
        qc, st = A7.build(K, FN, return_stats=True, **cfg)
        tof = sum(1 for ins in qc.data if ins.operation.name in ("ccx", "cswap"))
        parts = st["clock"] + st["tree"] + st["barrel"] + st["keystream"]
        ok = ok and parts == tof and st["width"] == qc.num_qubits
    check("Alg.7 phase stats (clock+tree+barrel+keystream) == Toffoli-class gates emitted", ok)


if __name__ == "__main__":
    random.seed(20261210)
    PAIRS = [
        (bytes([0x01, 0x23, 0x45, 0x67, 0x89, 0xAB, 0xCD, 0xEF]), 42),
        (bytes([0x00] * 8), 0),
        (bytes([0xFF] * 8), 0x7FFFF),
    ] + [(bytes(random.getrandbits(8) for _ in range(8)), random.getrandbits(19))
         for _ in range(3)]

    tests = {
        1: lambda: t1_alg4(PAIRS),
        2: lambda: t2_t3_alg7(PAIRS),
        3: lambda: None,                    # reported together with test 2
        4: lambda: t4_and_tags(PAIRS[:2]),
        5: t5_controlled_powers,
        6: t6_popcount_rounds,
        7: lambda: t7_stats(PAIRS),
    }
    sel = [int(v) for v in sys.argv[1:]] or sorted(tests)

    print("")
    print("Algorithm 4 / Algorithm 7 verification  "
          "(rho=%d, %d mixing rounds, %d key/frame pairs)  tests %s"
          % (A1.kslen, A1.mixrounds, len(PAIRS), sel))
    print("")
    for i in sel:
        tests[i]()

    print("")
    if FAILURES:
        print("  *** %d FAILURE(S): %s" % (len(FAILURES), FAILURES))
        sys.exit(1)
    print("  ALL TESTS PASS")
