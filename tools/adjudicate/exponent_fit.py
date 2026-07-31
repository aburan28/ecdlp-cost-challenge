#!/usr/bin/env python3
"""Exponent-across-the-ladder adjudicator for representation-track BREAK claims.

A "faster than rho" claim is never a single instance: it is an *exponent* on a
scaling ladder. This tool takes a claim's measured cost at >=3 rungs and decides
whether it clears the bar for BREAK-ELIGIBLE (which only *unlocks* human review —
it never confirms a break; see RULES.md and tools/adjudicate/fallacy_checks.py).

The bar (RULES.md §Break):
  1. cost ~= c * n^alpha with the UPPER 95% CI bound of alpha < 0.5, and
  2. a curvature / lack-of-fit test that rejects sub-exponential MASQUERADE
     (an L(1/2) index-calculus curve has local slope < 0.5 over a short toy
     lever arm yet loses to rho at every deployed size), and
  3. the claim beats an absolute rho reference at the largest rung.

Model: log2(cost) = alpha * bits + c   (bits = log2 n, so alpha is the exponent
of n). OLS by normal equations; a percentile bootstrap over rungs for the CI; a
quadratic refit for curvature. Pure standard library (math, random). No numpy.

Usage:
  python3 tools/adjudicate/exponent_fit.py rungs.json     # {"rungs":[{bits,cost}], "rho_ref_largest": <ops>}
  python3 tools/adjudicate/exponent_fit.py --selftest
"""
from __future__ import annotations

import json
import math
import random
import sys

BOOTSTRAP = 4000
CI = 0.95
# Sub-exponential masquerade signal: a true power law has CONSTANT consecutive-rung
# slopes in log2(cost)-vs-bits; an L(1/2) curve's slopes decline monotonically.
# Flag when the slope declines by more than this fraction across the ladder AND
# the decline is (mostly) monotone. Scale-free, so it does not depend on the
# absolute size of the quadratic coefficient over a short lever arm.
MASQUERADE_DECLINE = 0.12
MASQUERADE_MONOTONE_FRAC = 0.6


def _ols(xs, ys):
    """Simple linear regression y = a*x + b. Returns (a, b)."""
    n = len(xs)
    sx = sum(xs); sy = sum(ys)
    sxx = sum(x * x for x in xs); sxy = sum(x * y for x, y in zip(xs, ys))
    denom = n * sxx - sx * sx
    if denom == 0:
        return float("nan"), float("nan")
    a = (n * sxy - sx * sy) / denom
    b = (sy - a * sx) / n
    return a, b


def _quad(xs, ys):
    """Quadratic fit y = q*x^2 + a*x + b via 3x3 normal equations. Returns q."""
    n = len(xs)
    S0 = n
    S1 = sum(xs); S2 = sum(x**2 for x in xs)
    S3 = sum(x**3 for x in xs); S4 = sum(x**4 for x in xs)
    T0 = sum(ys); T1 = sum(x*y for x, y in zip(xs, ys))
    T2 = sum(x*x*y for x, y in zip(xs, ys))
    # Solve [[S4,S3,S2],[S3,S2,S1],[S2,S1,S0]] [q,a,b]^T = [T2,T1,T0]^T (Cramer).
    M = [[S4, S3, S2], [S3, S2, S1], [S2, S1, S0]]
    rhs = [T2, T1, T0]
    det = _det3(M)
    if det == 0:
        return float("nan")
    Mq = [[rhs[i]] + M[i][1:] for i in range(3)]
    return _det3(Mq) / det


def _det3(m):
    return (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )


def _percentile(vals, p):
    if not vals:
        return float("nan")
    s = sorted(vals)
    k = (len(s) - 1) * p
    lo = math.floor(k); hi = math.ceil(k)
    if lo == hi:
        return s[int(k)]
    return s[lo] * (hi - k) + s[hi] * (k - lo)


def fit(rungs, rho_ref_largest=None, seed=1234):
    """rungs: list of {bits, cost}. Returns a verdict dict."""
    rungs = [r for r in rungs if r.get("cost", 0) > 0 and r.get("bits", 0) > 0]
    rungs.sort(key=lambda r: r["bits"])
    n = len(rungs)
    out = {"n_rungs": n}
    if n < 3:
        out.update(eligible=False, reason="need >=3 rungs for an exponent claim (single rung = 'anomaly, not a claim')")
        return out

    xs = [float(r["bits"]) for r in rungs]
    ys = [math.log2(float(r["cost"])) for r in rungs]
    alpha, intercept = _ols(xs, ys)

    # Bootstrap over rungs for the alpha CI.
    rng = random.Random(seed)
    idx = list(range(n))
    boots = []
    for _ in range(BOOTSTRAP):
        pick = [rng.choice(idx) for _ in range(n)]
        if len(set(pick)) < 2:
            continue
        bxs = [xs[i] for i in pick]; bys = [ys[i] for i in pick]
        a, _ = _ols(bxs, bys)
        if not math.isnan(a):
            boots.append(a)
    lo = _percentile(boots, (1 - CI) / 2)
    hi = _percentile(boots, 1 - (1 - CI) / 2)

    # Leave-one-rung-out robustness: refit dropping each rung.
    loo = []
    for i in range(n):
        a, _ = _ols(xs[:i] + xs[i + 1:], ys[:i] + ys[i + 1:])
        if not math.isnan(a):
            loo.append(a)

    # Curvature / masquerade: a true power law has constant consecutive-rung slopes;
    # an L(1/2) curve's slopes decline monotonically. Measure both.
    q = _quad(xs, ys)  # reported for context
    slopes = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)
              if xs[i + 1] != xs[i]]
    local_top = slopes[-1] if slopes else float("nan")
    masquerade = False
    decline = 0.0
    if len(slopes) >= 2:
        head = sum(slopes[:2]) / min(2, len(slopes))   # smooth endpoints vs noise
        tail = sum(slopes[-2:]) / min(2, len(slopes))
        mean_slope = sum(slopes) / len(slopes)
        decline = (head - tail) / mean_slope if mean_slope > 0 else 0.0
        n_dec = sum(1 for i in range(len(slopes) - 1) if slopes[i + 1] <= slopes[i] + 1e-12)
        monotone = n_dec >= (len(slopes) - 1) * MASQUERADE_MONOTONE_FRAC
        masquerade = decline > MASQUERADE_DECLINE and monotone

    # Absolute check at the largest rung.
    top = rungs[-1]
    absolute_ok = None
    if rho_ref_largest is not None:
        absolute_ok = float(top["cost"]) < float(rho_ref_largest)

    slope_ok = (not math.isnan(hi)) and hi < 0.5
    eligible = bool(slope_ok and not masquerade and (absolute_ok is not False))

    out.update(
        alpha=round(alpha, 4),
        alpha_ci95=[round(lo, 4), round(hi, 4)],
        loo_alpha_range=[round(min(loo), 4), round(max(loo), 4)] if loo else None,
        curvature_coeff=None if math.isnan(q) else round(q, 5),
        slope_decline_frac=round(decline, 4),
        local_slope_top=None if math.isnan(local_top) else round(local_top, 4),
        masquerade_flag=masquerade,
        absolute_beats_rho_at_top=absolute_ok,
        slope_below_half=slope_ok,
        eligible=eligible,
    )
    if eligible:
        out["reason"] = "BREAK-ELIGIBLE: upper-CI alpha<0.5, no curvature masquerade, absolute<rho at top. Routes to human review; NOT a confirmation."
    elif masquerade:
        out["reason"] = "flagged: sub-exponential MASQUERADE — slope falling (concave), consistent with L(1/2), not a true exponent < 0.5."
    elif not slope_ok:
        out["reason"] = f"not eligible: upper 95% CI of alpha is {out['alpha_ci95'][1]} >= 0.5 (does not clear the Shoup exponent)."
    else:
        out["reason"] = "not eligible: fails the absolute rho check at the largest rung."
    return out


def _selftest():
    import copy
    ok = True

    def approx(name, cond):
        nonlocal ok
        print(f"  [{'ok' if cond else 'FAIL'}] {name}")
        ok = ok and cond

    # 1) True sqrt(n): cost = 1.25 * 2^(bits/2). alpha ~= 0.5, NOT eligible.
    sq = [{"bits": b, "cost": 1.2533 * (2 ** (b / 2))} for b in (24, 28, 32, 36, 40)]
    r1 = fit(copy.deepcopy(sq), rho_ref_largest=1.2533 * 2 ** 20)
    approx(f"sqrt(n) alpha≈0.5 ({r1['alpha']}) -> not eligible", (not r1["eligible"]) and abs(r1["alpha"] - 0.5) < 0.02)

    # 2) Genuine n^0.33 with an absolute win -> eligible.
    cub = [{"bits": b, "cost": 3.0 * (2 ** (0.33 * b))} for b in (24, 28, 32, 36, 40)]
    r2 = fit(copy.deepcopy(cub), rho_ref_largest=1.2533 * 2 ** 20)
    approx(f"n^0.33 alpha≈0.33 ({r2['alpha']}) -> eligible", r2["eligible"] and r2["alpha_ci95"][1] < 0.5)

    # 3) L(1/2)-style masquerade: concave in log-log, low LOCAL slope but not a power law.
    #    cost = 2^( sqrt( c * bits ) ) grows sub-polynomially; local slope keeps falling.
    masq = [{"bits": b, "cost": 2 ** math.sqrt(3.2 * b)} for b in (20, 24, 28, 32, 36, 40)]
    r3 = fit(copy.deepcopy(masq), rho_ref_largest=2 ** 50)
    approx(f"L(1/2) masquerade flagged (curv={r3['curvature_coeff']})", r3["masquerade_flag"] and not r3["eligible"])

    # 4) Single rung -> not a claim.
    r4 = fit([{"bits": 40, "cost": 1000}])
    approx("single rung -> not a claim", not r4["eligible"] and "need >=3" in r4["reason"])

    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv):
    if len(argv) > 1 and argv[1] == "--selftest":
        return _selftest()
    if len(argv) < 2:
        print(__doc__)
        return 2
    doc = json.loads(open(argv[1], encoding="utf-8").read())
    res = fit(doc["rungs"], doc.get("rho_ref_largest"))
    print(json.dumps(res, indent=2))
    return 0 if res.get("eligible") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
