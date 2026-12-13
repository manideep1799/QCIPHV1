# Paper: Seven Quantum Circuits for the A5-GMR-1 Stream Cipher

`main.pdf` is the compiled paper (Springer LNCS style). It explains
Algorithms 1-7 of `qgmr1_code/` from first principles, proves the Toffoli
lower bound for controlled linear maps, and reports all resource and Grover
cost figures in the format of Anand et al. (INDOCRYPT 2021).

Build (needs a TeX Live with llncs, quantikz, pgfplots, algorithm2e, tcolorbox):

    latexmk -pdf main.tex

Layout: `main.tex` (preamble, abstract), `sec/*.tex` (one file per section,
`sec/refs.tex` bibliography, `sec/14_appendix.tex` appendices), `gen/*.tex`
(table rows). The table rows are generated from the circuits themselves;
regenerate them, and print the numbers quoted in the text, with

    python3 make_tables.py

Section 12 ("Further improvements") reports preliminary results from
`../qgmr1_code/experiments/`, verified by sampling only. Appendix D lists the
items a reviewer should verify.
