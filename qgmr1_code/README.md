# Quantum Reversible A5-GMR-1 — Verified Implementation

A full reversible-circuit (Qiskit) implementation of the A5-GMR-1
stream cipher, mirroring the module structure of the verified classical
reference implementation module-for-module.

## Structure (mirrors the classical code exactly)

| Quantum module | Classical counterpart | What it does |
|---|---|---|
| `blocks/register_clock.py` | `registers.py` | Reversible LFSR clock (Construction B: in-place feedback accumulator, no ancilla) |
| `blocks/primitives.py` | `majority.py` | Reversible majority + equality gates |
| `blocks/output.py` | `output.py` | Reversible keystream output combination |
| `cycle/layout.py`, `cycle/full_cycle.py` | `clocking.py` | One complete irregular clock cycle |
| `reversible_init/full_initialization.py` | `initialization.py` | All 4 init stages (key/frame reorg, key loading, forced bit, warmup) |
| `quantum_cipher_pkg/quantum_cipher.py` | `cipher.py` | Top-level `A5GMR1Quantum` class, mirrors `A5GMR1`'s public API |

## Requirements

```bash
pip install -r ../requirements.txt
```

Tested with Python 3.13, qiskit 2.6.3 and qiskit-aer 0.18.4.

The tests also need the classical reference implementation, which is in this
repository at `../classical_ref/a5_gmr1/`. Every test file adds it to the Python
path itself and cross-checks the quantum circuits against it directly.

## Running

```bash
python3 run_all.py                # every suite below, exit status 1 on any failure
```

Or one suite at a time:

```bash
cd verification
python3 test_full_cipher_api.py   # the main end-to-end test of the cipher API
python3 test_algorithms_5_6.py    # Algorithms 5 and 6 (12 tests)
python3 test_algorithms_4_7.py    # Algorithms 4 and 7, every preset (7 tests)
```

Cost tables (Anand et al. conventions, and the measurement-assisted convention):

```bash
python3 resources.py
```

Or use the module directly:

```python
from quantum_cipher_pkg.quantum_cipher import A5GMR1Quantum

cipher = A5GMR1Quantum(key=bytes([0x01,0x23,0x45,0x67,0x89,0xAB,0xCD,0xEF]), frame_number=42)
cipher.initialize()
downlink = cipher.generate_downlink(114)
uplink = cipher.generate_uplink(114)
```

## Resource requirements

Verified at real cipher scale (271 qubits for 114 keystream bits, up to
385 qubits for 228 bits): runs in a few seconds using **under 1 GB RAM**.

This works because the circuit never enters superposition — every gate
(X, CNOT, Toffoli, SWAP, Fredkin) maps a definite bitstring to another
definite bitstring when fed a classical-basis-state input, so
`AerSimulator(method="stabilizer")` / `method="matrix_product_state")`
represent the state compactly instead of as a dense `2^n`-entry vector.
This is exact simulation, not an approximation — but it is **only**
cheap for verifying correctness on concrete keys. Running this circuit
with the key in actual superposition (a real Grover attack) is a
fundamentally different, exponentially expensive problem that this
project has not attempted.

## Grover-oracle circuits (Algorithms 1–7)

The flat files `algorithm*_a5gmr1*.py` build the cipher as a single circuit
for resource estimation of a Grover key search (ρ = 74 keystream bits, the
k + 10 convention of Anand et al.). Each one reproduces the keystream of the
classical reference exactly.

| File | What it changes | Clean? |
|---|---|---|
| `algorithm1_a5gmr1.py` + `algorithm2_a5gmr1.py` ([Algorithm1.md](Algorithm1.md), [Algorithm2.md](Algorithm2.md)) | Baseline: building blocks, initialization and keystream | yes |
| `algorithm3_a5gmr1_opt.py` ([Algorithm3.md](Algorithm3.md)) | Unconditional shifts by qubit relabelling (no SWAPs) | yes |
| `algorithm4_a5gmr1_dagger.py` | No internal uncomputation; ENC† clears it | oracle only |
| `algorithm5_a5gmr1_par.py` | Conditional shift as two reversals (depth 2), one-Toffoli majority | yes |
| `algorithm6_a5gmr1_batch.py` | 250 mixing rounds batched into M^popcount | oracle only |
| `algorithm7_a5gmr1_min.py` | Minimum-Toffoli blocks; chunked batched mixing; presets | per preset |

Costs from `python3 resources.py` (1 Toffoli = 7 T, full parallelism;
DW-cost = full depth × qubits):

| Circuit | T gates | T-depth | Full depth | Qubits | DW-cost | Clean? |
|---|---|---|---|---|---|---|
| Alg. 1+2 | 181,692 | 40,176 | 111,306 | 231 | 25.7 M | yes |
| Alg. 3 | 181,692 | 40,184 | 96,110 | 231 | 22.2 M | yes |
| Alg. 4 | 170,226 | 31,128 | 76,379 | 1,815 | 138.6 M | oracle only |
| Alg. 5 | 166,404 | 9,076 | 26,125 | 259 | 6.8 M | yes |
| Alg. 6 | 71,995 | 9,164 | 23,579 | 1,741 | 41.1 M | oracle only |
| Alg. 7 `clean_narrow` | 151,242 | 6,480 | 20,123 | 258 | **5.2 M** | yes |
| Alg. 7 `clean_balanced` | 66,836 | 5,052 | 14,195 | 425 | 6.0 M | yes |
| Alg. 7 `clean` | 53,074 | 2,240 | 7,484 | 1,736 | 13.0 M | yes |
| Alg. 7 `oracle` | 46,200 | 2,164 | 6,755 | 1,736 | 11.7 M | oracle only |
| Alg. 7 `oracle_fresh` | **45,682** | **1,572** | **4,911** | 1,955 | 9.6 M | oracle only |

"Oracle only" circuits leave scratch qubits dirty; they are valid only inside
a Grover oracle, where ENC† restores them. `A5-GMR-1_optimisation_report.pdf`
describes Algorithms 5 and 6 and proves the L − 1 lower bound for one
controlled shift. It predates Algorithm 7 and two later fixes to the control
fan-out (the control qubit itself now drives one Fredkin of each reversal
layer, so the copies are 8 + 10 + 10 = 28 rather than the report's 33), so its
Algorithm 5 and 6 widths are 5 qubits higher than the current code's.

`resources.py` also prints the cost of the Grover search under a NIST
MAXDEPTH limit (Table 4) for every circuit.

## Experiments (preliminary)

`experiments/` holds an experimental builder on top of Algorithm 7 with
switchable options (in-place key loading, scratch reuse, pipelined clock bits,
rotation-decomposed barrel powers, a counter variant), and the scripts behind
the "Further improvements" section of the paper in `../paper/`:

```bash
cd experiments
python3 verify_experiments.py   # E1-E4 and other variants vs the classical reference (sampled)
python3 run_experiments.py      # costs of E1-E4 and their Grover cost
python3 dead_key_bit.py         # key bit 55 never reaches the keystream (200 key pairs)
python3 sweeps.py all           # option sweeps, including the ideas that did not help
python3 comparator.py           # AND-tree comparator against the formula of Anand et al.
```

These circuits are checked on a sample of key/frame pairs only, not by the
exhaustive block-level tests of Algorithms 1-7, and are not part of
`run_all.py`. Treat their numbers as preliminary.

## Verification summary

| Module | Trials | Result |
|---|---|---|
| Register clock (unconditional) | 8,112 (exhaustive small + 2000/register real-scale) | PASS |
| Register clock (controlled) | 4,096 (exhaustive small + 1000/register real-scale) | PASS |
| Majority / Equality primitives | 12 (exhaustive + forward/inverse) | PASS |
| Output block | 4,096 (exhaustive, real register lengths) | PASS |
| Full cycle (single) | 30 (real scale) | PASS |
| Full cycle (chained, 2/5/10/20 cycles) | 60 (real scale) | PASS |
| Full initialization + keystream | 6 keys (real scale, incl. history-qubit edge case) | PASS |
| Full cipher public API (DL/UL) | reproduces exact known reference vectors | PASS |
| Algorithms 5 and 6 (`test_algorithms_5_6.py`) | 12 tests, 10 key/frame pairs | PASS |
| Algorithms 4 and 7, all presets (`test_algorithms_4_7.py`) | 7 tests, 6 key/frame pairs | PASS |

Every test compares directly against the classical reference
(`registers.py`, `clocking.py`, `output.py`, `initialization.py`,
`cipher.py`), not against other quantum code.

## Design basis

Built per the corrected design documents (Docs 01–10), specifically:
- Construction B (Doc 03 §3.1a, Doc 09 D8): in-place feedback into the
  register's own top-bit qubit — valid because `(L-1) ∈ T` for every
  register, checked in code (`register_clock.check_precondition`), not
  assumed.
- Step 5→7½ ordering (Doc 05, Doc 09 D9): R4's unconditional clock is
  applied *after* all uncomputation depending on R4's control bits, not
  before — verified by explicit ancilla-cleanliness checks in every test.
