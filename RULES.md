# RULES.md — the constitution

`rules_version: 1.0.0`

This file is the citable, versioned rulebook for the ECDLP Cost Challenge. It has
two parts. **NORMATIVE** is the only text CI enforces (symbol table, metric
definitions, promotion gates, validity rules). **INFORMATIVE** is rationale and
worked examples. The machine-readable form of the conventions lives in
[`conventions.json`](conventions.json) — tools and the site read that; do not
fork the numbers into other files.

**Versioning.** `rules_version` is semver. **MAJOR** = any change that breaks
number-to-number comparability (a metric redefinition). MINOR = additive rules.
PATCH = clarifications and meter *bug* fixes that restore intended behaviour.

**The version is self-computing, not self-stamped.** A hand-edited version buys
nothing if the metered code can drift underneath it. CI runs
`python3 tools/fingerprint.py --check`, which hashes the exact bytes of the
**metered path** and fails the build if that code changed without a matching
[`rules.fingerprint.json`](rules.fingerprint.json) update (which a MAJOR bump must
accompany), or if a file named normative here is missing / present only as
bytecode.

## Metered path (NORMATIVE)

The trusted code whose bytes a leaderboard number depends on:

```
src/oracle.rs  src/bin/oracle.rs  src/curve.rs  src/field.rs
src/instance.rs  src/rng.rs  src/client.rs  src/lib.rs  src/bin/gen_instance.rs
```

`src/solver/` is **not** in the path — a solver change must never require a rules
bump. `repr_track/*.py` is a **REQUIRED pre-v2 addition**: it is not committed in
this tree yet, so v1 does not hash it; v2 must add it to the metered path before
the representation track carries any *scored* claim.

## Two tracks (NORMATIVE)

1. **Arena (generic, scored).** Edit only `src/solver/mod.rs`. The solver sees
   opaque tokens, never coordinates; every group operation is counted; `neg` is
   free. Score = **mean group operations over the trial battery** (min
   `min_official_trials`, currently 32), lower wins.
2. **Representation (non-generic, unscored on the oracle).** The full curve
   `(p,a,b,G,Q)` is public. Recover `k` by any method; verified trivially by
   `k·G == Q`. This is where a genuine sub-√n result would live, and it is judged,
   not metered (see §Adjudication).

**Solve ≠ claim (NORMATIVE).** `k·G == Q` proves knowledge of `k` — nothing about
*how* it was found. On the board, `SOLVED` is a mechanical cell; an independent
`claim_status` column starts `UNREVIEWED` and is advanced only by adjudication,
never by the submitter's PR. A bare solve renders **"k recovered — method
unaudited, no cost claim."** The phrase "rho beaten" may never attach to a
`k·G == Q` verification.

## Metric convention (NORMATIVE — frozen at v1)

**Arena denominator** is `ratio_to_rho = mean_group_ops / √(πn/2)`, with the
constant `1.2533141373155003` as hardcoded in `src/bin/oracle.rs`. It is a fixed
normalizing coordinate, **not** "the best known attack." Three reference lines,
never a fourth: `1.253√n` plain rho (1.00×), `√(πn/4)=0.886√n` negation-map
optimum (**par**), `√(n/2)=0.707√n` Shoup expectation floor. **The headline is
rendered against par (0.886×)** so a standing 0.80× reads as "~10% short of par."

- **Forbidden:** adopting a *measured* control as the arena denominator
  (baseline-shopping); any GLV/endomorphism-boosted control on certified-generic
  curves (`j ∉ {0,1728}` have no cheap endomorphism, so a GLV control manufactures
  ~1.7× phantom headroom — a cryptographic error, not a tuning knob).

**Representation total cost** is dual-currency: **field-op `TotalCost`** (the
hardware-independent headline) `= relation_search + relation_validation +
linear_algebra + false_positive_filter + amortized(precomp, memory)`, plus
same-hardware wall-clock beside a **negation-map-only** rho control (never GLV; a
CI self-test fails if the control drifts > `drift_tolerance` from `0.886√n`). The
lab's measured `~1.0√ℓ` EC-iteration constant is an **informative cross-reference,
never a leaderboard divisor.**

**Memory is a first axis (NORMATIVE).** Every arena score carries a memory class:
`C0` O(1) walk, `C1` O(n^¼) Gaudry–Schost, `C2` O(√n) BSGS/table. `beats_best`
promotes only within-or-below the same class; the board is a Pareto frontier so a
low-memory 0.85× and a full-memory 0.71× never share a column.

## What "beats rho" means (NORMATIVE)

A **BREAK** is an *exponent*, proven on a ladder, never a single instance:

1. The submitter's *pinned algorithm* is re-executed by the referee on **≥K fresh,
   secret-`k` instances generated after submission** — never re-run against the
   already-published instance.
2. It reproduces a sub-rho cost curve: a log-log fit of `TotalCost` vs bits with
   the **upper 95% CI bound of the exponent α < 0.5**, plus a **curvature /
   lack-of-fit test** rejecting sub-exponential masquerade (an L(1/2) curve has
   local slope < 0.5 over a short toy lever arm yet loses to rho at every deployed
   size). Enforced by [`tools/adjudicate/exponent_fit.py`](tools/adjudicate/exponent_fit.py).
3. It **also** beats an absolute rho reference at the largest feasible rung.

A single-rung `ratio < 1` is logged **"anomaly — not a claim."**

## Validity / anti-gaming (NORMATIVE)

- `score.json`/`results.tsv` records are **CI-generated only**; a contestant-
  authored `score.json` is rejected. Promotion runs through the secret-seed
  paired (common-random-numbers) path.
- Arena wins that come from **variance luck** (a mean below `√(n/2)`) are flagged
  by the floor-integrity gate and must reproduce on a fresh secret seed.
- Every emitted number stamps `rules_version` + fingerprint (+ memory class) so it
  self-describes which constitution produced it.

## Amendments (NORMATIVE)

Two lanes, so the anti-drift ceremony never blocks a meter *bug* fix:

- **Correctness/security hotfix fast-path** — restores intended metering; PATCH;
  retroactively voids exploited results.
- **Metric-semantics slow-path** — changes what a number means; MAJOR; requires an
  RFC issue and panel ratification (see [`GOVERNANCE.md`](GOVERNANCE.md)).

**Entrenched clauses** (amendable only to become *stricter*, never looser): the
scope limits in [`SCOPE.md`](SCOPE.md) and the disclosure policy in
[`DISCLOSURE.md`](DISCLOSURE.md). No amendment may bring a deployed curve in scope
or admit a sub-√n claim on generic curves as anything but a representation-track,
fresh-instance-reproduced, panel-ratified result.

---

## INFORMATIVE — why it is built this way

The generic arena cannot host a sub-√n attack *by construction* (hiding the
representation is what makes the op-count unforgeable; Shoup then floors the
expected score at `√(n/2)`). That is a feature: it makes the arena an honest
constant-factor instrument. The real frontier is the representation track, which
has no meter — so it is governed by adjudication rather than counting. The whole
program is a **falsification-and-measurement** effort: its expected, advertised
outputs are validated constant-factor records, reproducible *killed hypotheses*
(a first-class deliverable — see [`adjudication/dead_ends.yaml`](adjudication/dead_ends.yaml)),
and a lottery-ticket moonshot. A three-year run that produces a well-documented
*absence* of a faster-than-rho algorithm, plus tighter constants and a clean
kill-ledger, has succeeded. See [`STANDARDIZATION_PROGRAM.md`](STANDARDIZATION_PROGRAM.md)
for the full design and [`DESIGN.md`](DESIGN.md) for the oracle threat model.
