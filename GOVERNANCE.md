# GOVERNANCE.md

How decisions are made, who adjudicates, and the operational runbooks that a
credible multi-party challenge needs. The Certicom ECC and RSA Factoring challenges
earned their authority from a named body verifying solves on retired instances;
IACR artifact badges from independent reproduction; ISO/IEC 29147 from a disclosure
policy committed *before* an incident. This program earns authority the same way.

## Current posture: honest N = 1

There is presently **one maintainer** (`@aburan28`), who is also the most active
solver (holds the 80-bit solve and a live rho run). That is a conflict, and the
honest posture is to **state it**, not to advertise a panel that does not exist. A
fake 2-of-N panel is worse for credibility than "single maintainer, checks
enforced." Escrowed bounties and representation-track BREAK adjudication (Phase 3)
**do not launch until ≥ 2 independent, vetted panelists exist.**

**Maintainer-vetting standard** (so the second seat is a genuine trust expansion,
not a friend): a panelist must (a) be a named individual with a public track record
in DLP/ECC cryptanalysis, (b) have no undisclosed stake in a pending claim, and
(c) accept the recusal rule below in writing.

## Recusal — enforced by permissions, not prose

A "recused" owner who still holds merge rights on the PR that records a decision has
*laundered* self-adjudication. Recusal is a technical access change: adjudicated
merges route through a **panel-controlled team**, and the recusal is published as an
auditable permission change on the PR. Anyone who authored or has a stake in a claim
recuses from adjudicating it.

## Branch protection (Phase 0 — do this now)

Every CI guard is advisory until branch protection is on. Required setup on `main`:

```
# Requires admin on the repo.
gh api -X PUT repos/aburan28/ecdlp-cost-challenge/branches/main/protection \
  -H "Accept: application/vnd.github+json" \
  -f 'required_status_checks[strict]=true' \
  -f 'required_status_checks[contexts][]=build' \
  -f 'required_status_checks[contexts][]=editable-paths guard' \
  -f 'required_status_checks[contexts][]=correctness (sandboxed harness)' \
  -f 'required_status_checks[contexts][]=first-blood submissions' \
  -f 'required_status_checks[contexts][]=standardization' \
  -f 'enforce_admins=true' \
  -f 'required_pull_request_reviews[required_approving_review_count]=1' \
  -f 'required_pull_request_reviews[require_code_owner_reviews]=true' \
  -f 'restrictions=' -f 'required_linear_history=true'
```

Also enable **require signed commits**. `CODEOWNERS` already assumes code-owner
review is on.

## Amendments

Per RULES.md §Amendments: a correctness/security **hotfix fast-path** (PATCH,
maintainer may land under the security policy) vs. a metric-semantics **slow-path**
(MAJOR, requires an RFC issue tagged `rfc` and, once the panel exists, ratification
by a majority with the proposer recused). Entrenched clauses (SCOPE, DISCLOSURE) may
be amended only to become stricter.

## Incentives (Phase 3, panel-gated)

Structured so honesty is never the losing move:

- Micro-bounty per **validated arena record** (CI-generated, memory-classed).
- Fixed bounty per **capped-but-real measurement** (tier B).
- **Fixed bounty per reproducible killed hypothesis** — negatives are paid, because
  they are the program's actual output.
- A large **third-party-escrowed** moonshot prize, released only on (1) reproduction
  on *fresh* referee-generated instances, (2) a signed `TotalCost < rho` audit, and
  (3) documented disclosure-policy compliance on generated instances only. The
  "claw-back-free" promise applies to honest negatives, never to disclosure
  violations.

Following RSA's tiered-cash precedent but correcting its perverse incentive: paying
only for the win leaves the program's real outputs (records + nulls) unpaid.

## Attribution & citability

- [`LICENSE`](LICENSE) Apache-2.0 (patent grant); writeups CC-BY-4.0;
  [`CITATION.cff`](CITATION.cff) for citation.
- A **single Zenodo concept-DOI with versioned releases** (not per-submission —
  per-submission minting invites DOI-farming). The Zenodo webhook is **gated** so no
  representation-track / `recovers_k` artifact auto-mints an immutable DOI before
  disclosure review. Every DOI record embeds a scope banner ("constant-factor arena
  record, floored at 0.707× by Shoup — NOT a sub-rho break").

## Instance-regeneration runbook (Phase 0)

The legacy First-Blood instances leak `k` (SECURITY.md). Regeneration is an
**owner ceremony** — it moots the existing 80-bit solve and its integrity depends on
who runs it, so it is not bundled into an infra PR. Steps:

1. Derive each curve rigidly: `python3 tools/derive_instance.py derive "<public-beacon-preimage>" <bits>`, then run `tools/verify_instance.sage` and advance `curve_index` to the smallest index with prime order / large MOV / non-anomalous.
2. Mint the target with `derive_instance.mint_target(...)` (k from `os.urandom`, **never printed or stored**); publish only `Q`.
3. A launch gate must assert the generator **cannot** reproduce `Q` (no seed → k path).
4. Retire the compromised instances and the solves built on them; announce the reset.

## Coordinator

Disclosure coordinator: `@aburan28` (until the panel exists), with the recusal path
above. PGP key/address to be published in `SECURITY.md` before the private channel
is advertised.
