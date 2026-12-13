"""
Comparator cost: the formula of Anand et al. against a plain AND tree.

The oracle compares the rho = 74 keystream bits with the known keystream. The
known bits are folded in with NOT gates, so the comparator is a 74-input AND
that flips the Grover phase qubit, then is undone.

  formula (Anand et al., used in resources.oracle):  32 * rho - 84 T gates
  AND tree: 72 Toffolis into ancillas, 1 into the phase qubit, 72 to undo
            = 2 * rho - 3 Toffolis = 7 * (2 * rho - 3) T gates, rho - 2 ancillas

The tree needs fewer T gates but more Clifford gates (8 per Toffoli), which the
formula does not count. This script prints the difference relative to each
circuit's oracle, to show that the choice moves the oracle cost by very little.

Run:  python3 comparator.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # qgmr1_code/
sys.path.insert(0, HERE)

import resources as R
import algorithm3_a5gmr1_opt as A3
import algorithm7_a5gmr1_min as A7


def main():
    rho = R.RHO
    t_formula = 32 * rho - 84
    tof_tree = 2 * rho - 3
    t_tree = R.T_PER_TOF * tof_tree
    cl_tree = R.CLIFF_PER_TOF * tof_tree
    print(f"rho = {rho}")
    print(f"  formula : {t_formula:,} T")
    print(f"  AND tree: {tof_tree} Toffolis = {t_tree:,} T + {cl_tree:,} Clifford, {rho - 2} ancillas")
    print(f"  T saved by the tree: {t_formula - t_tree:,}")
    print()
    circuits = [("Alg. 1+2", R.build_baseline()), ("Alg. 3", A3.build(R.KEY, R.FN))]
    circuits += [("A7 " + n, A7.build_preset(n, R.KEY, R.FN)) for n in A7.PRESETS]
    print(f"  {'circuit':22}{'oracle T':>10}{'oracle Og':>11}{'dT/T':>8}{'dOg/Og (T only)':>17}"
          f"{'dOg/Og (T+Cliff)':>18}")
    worst = 0.0
    for name, qc in circuits:
        o = R.oracle(R.profile(name, qc))
        og = o["clifford"] + o["t"]
        dt = t_formula - t_tree
        r1, r2, r3 = dt / o["t"], dt / og, (dt - cl_tree) / og
        worst = max(worst, r1)
        print(f"  {name:22}{o['t']:>10,}{og:>11,}{100 * r1:>7.2f}%{100 * r2:>16.2f}%{100 * r3:>17.2f}%")
    print()
    print(f"  largest change of an oracle's T count: {100 * worst:.2f}%")


if __name__ == "__main__":
    main()
