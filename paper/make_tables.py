"""
Regenerate the table rows in gen/ from the circuits themselves.

Every measured number in the paper's tables comes from here: the repository
circuits (Algorithms 1-7) and the preliminary experiments E1-E4
(qgmr1_code/experiments). Key 0123456789ABCDEF, frame 42; the counts do not
depend on the key.

Run from anywhere:  python3 paper/make_tables.py      (about half a minute)
It also prints the numbers quoted in the running text, for checking.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CODE = os.path.join(ROOT, "qgmr1_code")
sys.path.insert(0, CODE)
sys.path.insert(0, os.path.join(CODE, "experiments"))

import resources as R
import algorithm3_a5gmr1_opt as A3
import algorithm4_a5gmr1_dagger as A4
import algorithm5_a5gmr1_par as A5
import algorithm6_a5gmr1_batch as A6
import algorithm7_a5gmr1_min as A7
import xbuild as X
from cost import EXPERIMENTS

OUT = os.path.join(HERE, "gen")
K, FN = R.KEY, R.FN

LBL = {
    "Alg. 1+2": r"Alg.~1+2 (baseline)", "Alg. 3": r"Alg.~3", "Alg. 4": r"Alg.~4$^{\dagger}$",
    "Alg. 5": r"Alg.~5", "Alg. 6": r"Alg.~6$^{\dagger}$",
    "A7 clean_narrow": r"Alg.~7 \texttt{clean\_narrow}",
    "A7 clean_balanced": r"Alg.~7 \texttt{clean\_balanced}",
    "A7 clean": r"Alg.~7 \texttt{clean}",
    "A7 oracle": r"Alg.~7 \texttt{oracle}$^{\dagger}$",
    "A7 oracle_fresh": r"Alg.~7 \texttt{oracle\_fresh}$^{\dagger}$",
    "E1 clean b15": r"E1 (clean, block 15)", "E2 clean b31": r"E2 (clean, block 31)",
    "E3 counter b31": r"E3 (counter)$^{\dagger}$",
    "E4 oracle_fresh+": r"E4 (\texttt{oracle\_fresh}+)$^{\dagger}$",
}
SHORT = {"Alg. 1+2": r"Alg.~1+2", "Alg. 5": r"Alg.~5", "Alg. 6": r"Alg.~6$^{\dagger}$"}
for _n in A7.PRESETS:
    SHORT["A7 " + _n] = r"A7 \code{%s}%s" % (_n.replace("_", r"\_"),
                                             "" if A7.PRESETS[_n]["clean"] else r"$^{\dagger}$")


def f(n):
    return "{:,}".format(n).replace(",", "{,}")


def m2(x):
    e = math.floor(math.log2(x))
    return r"$%.2f\cdot 2^{%d}$" % (x / 2 ** e, e)


def p2(x):
    return r"$2^{%.2f}$" % x


def collect():
    """(name, circuit, AND tags or None) for every circuit in the paper."""
    out = [("Alg. 1+2", R.build_baseline(), None), ("Alg. 3", A3.build(K, FN), None),
           ("Alg. 4", A4.build(K, FN), None)]
    qc5 = A5.build(K, FN)
    out.append(("Alg. 5", qc5, (list(A5.AND_C), list(A5.AND_E), [])))
    qc6 = A6.build(K, FN)
    out.append(("Alg. 6", qc6, (list(A5.AND_C), list(A5.AND_E), list(A6.AND_OPEN))))
    for n in A7.PRESETS:
        qc = A7.build_preset(n, K, FN)
        out.append(("A7 " + n, qc, (list(A7.AND_C), list(A7.AND_E), list(A7.AND_OPEN))))
    for n, cfg in EXPERIMENTS.items():
        qc = X.build(K, FN, **cfg)
        out.append((n, qc, (list(A7.AND_C), list(A7.AND_E), list(A7.AND_OPEN))))
    return out


def grover(o, bits=64):
    it = math.pi / 4 * 2 ** (bits / 2)
    og = o["clifford"] + o["t"]
    lg = math.log2
    return [lg(it * o["t"]), lg(it * og), lg(it * o["full_depth"]),
            lg(it * o["full_depth"] * o["qubits"]),
            lg((math.pi / 4) ** 2 * 2 ** bits * og * o["full_depth"])]


def main():
    rows = []
    for name, qc, tags in collect():
        p = R.profile(name, qc)
        o = R.oracle(p)
        ops = qc.count_ops()
        rows.append(dict(name=name, p=p, o=o, ops=ops, g=grover(o), g63=grover(o, 63),
                         m=R.profile_measured(name, qc, *tags) if tags else None))
    repo = [r for r in rows if not r["name"].startswith("E")]
    exp = [r for r in rows if r["name"].startswith("E")]

    def write(fname, lines):
        with open(os.path.join(OUT, fname), "w") as fh:
            fh.write("".join(lines))

    write("raw_repo.tex", [
        "%s & %s & %s & %s & %s & %s & %s & %s \\\\\n" % (
            SHORT.get(r["name"], LBL[r["name"]].replace("Alg.~7 ", "A7 ").replace(r"\texttt", r"\code")),
            f(r["ops"].get("x", 0)), f(r["ops"].get("cx", 0)), f(r["ops"].get("ccx", 0)),
            f(r["ops"].get("swap", 0)), f(r["ops"].get("cswap", 0)), f(r["p"]["toffoli"]),
            f(r["p"]["raw_cnot"])) for r in repo])
    write("enc_repo.tex", [
        "%s & %s & %s & %s & %s & %s & %s \\\\\n" % (
            LBL[r["name"]], f(r["p"]["toffoli"]), f(r["p"]["clifford"]), f(r["p"]["t"]),
            f(r["p"]["t_depth"]), f(r["p"]["full_depth"]), f(r["p"]["qubits"])) for r in repo])
    write("gdw_repo.tex", [
        "%s & %s & %s & %.2f \\\\\n" % (LBL[r["name"]], f(r["p"]["g_cost"]), f(r["p"]["dw_cost"]),
                                        r["p"]["dw_cost"] / 1e6) for r in repo])
    write("oracle_repo.tex", [
        "%s & %s & %s & %s & %s & %s \\\\\n" % (
            LBL[r["name"]], f(r["o"]["clifford"]), f(r["o"]["t"]), f(r["o"]["t_depth"]),
            f(r["o"]["full_depth"]), f(r["o"]["qubits"])) for r in repo])
    write("grover_repo.tex", ["%s & %s \\\\\n" % (LBL[r["name"]], " & ".join(p2(x) for x in r["g"]))
                              for r in repo])
    write("grover_exp.tex", ["%s & %s \\\\\n" % (LBL[r["name"]], " & ".join(p2(x) for x in r["g"]))
                             for r in exp])
    md = []
    for r in repo:
        og, od = r["o"]["clifford"] + r["o"]["t"], r["o"]["full_depth"]
        const = (math.pi / 4) ** 2 * 2 ** 64 * og * od
        single = (math.pi / 4) * 2 ** 32 * og
        cells = [m2(const / 2 ** e) if const / 2 ** e >= single else m2(single) + "$^{*}$"
                 for e in (40, 64, 96)]
        md.append("%s & %s & %s \\\\\n" % (LBL[r["name"]], " & ".join(cells), m2(const)))
    write("maxdepth_repo.tex", md)
    write("measured_repo.tex", [
        "%s & %s & %s & %s & %s & %s & %s & %s \\\\\n" % (
            SHORT[r["name"]], f(r["m"]["and_pairs"]), f(r["m"]["and_open"]), f(r["m"]["plain_tof"]),
            f(r["m"]["t"]), f(r["m"]["t_depth"]), f(r["m"]["measurements"]), f(r["m"]["qubits"]))
        for r in repo if r["m"]])
    write("exp_enc.tex", [
        "%s & %s & %s & %s & %s & %s & %s & %.2f\\,M \\\\\n" % (
            LBL[r["name"]], f(r["p"]["toffoli"]), f(r["p"]["clifford"]), f(r["p"]["t"]),
            f(r["p"]["t_depth"]), f(r["p"]["full_depth"]), f(r["p"]["qubits"]),
            r["p"]["dw_cost"] / 1e6) for r in exp])

    # numbers quoted in the running text
    print(f"{'circuit':20}{'Tof':>7}{'CNOT':>8}{'Cliff':>9}{'T':>9}{'Tdep':>7}{'depth':>8}"
          f"{'W':>6}{'G':>9}{'DW':>11} | log2 Grover T G D DW GMDxMD | T meas")
    for r in rows:
        p = r["p"]
        print(f"{r['name']:20}{p['toffoli']:>7,}{p['raw_cnot']:>8,}{p['clifford']:>9,}{p['t']:>9,}"
              f"{p['t_depth']:>7,}{p['full_depth']:>8,}{p['qubits']:>6}{p['g_cost']:>9,}"
              f"{p['dw_cost']:>11,} | " + " ".join(f"{x:.2f}" for x in r["g"])
              + (f" | {r['m']['t']:,}" if r["m"] else ""))
    print("files written to", OUT)


if __name__ == "__main__":
    main()
