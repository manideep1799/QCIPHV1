"""
The dead key bit of A5-GMR-1.

After the 64 loading rounds the register contents are a linear function of the
64 key qubits, and that map has rank 63: one key-bit difference Delta never
reaches the registers. This script

  1. computes the kernel of the loading map (dimension 1) and prints Delta;
  2. checks with the CLASSICAL reference that K and K ^ Delta give identical
     228-bit keystreams for 200 random (key, frame) pairs.

Delta is the least significant bit of key byte 6 (key qubit 55, the 64th bit
loaded). This is consistent with Bhartia and Simpson (AISC 2016), who found
that different (key, frame) pairs can give the same keystream.

Run:  python3 dead_key_bit.py
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(HERE)
ROOT = os.path.dirname(CODE)
for p in (os.path.join(ROOT, "classical_ref", "a5_gmr1"), os.path.join(ROOT, "classical_ref"), CODE, HERE):
    sys.path.insert(0, p)

import loadmap as LM
import algorithm1_a5gmr1 as A1
from a5_gmr1.cipher import A5GMR1


def kernel_vectors():
    """Null space of the loading map, as 64-bit masks over the key qubits."""
    qc, _off = LM.loading_circuit(forced=True)
    idx, mask, _const = LM.symbolic(qc)
    regq = [idx[b] for r in (A1.r1, A1.r2, A1.r3, A1.r4) for b in r]
    rows = [mask[i] for i in regq]
    piv = {}
    for r in rows:
        for c, pr in list(piv.items()):
            if (r >> c) & 1:
                r ^= pr
        if r:
            c = r.bit_length() - 1
            for c2 in list(piv):
                if (piv[c2] >> c) & 1:
                    piv[c2] ^= r
            piv[c] = r
    null = []
    for f in (c for c in range(64) if c not in piv):
        d = 1 << f
        for c, pr in piv.items():
            if (pr >> f) & 1:
                d |= 1 << c
        null.append(d)
    for d in null:
        assert all(bin(m & d).count('1') % 2 == 0 for m in rows)
    return null, idx, mask


def main():
    null, idx, mask = kernel_vectors()
    print('kernel dimension of the loading map:', len(null))
    d = null[0]
    # key qubit j <-> key byte j // 8, bit 7 - j % 8   (loadkey order)
    delta = bytes(sum(((d >> (8 * b + p)) & 1) << (7 - p) for p in range(8)) for b in range(8))
    print('Delta as key bytes:', delta.hex(), '  weight', bin(d).count('1'),
          '  key qubit(s)', [j for j in range(64) if (d >> j) & 1])
    hsq = [idx[b] for b in A1.hs]
    print('Delta reaches the history qubits:', [bin(mask[i] & d).count('1') % 2 for i in hsq])
    random.seed(3)
    ok = True
    for _ in range(200):
        K = bytes(random.getrandbits(8) for _ in range(8))
        FN = random.getrandbits(19)
        K2 = bytes(a ^ b for a, b in zip(K, delta))
        ks = []
        for kk in (K, K2):
            c = A5GMR1(key=kk, frame_number=FN)
            c.initialize()
            ks.append(c.generate_keystream(228))
        ok &= ks[0] == ks[1] and K != K2
    print('K and K ^ Delta give identical 228-bit keystreams (200 random key/frame pairs):', ok)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
