#!/usr/bin/env python3
"""Fallacy pre-filter for representation-track claims.

This is a PRE-FILTER, not a verdict. Green here does not mean "break confirmed";
it only means the claim is free of the standard self-deceptions and may proceed
to fresh-instance re-execution and human review (RULES.md §Adjudication). Every
check names the exact fallacy it caught so a submitter can fix it.

The fallacies (each has bitten a real DLP "I beat rho" claim):
  1. weak-baseline    - compared against no-negation rho, inflating the ratio.
  2. lucky-run        - a single lucky trial (or best-of-k) vs the required mean.
  3. genericity       - a special / weak curve smuggled in as "generic".
  4. precomp-uncounted- precomputation cost hidden from the total.
  5. wall-clock-only  - timed in seconds (hardware-dependent), no op count.
  6. single-rung      - one instance dressed as an exponent claim.

Consumes a claim manifest (JSON). Pure standard library.

Usage:
  python3 tools/adjudicate/fallacy_checks.py claim.json
  python3 tools/adjudicate/fallacy_checks.py --selftest
"""
from __future__ import annotations

import json
import sys

# Canonical baselines (mirrors conventions.json). Arena is free-negation, so the
# honest "par" is the negation-map optimum; the representation control is pinned
# to negation-map-only rho on generic curves (never a GLV control).
NEG_OPTIMUM_RATIO = 0.8862269254527580   # sqrt(pi n /4) / sqrt(pi n /2) = 1/sqrt2
MIN_TRIALS = 8
MIN_RUNGS = 3


def _fail(name, msg):
    return {"check": name, "pass": False, "fallacy": name, "message": msg}


def _ok(name, msg=""):
    return {"check": name, "pass": True, "message": msg}


def check_baseline(claim):
    """The claim's own rho baseline must not be weaker than the negation-map
    optimum. A submitter who benchmarks against plain (no-negation) rho gets a
    free sqrt(2) that is not an algorithmic gain."""
    b = claim.get("baseline", {})
    ratio = b.get("baseline_ratio_to_rho")
    if b.get("uses_negation_map") is False:
        return _fail("weak-baseline", "baseline disables the free negation map; "
                     "the arena/control baseline must include it (par = 0.886x).")
    if ratio is not None and ratio > NEG_OPTIMUM_RATIO + 0.02:
        return _fail("weak-baseline", f"baseline ratio {ratio} is weaker than the "
                     f"negation-map optimum {NEG_OPTIMUM_RATIO:.4f}; recompute the "
                     "control with negation before claiming a speedup.")
    if b.get("uses_glv") or b.get("uses_endomorphism"):
        return _fail("weak-baseline", "control uses a GLV/endomorphism boost; on "
                     "certified-generic curves (j not in {0,1728}) there is no cheap "
                     "endomorphism, so a GLV control manufactures phantom headroom.")
    return _ok("weak-baseline")


def check_lucky_run(claim):
    """A break must be a mean over trials, not a lucky single run (rho's collision
    time has ~40% of single trials below its mean)."""
    m = claim.get("measurement", {})
    if m.get("statistic") in ("best", "min", "best-of"):
        return _fail("lucky-run", "score is a best-of / minimum; the leaderboard "
                     "quantity is the MEAN over trials.")
    t = m.get("trials")
    if t is not None and t < MIN_TRIALS:
        return _fail("lucky-run", f"only {t} trial(s); need >= {MIN_TRIALS} for a "
                     "mean that is not luck (single-run variance ~50%).")
    return _ok("lucky-run")


def check_genericity(claim):
    """The instance must be certified-generic (prime order, n != p, large MOV
    embedding degree, j not in {0,1728}) — else a 'win' is just a weak curve."""
    g = claim.get("genericity", {})
    needed = ["prime_order", "non_anomalous", "large_embedding_degree", "j_not_special"]
    missing = [k for k in needed if not g.get(k)]
    if missing:
        return _fail("genericity", "instance not certified generic; failing/absent: "
                     + ", ".join(missing) + " (run tools/verify_instance.sage).")
    return _ok("genericity")


def check_precomp(claim):
    """Any precomputation must be folded into the total, amortized per target, and
    respect the CGK space*time^2 >= n floor for a fixed generator."""
    c = claim.get("cost", {})
    if c.get("has_precomputation") and not c.get("precomputation_in_total"):
        return _fail("precomp-uncounted", "a precomputation phase exists but is not "
                     "included in the reported total; charge it (amortized per target).")
    st2 = c.get("space_times_time_squared_over_n")
    if st2 is not None and st2 < 0.5:
        return _fail("precomp-uncounted", f"space*time^2/n = {st2} < ~1 violates the "
                     "CGK preprocessing lower bound; the accounting is missing cost.")
    return _ok("precomp-uncounted")


def check_units(claim):
    """The headline cost must be counted operations (group ops or field ops), not
    wall-clock seconds alone."""
    c = claim.get("cost", {})
    unit = (c.get("unit") or "").lower()
    if unit in ("s", "sec", "seconds", "ms", "wall", "wall-clock", "time"):
        return _fail("wall-clock-only", f"cost unit '{unit}' is hardware-dependent; "
                     "report counted group/field ops (wall-clock may accompany, not replace).")
    if not unit:
        return _fail("wall-clock-only", "no cost unit declared; must be group_ops or field_ops.")
    return _ok("wall-clock-only")


def check_rungs(claim):
    """A BREAK is an exponent across >= 3 ladder rungs; a single instance is an
    anomaly, not a claim."""
    if claim.get("claim_type") != "break":
        return _ok("single-rung", "not a break claim (record/measurement); ladder not required.")
    rungs = claim.get("ladder", {}).get("rungs", [])
    if len(rungs) < MIN_RUNGS:
        return _fail("single-rung", f"break claim has {len(rungs)} rung(s); need "
                     f">= {MIN_RUNGS} for an exponent (see exponent_fit.py).")
    return _ok("single-rung")


CHECKS = [check_baseline, check_lucky_run, check_genericity, check_precomp,
          check_units, check_rungs]


def run(claim):
    results = [fn(claim) for fn in CHECKS]
    passed = all(r["pass"] for r in results)
    return {
        "all_pass": passed,
        "note": ("pre-filter passed: routes to fresh-instance re-execution + human "
                 "review. NOT a break confirmation." if passed else
                 "pre-filter caught a fallacy; fix and resubmit."),
        "results": results,
    }


def _selftest():
    ok = True

    def expect(name, cond):
        nonlocal ok
        print(f"  [{'ok' if cond else 'FAIL'}] {name}")
        ok = ok and cond

    clean = {
        "claim_type": "break",
        "baseline": {"uses_negation_map": True, "baseline_ratio_to_rho": 0.80,
                     "uses_glv": False},
        "measurement": {"statistic": "mean", "trials": 32},
        "genericity": {"prime_order": True, "non_anomalous": True,
                       "large_embedding_degree": True, "j_not_special": True},
        "cost": {"unit": "field_ops", "has_precomputation": True,
                 "precomputation_in_total": True,
                 "space_times_time_squared_over_n": 1.0},
        "ladder": {"rungs": [{"bits": 24}, {"bits": 28}, {"bits": 32}]},
    }
    expect("clean claim passes pre-filter", run(clean)["all_pass"])

    def broken(mutate):
        import copy
        c = copy.deepcopy(clean)
        mutate(c)
        return run(c)

    expect("no-negation baseline caught",
           any(r["fallacy"] == "weak-baseline" for r in
               broken(lambda c: c["baseline"].__setitem__("uses_negation_map", False))["results"] if not r["pass"]))
    expect("GLV control caught",
           any(r.get("fallacy") == "weak-baseline" for r in
               broken(lambda c: c["baseline"].__setitem__("uses_glv", True))["results"] if not r["pass"]))
    expect("best-of caught",
           any(r.get("fallacy") == "lucky-run" for r in
               broken(lambda c: c["measurement"].__setitem__("statistic", "best"))["results"] if not r["pass"]))
    expect("few trials caught",
           not broken(lambda c: c["measurement"].__setitem__("trials", 2))["all_pass"])
    expect("weak curve caught",
           any(r.get("fallacy") == "genericity" for r in
               broken(lambda c: c["genericity"].__setitem__("prime_order", False))["results"] if not r["pass"]))
    expect("uncounted precomp caught",
           any(r.get("fallacy") == "precomp-uncounted" for r in
               broken(lambda c: c["cost"].__setitem__("precomputation_in_total", False))["results"] if not r["pass"]))
    expect("CGK violation caught",
           not broken(lambda c: c["cost"].__setitem__("space_times_time_squared_over_n", 0.01))["all_pass"])
    expect("wall-clock-only caught",
           any(r.get("fallacy") == "wall-clock-only" for r in
               broken(lambda c: c["cost"].__setitem__("unit", "seconds"))["results"] if not r["pass"]))
    expect("single-rung break caught",
           any(r.get("fallacy") == "single-rung" for r in
               broken(lambda c: c["ladder"].__setitem__("rungs", [{"bits": 40}]))["results"] if not r["pass"]))

    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv):
    if len(argv) > 1 and argv[1] == "--selftest":
        return _selftest()
    if len(argv) < 2:
        print(__doc__)
        return 2
    claim = json.loads(open(argv[1], encoding="utf-8").read())
    res = run(claim)
    print(json.dumps(res, indent=2))
    return 0 if res["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
