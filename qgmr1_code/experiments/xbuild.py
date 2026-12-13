"""
Experimental builder: Algorithm 7 with switchable optimisations.

These are the circuits of the paper's "Further improvements" section. They are
PRELIMINARY: verified by sampling (verify_experiments.py), not exhaustively.

  inplace    key loaded IN PLACE into the register qubits: no key register, no
             history qubits. Uses the dead key bit (loading position 63 never
             reaches the keystream), so the key occupies 63 register qubits.
  synth      CNOT synthesis for in-place loading: "gauss" (Gauss-Jordan),
             "kms" (Kutin-Moulton-Smithline, depth 5n) or an int (PMH section size)
  reuse      keystream bits y and the keystream clock bits ck written into
             mixing scratch (ckb, tr), which is |0> again after clean mixing
  acc        block counts added into an 8-bit counter per register, ONE barrel
             at the end (oracle-only: the 24 counter qubits stay dirty)
  rot        controlled M^(2^w) for w in rot as controlled rotation by 2^w (two
             reversal layers) + controlled correction (transvections): more
             Toffolis, much less depth
  pipe       clock bits of round t+1 computed while round t shifts
  par_out    the three output majorities in parallel (two temporaries)
  fan        control COPIES per register for the reversal shift, in addition to
             the control qubit itself (None = L//2 - 1, the minimum for depth 2,
             as in Algorithm 5)

Run from anywhere; paths are resolved relative to this file.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # qgmr1_code/
sys.path.insert(0, HERE)

from qiskit import QuantumCircuit, QuantumRegister

import algorithm1_a5gmr1 as A1
import algorithm5_a5gmr1_par as A5
import algorithm7_a5gmr1_min as A7
import gf2_transvect as GT
from gf2_synth import synth_cnots, mat_mul
from algorithm1_a5gmr1 import keylen, mixrounds, kslen, framebits
import loadmap as LM

L, T, P = A5.L, A5.T, A5.P
NB = 8

# ---------------------------------------------------------------------------
# in-place key loading
# ---------------------------------------------------------------------------
_PLAN = {}


def _gf2_inv_cols(rows, n):
    """rows: list of n bitmasks (row i of an n x n matrix over GF(2)). Returns
    the inverse as a list of row bitmasks, or None if singular."""
    M = [(rows[i], 1 << i) for i in range(n)]
    for c in range(n):
        p = next((i for i in range(c, n) if (M[i][0] >> c) & 1), None)
        if p is None:
            return None
        M[c], M[p] = M[p], M[c]
        for i in range(n):
            if i != c and (M[i][0] >> c) & 1:
                M[i] = (M[i][0] ^ M[c][0], M[i][1] ^ M[c][1])
    return [M[i][1] for i in range(n)]


def inplace_plan(synth="gauss"):
    """Which register qubit holds which key bit before loading, and the CNOT
    program that turns that into the exact post-loading state."""
    if synth in _PLAN:
        return _PLAN[synth]
    qc, off = LM.loading_circuit(forced=True)
    idx, mask, const = LM.symbolic(qc)
    regs = [A1.r1, A1.r2, A1.r3, A1.r4]
    phys = [(k, p) for k in range(4) for p in range(L[k])]
    form = {kp: mask[idx[regs[kp[0]][kp[1]]]] for kp in phys}
    cst = {kp: const[idx[regs[kp[0]][kp[1]]]] for kp in phys}
    forced = [(k, (0 - off[k]) % L[k]) for k in range(4)]
    live_bits = [j for j in range(64) if any((form[kp] >> j) & 1 for kp in phys)]
    assert len(live_bits) == 63, live_bits
    # compress masks to the 63 live key bits
    pos = {j: i for i, j in enumerate(live_bits)}

    def comp(m):
        return sum(1 << pos[j] for j in live_bits if (m >> j) & 1)

    nonforced = [kp for kp in phys if kp not in forced]
    # greedy pivots: lightest forms first, keep if independent
    order = sorted(nonforced, key=lambda kp: bin(form[kp]).count('1'))
    basis, piv = [], []
    for kp in order:
        v = comp(form[kp])
        w = v
        for b in basis:
            w = min(w, w ^ b)
        if w:
            basis.append(w)
            piv.append(kp)
        if len(piv) == 63:
            break
    assert len(piv) == 63
    # assign key bit -> pivot qubit to make A_P close to the identity:
    # match each pivot to a key bit in its form (bipartite matching)
    rows = [comp(form[kp]) for kp in piv]
    match = {}            # key-bit index (compressed) -> pivot row index

    def try_assign(r, seen):
        for j in range(63):
            if (rows[r] >> j) & 1 and j not in seen:
                seen.add(j)
                if j not in match or try_assign(match[j], seen):
                    match[j] = r
                    return True
        return False
    for r in sorted(range(63), key=lambda r: bin(rows[r]).count('1')):
        assert try_assign(r, set())
    slot_of_bit = {j: match[j] for j in range(63)}        # compressed bit -> pivot idx
    # matrix A_P in "slot" coordinates: column s = key bit held by pivot s
    bit_of_slot = {s: j for j, s in slot_of_bit.items()}
    AP = []
    for r in range(63):
        AP.append(sum(1 << s for s in range(63) if (rows[r] >> bit_of_slot[s]) & 1))
    if synth == "gauss":
        ops = synth_cnots(AP, 63)                     # (control, target) slot indices
    elif synth == "kms":
        from qiskit.synthesis import synth_cnot_depth_line_kms
        import numpy as np
        mat = np.array([[(AP[i] >> j) & 1 for j in range(63)] for i in range(63)], dtype=bool)
        circ = synth_cnot_depth_line_kms(mat)
        ops = [(circ.find_bit(i.qubits[0]).index, circ.find_bit(i.qubits[1]).index)
               for i in circ.data]
    else:
        from qiskit.synthesis import synth_cnot_count_full_pmh
        import numpy as np
        mat = np.array([[(AP[i] >> j) & 1 for j in range(63)] for i in range(63)], dtype=bool)
        circ = synth_cnot_count_full_pmh(mat, section_size=synth)
        ops = [(circ.find_bit(i.qubits[0]).index, circ.find_bit(i.qubits[1]).index)
               for i in circ.data]
    # check: slots holding K -> A_P K
    for s in range(63):
        x = 1 << s
        for c, t in ops:
            if (x >> c) & 1:
                x ^= 1 << t
        col = sum(((AP[r] >> s) & 1) << r for r in range(63))
        assert x == col, "in-place synthesis wrong"
    # non-pivot, non-forced qubits: XOR of pivot qubits
    APinv = _gf2_inv_cols(AP, 63)
    extra = []
    for kp in nonforced:
        if kp in piv:
            continue
        v = comp(form[kp])     # over key bits
        # v as combination of pivot rows: find c with c^T A_P' = v' in slot coords
        vs = sum(1 << s for s in range(63) if (v >> bit_of_slot[s]) & 1)
        # c^T AP = vs  ->  c^T = vs^T AP^-1
        c = 0
        for r in range(63):
            if (vs >> r) & 1:
                c ^= APinv[r]
        # verify
        chk = 0
        for r in range(63):
            if (c >> r) & 1:
                chk ^= AP[r]
        assert chk == vs
        extra.append((kp, [piv[r] for r in range(63) if (c >> r) & 1]))
    plan = dict(off=off, piv=piv, ops=ops, extra=extra, forced=forced, cst=cst,
                live_bits=live_bits, slot_of_bit={live_bits[j]: piv[s] for j, s in slot_of_bit.items()})
    _PLAN[synth] = plan
    return plan


def inplace_load(qc, k_bytes, fn, synth="gauss", log_depth_extra=True):
    """Emit: key bits onto their slot qubits (test harness), frame bits, the
    in-place CNOT program, the 14 derived qubits, forced bits. Sets A5.off."""
    plan = inplace_plan(synth)
    R = A5.R
    q = lambda kp: R[kp[0]][kp[1]]
    kbits = [(b >> (7 - p)) & 1 for b in k_bytes for p in range(8)]
    for j, kp in plan['slot_of_bit'].items():          # key qubit j (register order)
        if kbits[j]:
            qc.x(q(kp))
    for i in framebits(fn):
        j = 8 * ((i // 8) ^ 1) + (i % 8)               # kq(i) = key[j]
        if j in plan['slot_of_bit']:
            qc.x(q(plan['slot_of_bit'][j]))
    piv = plan['piv']
    for c, t in plan['ops']:
        qc.cx(q(piv[c]), q(piv[t]))
    for kp, srcs in plan['extra']:
        if log_depth_extra:
            for s in srcs:
                qc.cx(q(s), q(kp))
        else:
            for s in srcs:
                qc.cx(q(s), q(kp))
    for kp in plan['forced']:
        qc.x(q(kp))
    # constants of non-forced qubits (none expected)
    assert all(plan['cst'][kp] == 0 for kp in plan['cst'] if kp not in plan['forced'])
    A5.off = list(plan['off'])


def standard_load(qc, k_bytes, fn):
    A5.loadkey(qc, k_bytes)
    for i in framebits(fn):
        qc.x(A1.kq(i))
    for i in range(keylen):
        for k in (0, 1, 2, 3):
            A5.f(qc, k)
        for k in (0, 1, 2, 3):
            qc.cx(A1.kq(i), A5.q(k, 0))
    for k in (0, 1, 2, 3):
        qc.cx(A5.q(k, 0), A1.hs[k])
        qc.cx(A1.hs[k], A5.q(k, 0))
        qc.x(A5.q(k, 0))


# ---------------------------------------------------------------------------
# adder for the counter variant
# ---------------------------------------------------------------------------
def add_inplace(qc, a, b, c0):
    """Cuccaro ripple-carry, b := a + b mod 2^n; a and c0 restored. 2(n-1) Toffolis."""
    n = len(b)

    def MAJ(c, bb, aa):
        qc.cx(aa, bb); qc.cx(aa, c); qc.ccx(c, bb, aa)

    def UMA(c, bb, aa):
        qc.ccx(c, bb, aa); qc.cx(aa, c); qc.cx(c, bb)
    MAJ(c0, b[0], a[0])
    for i in range(1, n - 1):
        MAJ(a[i - 1], b[i], a[i])
    qc.cx(a[n - 1], b[n - 1]); qc.cx(a[n - 2], b[n - 1])
    for i in range(n - 2, 0, -1):
        UMA(a[i - 1], b[i], a[i])
    UMA(c0, b[0], a[0])


# ---------------------------------------------------------------------------
# rotation-decomposed controlled power
# ---------------------------------------------------------------------------
def rot_matrix(n, s):
    """physical right-rotation by s: new[p] = old[p - s]"""
    return [1 << ((i - s) % n) for i in range(n)]


def controlled_rotation(qc, k, s, ctl, cps):
    """ctl ? rotate R_k right by s : nothing -- three-reversal identity
    rot(s) = rev(0..n-1) then rev(0..s-1), rev(s..n-1); 2 Fredkin layers."""
    n = L[k]
    R = A5.R[k]
    A5.fanout(qc, ctl, cps)
    hold = [ctl] + list(cps)                   # every qubit holding the control
    pairs1 = [(i, n - 1 - i) for i in range(n // 2)]
    pairs2 = [(i, s - 1 - i) for i in range(s // 2)] + \
             [(s + i, n - 1 - i) for i in range((n - s) // 2)]
    for layer in (pairs1, pairs2):
        for j, (a, b) in enumerate(layer):
            qc.cswap(hold[j % len(hold)], R[a], R[b])
    A5.unfanout(qc, ctl, cps)
    return len(pairs1) + len(pairs2)


def controlled_power_rot(qc, k, off, w, ctl, cps):
    n = L[k]
    s = (1 << w) % n
    Mw = A7.barrel_matrix(k, off, w)
    Rs = rot_matrix(n, s)
    # Mw = Rs . G  (apply G first, then Rs)  ->  G = Rs^-1 Mw
    Rinv = rot_matrix(n, (-s) % n)
    G = mat_mul(Rinv, Mw, n)
    tof = GT.controlled_linear(qc, G, A5.R[k], ctl, n) if any(G[i] != (1 << i) for i in range(n)) else 0
    tof += controlled_rotation(qc, k, s, ctl, cps)
    return tof


def cf_fold_m(qc, k, ctl, cps):
    """A7.cf_fold with any number of control copies (none: ctl alone)."""
    n = L[k]
    a, b, c = (A5.q(k, i) for i in T[k])
    top = A5.q(k, n - 1)
    qc.cx(b, a); qc.cx(c, a)
    qc.ccx(ctl, a, top)
    qc.cx(c, a); qc.cx(b, a)
    A5.fanout(qc, ctl, cps)
    hold = [ctl] + list(cps)
    for i in range(n // 2):
        qc.cswap(hold[i % len(hold)], A5.R[k][i], A5.R[k][n - 1 - i])
    for i in range((n - 1) // 2):
        qc.cswap(hold[i % len(hold)], A5.R[k][1 + i], A5.R[k][n - 1 - i])
    A5.unfanout(qc, ctl, cps)
    return n


def clock_rec(c, ahead):
    """Rec computing round (now+ahead)'s three clock bits into c, loaded by
    CNOTs from R4's CURRENT physical qubits."""
    rec = A7.Rec()
    A7.clock_bits_loaded(rec, c, A7.r4_forms(ahead + 1)[ahead])
    return rec


def output_par(qc, trg, tmp):
    """y ^= XOR_j (MAJ_j ^ x_j) with the three majorities in parallel:
    MAJ_0 straight into trg (open AND), MAJ_1, MAJ_2 into |0> temps
    (paired Gidney ANDs), XORed in, then erased. Same T in the measured
    convention, 2 more Toffolis in the 7-T one, one fewer Toffoli layer."""
    tg = [trg, tmp[0], tmp[1]]
    for j in (0, 1, 2):
        a = A5.q(j, A7.M_OUT[j][0]); b = A5.q(j, A7.M_OUT[j][1]); c = A5.q(j, A7.M_OUT[j][2])
        qc.cx(a, b); qc.cx(a, c)
        (A7.AND_OPEN if j == 0 else A7.AND_C).append(len(qc.data))
        qc.ccx(b, c, tg[j])
        qc.cx(a, c); qc.cx(a, b)
        qc.cx(a, tg[j])
        qc.cx(A5.q(j, A7.X_OUT[j]), tg[j])
    for j in (1, 2):
        qc.cx(tg[j], trg)
    for j in (1, 2):
        a = A5.q(j, A7.M_OUT[j][0]); b = A5.q(j, A7.M_OUT[j][1]); c = A5.q(j, A7.M_OUT[j][2])
        qc.cx(A5.q(j, A7.X_OUT[j]), tg[j])
        qc.cx(a, tg[j])
        qc.cx(a, b); qc.cx(a, c)
        A7.AND_E.append(len(qc.data))
        qc.ccx(b, c, tg[j])
        qc.cx(a, c); qc.cx(a, b)


def pipeline_rounds(qc, nrounds, bufs, power, outs=None, tmp=None, fresh=False):
    """nrounds cycles of: conditional clock of R1..R3, optional output bit,
    R4 step. Clock bits of round t+1 are computed into the other buffer while
    round t shifts. fresh: bufs is a list of nrounds 3-qubit sets, never erased."""
    tags = "open" if fresh else "pair"
    buf = (lambda t: bufs[t]) if fresh else (lambda t: bufs[t % 2])
    A7.emit(qc, clock_rec(buf(0), 0), True, tags)
    for t in range(nrounds):
        if t + 1 < nrounds:
            A7.emit(qc, clock_rec(buf(t + 1), 1), True, tags)
        for k in range(3):
            power(k, 0, buf(t)[k])
        if outs is not None:
            if tmp is not None:
                output_par(qc, outs[t], tmp)
            else:
                A7.output_bit(qc, outs[t])
        if not fresh:
            A7.emit(qc, clock_rec(buf(t), 0), False, "pair")
        A5.f(qc, 3)


# ---------------------------------------------------------------------------
# builder
# ---------------------------------------------------------------------------
def build(k_bytes, fn, block=31, clean=True, shift="reversal", fresh_clock=False,
          inplace=False, reuse=False, acc=False, rot=(), fan=None, synth="gauss",
          pipe=False, par_out=False, return_stats=False):
    assert shift in ("reversal", "min")
    assert clean or block >= mixrounds or acc
    A5.off = [0, 0, 0, 0]
    A7.AND_C, A7.AND_E, A7.AND_OPEN = [], [], []

    nblk = min(block, mixrounds)
    _ops, ncar, _out = A7.tree_plan_rounds(nblk)
    CK = QuantumRegister(3 * nblk + (3 if (pipe and nblk == 1) else 0), "ckb")
    TR = QuantumRegister(max(3 * ncar, 1), "tr")
    regs = [A1.r1, A1.r2, A1.r3, A1.r4]
    if not inplace:
        regs += [A1.key, A1.hs]
    scratch_free = list(CK) + list(TR)          # |0> after clean mixing / counting
    need_y = kslen + (0 if fresh_clock else (6 if pipe else 3)) + (2 if par_out else 0)
    if reuse:
        assert clean or acc
        nextra = max(0, need_y - len(scratch_free))
    else:
        nextra = need_y
    EXTRA = QuantumRegister(nextra, "yx") if nextra else None
    pool = (scratch_free if reuse else []) + (list(EXTRA) if EXTRA else [])
    ybits = pool[:kslen]
    rest = pool[kslen:]
    ck_ks = rest[:3] if not fresh_clock else None
    ck_ks2 = rest[3:6] if (pipe and not fresh_clock) else None
    tmp_out = rest[(6 if pipe else 3) if not fresh_clock else 0:][:2] if par_out else None

    fanm = [L[k] // 2 - 1 if fan is None else min(fan, L[k] // 2 - 1) for k in range(3)]
    FO = QuantumRegister(sum(fanm), "fo") if (shift == "reversal" or rot) and sum(fanm) else None
    cps = []
    o = 0
    for k in range(3):
        cps.append([FO[o + i] for i in range(fanm[k])] if FO else [])
        o += fanm[k]
    if FO:
        regs.append(FO)
    if fresh_clock:
        CKK = QuantumRegister(3 * kslen, "ckk")
        regs.append(CKK)
    regs += [CK, TR]
    if EXTRA:
        regs.append(EXTRA)
    if acc:
        ACC = QuantumRegister(3 * NB, "acc")
        regs.append(ACC)
        padq = list(FO)[:NB + 1] if FO and len(FO) >= NB + 1 else None
        if padq is None:
            PADR = QuantumRegister(NB + 1, "pad")
            regs.append(PADR)
            padq = list(PADR)
    ck_mix2 = [CK[3], CK[4], CK[5]] if (pipe and nblk == 1) else None
    qc = QuantumCircuit(*regs)
    st = {"clock": 0, "tree": 0, "adder": 0, "barrel": 0, "keystream": 0}

    # patch the control copies used by A7.cf_fold (w = 0 reversal power)
    saved_cps = A5.cps_for
    A5.cps_for = lambda k: cps[k]

    def power(k, w, ctl):
        if w == 0 and shift == "reversal":
            return cf_fold_m(qc, k, ctl, cps[k])
        if w in rot and w > 0:
            return controlled_power_rot(qc, k, off0[k], w, ctl, cps[k])
        return A7.controlled_power(qc, k, off0[k], w, ctl, "min")

    try:
        if inplace:
            inplace_load(qc, k_bytes, fn, synth)
        else:
            standard_load(qc, k_bytes, fn)
        load_end = len(qc.data)

        off0 = list(A5.off)
        t = 0
        if pipe and nblk == 1 and clean and not acc:
            pipeline_rounds(qc, mixrounds, [[CK[0], CK[1], CK[2]], ck_mix2], power)
            st["barrel"] = mixrounds * sum(L[:3])
            t = mixrounds
        while t < mixrounds:
            nb = min(nblk, mixrounds - t)
            rec = A7.Rec()
            for i, s in enumerate(A7.r4_forms(nb)):
                A7.clock_bits_loaded(rec, [CK[i], CK[nblk + i], CK[2 * nblk + i]], s)
            n_clock = sum(1 for op in rec.ops if op[0] == "ccx")
            outs = []
            for k in range(3):
                outs.append(A7.popcount_rec(rec, [CK[k * nblk + i] for i in range(nb)],
                                            [TR[k * ncar + i] for i in range(ncar)]))
            n_tree = sum(1 for op in rec.ops if op[0] == "ccx") - n_clock
            paired = clean or acc
            A7.emit(qc, rec, True, "pair" if paired else "open")
            if acc:
                before = sum(1 for d in qc.data if d.operation.name == "ccx")
                for k in range(3):
                    a = [outs[k].get(w) or padq[w] for w in range(NB)]
                    add_inplace(qc, a, [ACC[k * NB + w] for w in range(NB)], padq[NB])
                st["adder"] += sum(1 for d in qc.data if d.operation.name == "ccx") - before
            else:
                for k in range(3):
                    for w, ctl in sorted(outs[k].items()):
                        if ctl is not None:
                            st["barrel"] += power(k, w, ctl)
            if paired:
                A7.emit(qc, rec, False, "pair")
            for _ in range(nb):
                A5.f(qc, 3)
            mult = 2 if paired else 1
            st["clock"] += mult * n_clock
            st["tree"] += mult * n_tree
            t += nb
        if acc:
            for k in range(3):
                for w in range(NB):
                    st["barrel"] += power(k, w, ACC[k * NB + w])
        mix_end = len(qc.data)

        before = len(qc.data)
        if pipe:
            bufs = ([[CKK[3 * i + j] for j in range(3)] for i in range(kslen)] if fresh_clock
                    else [ck_ks, ck_ks2])
            pipeline_rounds(qc, kslen, bufs, power, outs=ybits, tmp=tmp_out, fresh=fresh_clock)
        for i in (range(0) if pipe else range(kslen)):
            ck3 = [CKK[3 * i + j] for j in range(3)] if fresh_clock else ck_ks
            rc = A7.Rec()
            A7.clock_bits_inplace(rc, ck3)
            A7.emit(qc, rc, True, "open" if fresh_clock else "pair")
            for k in range(3):
                power(k, 0, ck3[k])
            if par_out:
                output_par(qc, ybits[i], tmp_out)
            else:
                A7.output_bit(qc, ybits[i])
            if not fresh_clock:
                A7.emit(qc, rc, False, "pair")
            A5.f(qc, 3)
        st["keystream"] = sum(1 for ins in qc.data[before:]
                              if ins.operation.name in ("ccx", "cswap"))
    finally:
        A5.cps_for = saved_cps
    st["width"] = qc.num_qubits
    st["phase_end"] = (load_end, mix_end, len(qc.data))
    qc.metadata = {"ybits": ybits}
    if return_stats:
        return qc, st
    return qc
