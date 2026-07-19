# SCOPE.md — what is in and out of bounds

This is an **entrenched** document (RULES.md §Amendments): amendable only to become
*stricter*. It exists so a "win" can never come from an out-of-scope target.

## In scope

- **Retired public challenges** and **freshly-generated random/generic instances**
  only.
- Every posted instance is **certified generic**: prime order, `n ≠ p`
  (non-anomalous), large MOV embedding degree, `j ∉ {0,1728}` — computed exactly by
  the Rust generator and re-checked by `tools/verify_instance.sage`.
- Scored-arena tiers are **toy** (`bits ≤ ~48`) so they are actually solvable; the
  First-Blood / representation ladder posts larger unsolved instances whose `k` is
  unknown.
- Instances SHOULD be **provenance-rigid** — curve derived from a public NUMS/beacon
  preimage by a first-hit rule (`tools/derive_instance.py`), so no one can claim a
  planted weakness, while `k` comes from destroyed entropy so it is genuinely unknown.

## Categorically out of scope (machine-enforced)

- **Any deployed curve or a curve tied to a live system.** secp256k1, P-256, and —
  because a denylist by name misses the *next* deployed family — an **allowlist by
  provenance keyed on the field prime `p`** (which every isomorph and twist shares).
  `tools/verify_instance.sage` must reject an instance whose `p` matches a deployed
  field. See GOVERNANCE.md for the allowlist mechanism.
- **Any real user key.** Nothing here recovers a deployed secret.
- Attacks that require exploiting a live service, side channel on real hardware, or
  any non-consensual target.

## Framing

The purpose is **defensive academic cryptanalysis**: to measure and validate the
hardness assumptions under deployed elliptic-curve cryptography and to inform
post-quantum migration. A validated break helps the world migrate; the *absence*
of one after sustained public effort is itself valuable assurance. Results are
communicated without fear-mongering or overclaiming (RULES.md §Informative).

If a method found here would *generalize* to a deployed curve, it does **not** get
demonstrated against one — it goes through the coordinated-disclosure process in
[`DISCLOSURE.md`](DISCLOSURE.md).
