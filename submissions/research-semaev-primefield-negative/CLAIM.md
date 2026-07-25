# Research claim

## Summary

We implement Semaev summation-polynomial index calculus (m=2, the S_3
decomposition) on **prime-field** ECDLP instances E(F_p) and measure its cost
curve with the representation-track meter (b1 counted field ops + b2 rho race).
The result is an **honest negative finding**: on a prime field the canonical
sub-√n candidate is **not** sub-√n. The measured field-op exponent is
**α ≈ 0.93 (CI [0.48, 1.37])**, consistent with the **Θ(n)** theory
(α=1), and the b2 wall-clock gap vs rho is **decisively positive**
(β_solver=1.04 vs β_rho=0.22, gap +0.82) — i.e. index calculus is
*asymptotically slower* than Pollard rho here, by a margin that *widens* with n.
No sub-√n (α<0.5) claim is made; this documents *why* the standard candidate
fails on prime fields and measures the failure.

## Claim label

`OBSERVATION` — a measured cost curve for a specified algorithm on the
verified-generic prime-field instance family, with a held-out tier and a
same-hardware rho control. No theorem is claimed beyond the known
extension-degree dichotomy (the theory prediction α≈1 is cited, not proven here).

## Algorithm family

summation-polynomial / index calculus (m=2, S_3).

## Mechanism

What structure is the algorithm exploiting? **None that helps on a prime
field** — and the measurement shows exactly that. Concretely:

- The **factor base** is a fixed set of ~50 small x-coordinates whose points
  lie on the curve (x ∈ [0,B), y recovered by a counted Tonelli–Shanks).
- A relation is a decomposition **R = ε1·P(x1) + ε2·P(x2)** of a random point
  R = a·G + b·Q. Two points sum to R iff their x-coordinates satisfy the
  third summation polynomial **S_3(x1, x2, x_R) = 0**, which is *quadratic in
  x2*. For each factor-base x1 we solve that quadratic (counted field ops) and
  check whether a root x2 is also in the factor base; if so, the four ±(P1)±(P2)
  sign combos are tried to pin the relation.
- Relations over Z/nZ (n prime ⇒ a field): ε1·c_{x1} + ε2·c_{x2} − b·k ≡ a
  are collected via an additive walk and solved by dense mod-n Gaussian
  elimination for the target log k.

The **measurable object** is the decomposition hit rate: P(hit) ≈ |F|²/(2p) per
factor-base scan of width |F|, and ~|F|·log|F| relations are needed to connect
the graph, so the total search is **Θ(p) = Θ(n) field ops for ANY fixed |F|**
(the |F| cancels). This is the crux: on a prime field (extension degree n=1)
there is **no Weil restriction** of the single S_3 equation to a square system
of equations over the base field, so there is no Gröbner path and the only
method is the fix-one-variable search at cost Θ(n). Sub-√n index calculus needs
extension degree ≥ 3 (Gaudry/Diem), where Weil restriction *does* produce a
square system.

## Generic or representation-dependent?

`representation-dependent` — uses field coordinates, the curve equation, and a
polynomial system (S_3). This is exactly the kind of structure-exploiting method
the representation track is built to host and meter.

## Expected cost law

```text
group_ops      ~= 0            (the solver does no oracle group ops; it works in coords)
field_ops      ~= c_f * n^1.0  (measured alpha ~0.93; theory: Theta(n), alpha=1)
memory_bytes   ~= c_m * n^0.25 (factor base fixed at |F|=50 here, so const in practice)
precompute     ~= c_p * n^0    (factor-base build is O(|F|), independent of n)
success_prob   ~= 1 per trial  (deterministic: LA over Z/nZ yields k once rank is full)
```

## Predictions before held-out validation

| Bits | Predicted cost (field ops) | 95% band | Notes |
|---:|---:|---:|---|
| 23 | ~6.5e8 (from Theta(n) fit) | [2e8, 2e9] | extrapolation of the Theta(n) trend |

Measured at bits=23 holdout: **1,128,218,173** field ops — the held-out check
**passes** (z=+0.87, within the prediction band), so the Θ(n) law extrapolates
honestly.

## Falsifier

What result would make this claim fail? Any of:

- measured b1 field-op α with upper 95% CI **below 0.5** and held-out verified
  (that *would* be a sub-√n result on a prime field — a major result, and the
  thing this submission explicitly does **not** find);
- the b2 gap to rho **not** positive (would mean index calculus at least keeps
  pace with rho — contradicted by the measurement: gap is +0.82).

Neither occurs. The submission's own claim is *the negative*: α≈1, gap>0.

## Baseline

```text
baseline = metered Pollard rho (repr_track/rho_control.py), same instances, same box
hardware = macOS, Apple Silicon, Python 3 (pyenv), stdlib only
seed policy = common random numbers (one sealed seed 0xC0FFEE across the ladder)
trials = 1 (index calculus is deterministic; b1 field-op count is a fixed function of the instance)
```

Reference points at this tier (field ops, lower is better):

| bits | rho ref √(πn/2) | index calculus (b1) | index/rho |
|---:|---:|---:|---:|
| 20 | 937 | 52,526,000 | 56,058× |
| 21 | 1,305 | 201,623,289 | 154,501× |
| 22 | 2,236 | 294,229,090 | 131,587× |
| 23 (holdout) | ~3,200 | 1,128,218,173 | ~350,000× |

## Result classification

`failed_or_overfit` — in the lab's sense: this is a representation-dependent
method whose measured α is **not** below 0.5, so it is not a sub-√n candidate.
(Not "failed" as in wrong — the solver returns valid k at every tier; "failed"
as in the asymptotic-attack goal is not met, which is the honest outcome the
meter is designed to surface.) No sub-√n claim is made: the scaling.json
`alpha_ci95` upper bound is **1.37 > 0.5**, so a sub-√n classification is
structurally rejected by the classifier, correctly.

## Repro commands

```bash
cd /path/to/ecdlp-cost-challenge-worktree
./setup.sh                                   # build gen_instance (trusted instances)
# The solver ships inside this submission (solver/solve_index_calculus.py); put
# that dir on PYTHONPATH so repr_meter can import it by module name.
PYTHONPATH="submissions/research-semaev-primefield-negative/solver" \
python3 repr_track/repr_meter.py \
    --solver solve_index_calculus \
    --ladder 20,21,22 --holdout 23 \
    --timing-reps 1 --boot 1000
# -> repr_scaling.json with the b1 alpha ~0.93, b2 gap +0.82, verdict NO-ASYMPTOTIC-WIN

# single-tier sanity (validates k·G == Q and prints the field-op count):
PYTHONPATH="submissions/research-semaev-primefield-negative/solver" python3 -c "
import sys; sys.path.insert(0,'repr_track')
import instances, counted_curve, solve_index_calculus, rho_control
pub = instances.get_instance('0xC0FFEE', 20)
E,G,Q,n = counted_curve.curve_from_public(pub); E.F.reset()
k = solve_index_calculus.solve(E,G,Q,n)
ok = rho_control._mul(k%n,(pub['Gx'],pub['Gy']),pub['a'],pub['p'])==(pub['Qx'],pub['Qy'])
print('valid=',ok,'field_ops=',E.F.c.total())
"
```

Note: `--timing-reps 1` because the solver is deterministic (the field-op count
is a fixed function of the instance); the b2 timing sample is therefore a single
point per tier and its CI is degenerate — the *sign* of the gap (solver
exponent >> rho exponent) is the robust signal, and it is unambiguous.
