"""
Symbolic key-loading map: every register qubit after the 64 loading rounds and
the forced bits, as (bitmask over the 64 key qubits, constant).

Run directly to print the ranks: the 81 register qubits depend on only 63 key
bits, i.e. one key bit never reaches the registers (see dead_key_bit.py).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # qgmr1_code/
from qiskit import QuantumCircuit
import algorithm1_a5gmr1 as A1
import algorithm5_a5gmr1_par as A5
from algorithm1_a5gmr1 import keylen, kq

def loading_circuit(forced=True):
    A5.off = [0, 0, 0, 0]
    qc = QuantumCircuit(A1.r1, A1.r2, A1.r3, A1.r4, A1.key, A1.hs)
    for i in range(keylen):
        for k in range(4): A5.f(qc, k)
        for k in range(4): qc.cx(kq(i), A5.q(k, 0))
    if forced:
        for k in range(4):
            qc.cx(A5.q(k, 0), A1.hs[k]); qc.cx(A1.hs[k], A5.q(k, 0)); qc.x(A5.q(k, 0))
    off = list(A5.off)
    return qc, off

def symbolic(qc):
    idx = {b: i for i, b in enumerate(qc.qubits)}
    key0 = idx[A1.key[0]]
    mask = [0] * qc.num_qubits; const = [0] * qc.num_qubits
    for j in range(64): mask[key0 + j] = 1 << j
    for ins in qc.data:
        q = [idx[b] for b in ins.qubits]; n = ins.operation.name
        if n == 'x': const[q[0]] ^= 1
        elif n == 'cx': mask[q[1]] ^= mask[q[0]]; const[q[1]] ^= const[q[0]]
        else: raise ValueError(n)
    return idx, mask, const

def rank(vs):
    basis = []
    for v in vs:
        for b in basis:
            v = min(v, v ^ b)
        if v: basis.append(v)
    return len(basis)

if __name__ == '__main__':
    qc, off = loading_circuit()
    idx, mask, const = symbolic(qc)
    regq = [idx[b] for r in (A1.r1, A1.r2, A1.r3, A1.r4) for b in r]
    forced = {idx[A5.R[k][(0 - off[k]) % A5.L[k]]] for k in range(4)}
    print('offsets', off)
    print('rank all 81 register qubits :', rank([mask[i] for i in regq]))
    print('rank 77 non-forced          :', rank([mask[i] for i in regq if i not in forced]))
    print('forced qubits masks zero/const1:', [(mask[i], const[i]) for i in forced])
    print('density (avg key bits per register qubit):', sum(bin(mask[i]).count('1') for i in regq)/81)
    for k,r in enumerate((A1.r1,A1.r2,A1.r3,A1.r4)):
        print('R%d rank'%(k+1), rank([mask[idx[b]] for b in r]))
    print('loading CNOT depth (qiskit depth):', qc.depth(), 'cx count', qc.count_ops())
