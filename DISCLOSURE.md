# DISCLOSURE.md — coordinated disclosure policy

**Entrenched** (RULES.md §Amendments): amendable only to become *stricter*. Aligned
with ISO/IEC 29147 (vulnerability disclosure) and ISO/IEC 30111 (handling), and
CERT/CC coordination practice.

## Why this exists

The intake that rewards a First-Blood solve with an **open PR** (recovered `k` +
writeup, world-readable in forks, the GitHub Archive, and CI logs the instant it
opens) is itself the disclosure hazard. The actor most likely to defect — a
credit-seeker who *wants* the break public — is exactly the one a self-attested
"is this sensitive?" checkbox trusts. So routing is by an **objective trigger**,
not a checkbox.

## Routing (NORMATIVE)

- **Small toy solves** (arena tiers, and First-Blood instances below the private
  threshold) may use the normal public `submissions/` PR flow.
- **Private channel required** for: any solve on an instance where honest generic
  work is infeasible (**bit-size threshold: ≥ 112 bits**), **and** any non-generic
  / structural claim regardless of size. Use a **GitHub private security advisory**
  or PGP-signed mail to the coordinator (key + address below). `verify_first_blood.py`
  confirms `k·G == Q` privately; the board shows **"CLAIMED — under review"** with
  the method redacted. A CI bot minimizes/auto-closes any public PR touching a
  high-bit instance and redirects here.

## Handling a plausibly-generalizing result

If the panel judges (with a Scale-Test-backed assessment) that a method **would
generalize to a deployed curve**:

1. **Embargo** with a hard **auto-expiring clock (default 90 days)** — a dead-man's
   switch so an embargo is never indistinguishable from suppression.
2. **Staged notification**, fired only *after* the panel ratifies "plausibly
   generalizes": CFRG/IRTF, SECG/Certicom, then affected library maintainers and
   vendors — so the program neither cries wolf on a non-generalizing toy solve nor
   buries a real one.
3. **No live-target exploitation**, ever. The method is documented and reproduced on
   *generated* instances only.
4. Coordinated publication at embargo end (or earlier by mutual agreement).

## Scope

Only generated/retired, certified-generic instances are ever in play (see
[`SCOPE.md`](SCOPE.md)). Deployed curves are categorically excluded and
machine-enforced.

## Contact

- Coordinator: see [`GOVERNANCE.md`](GOVERNANCE.md) (named, with a documented recusal
  path).
- Private report: open a GitHub **Security Advisory** on the repo, or email the
  coordinator's PGP-signed address listed in `SECURITY.md`.
- Do **not** open a public issue or PR for anything in the private-channel category.
