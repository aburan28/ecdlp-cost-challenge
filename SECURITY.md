# Security policy

This repository is a research benchmark for the elliptic-curve discrete-log
problem. Two distinct kinds of "security" issue apply.

## 1. Harness / meter integrity

If you find a way to **forge a low arena score** (do group operations off-meter,
under-report the counter, read the secret `k`, pre-seed/replay the token encoding,
or escape the sandbox), report it privately — it undermines every leaderboard
number. Open a **GitHub Security Advisory** on this repo. See [`DESIGN.md`](DESIGN.md)
§3 for the meter threat model. Known standing gap: enable **branch protection** on
`main` (see [`GOVERNANCE.md`](GOVERNANCE.md)); until then the CI guards are advisory.

Known issue (tracked): the legacy `first_blood/instance_public_*.json` were
generated from a **published seed**, so their `k` is recoverable by replaying the
generator. The generator on `main` is fixed (`os.urandom`); the **instances must be
regenerated** (GOVERNANCE.md Phase 0, `tools/derive_instance.py`). Do not build a
"solve" on a legacy instance's leaked `k` — it will be rejected.

## 2. A genuine cryptanalytic result

If you recover `k` on a **high-bit instance (≥ 112 bits)** or by any **non-generic
method**, do **not** open a public issue or PR. Follow the coordinated-disclosure
process in [`DISCLOSURE.md`](DISCLOSURE.md): private channel, embargo with an
auto-expiring clock, staged notification only after panel review.

## Reporting

- **Private:** GitHub → *Security* → *Report a vulnerability* (private advisory).
- **Coordinator / PGP:** named in [`GOVERNANCE.md`](GOVERNANCE.md).
- Scope of legitimate targets: [`SCOPE.md`](SCOPE.md) — generated/retired
  certified-generic instances only; deployed curves are out of bounds.
