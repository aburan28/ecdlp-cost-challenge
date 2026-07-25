"""Semaev summation-polynomial index calculus for prime-field ECDLP — the
canonical sub-√n CANDIDATE, implemented as an honest NEGATIVE-RESULT probe.

THEORY (why this is the right thing to measure).
  Index calculus via Semaev summation polynomials is the only known
  asymptotically-sub-√n path for ECDLP. It works by decomposing a target point
  R into m factor-base points P_1+…+P_m, which is possible iff the x-coordinates
  satisfy the (m+1)-th summation polynomial S_{m+1}(x_1,…,x_m,x_R)=0.

  BUT sub-√n here is conditional on the FIELD DEGREE. On an EXTENSION field
  E(F_{q^n}) (n≥3) the single F_{q^n}-equation Weil-restricts to a *square*
  system of n equations in m·n unknowns over F_q, solved by a Gröbner basis
  whose cost yields the sub-√n exponent (Gaudry/Diem). On a PRIME field E(F_p)
  (n=1) there is no Weil restriction: S_{m+1} is ONE under-determined equation in
  m unknowns, so there is no square system for Gröbner, and the only method is
  the "fix m−1 variables, solve for the last" SEARCH. That search costs Θ(n)
  field ops (α≈1) — *worse* than Pollard rho (α=0.5).

  This module implements that m=2 search on the prime-field instances so the
  meter can MEASURE the negative result: the canonical sub-√n candidate is not
  sub-√n on prime fields. The metered field-op count should fit α≈1.

ALGORITHM (m=2, factor base = points with x ∈ [0,B), B≈√p).
  S_3(x1,x2,x3) = (a − (x1x2+x1x3+x2x3))^2 − 4(x1+x2+x3)(x1x2x3+b) = 0
  (derived from collinearity of P1+P2+P3=O on y²=x³+ax+b). For a target
  R (x_R), R = ε1·P1 + ε2·P2  ⇔  S_3(x1,x2,x_R)=0. Treating x2 as the unknown,
  S_3 is quadratic in x2:
      α2·x2² + α1·x2 + α0 = 0,
      α2 = (x1−x_R)²,
      α1 = −2(x1+x_R)(a + x1·x_R) − 4b,
      α0 = (a − x1·x_R)² − 4(x1+x_R)b.
  For each factor-base x1, solve the quadratic (counted field ops), and if a root
  x2 is itself in the factor base, a relation is found. The signs ε1,ε2 are
  recovered by checking which of the four ±(P1)±(P2) combos sums to R.

  Relations: ε1·c_{x1} + ε2·c_{x2} − b·k ≡ a  (mod n),  with R = a·G + b·Q,
  c_x = log_G(P_x) unknown, k = log_G(Q) the target. Collect until the
  (|F|+1)-unknown system over Z/nZ (n prime ⇒ a field) has full rank, then read
  k. (Linear algebra over Z/nZ is off-F_p, so it is NOT a counted field op —
  only the F_p arithmetic in setup + decomposition is scored, which is exactly
  the index-calculus field-op cost we want to measure.)

Everything F_p-algebraic routes through the metered `E.F` so b1 is honest.
"""
import math

from counted_curve import IDENTITY


# ----------------------------- counted F_p helpers --------------------------

def _pow_fq(base, e):
    """Square-and-multiply in the metered field. `base` is an Fp; returns Fp.
    Counts ~popcount(e) muls + bitlen(e) sqrs."""
    F = base.F
    r = F.one()
    b = base
    while e > 0:
        if e & 1:
            r = r * b            # counted mul
        b = b.sqr()              # counted sqr
        e >>= 1
    return r


def _sqrt_fq(z):
    """Tonelli–Shanks in the metered field. Returns Fp or None (non-residue)."""
    F = z.F
    p = F.p
    if z.is_zero():
        return F.zero()
    # Fast path p ≡ 3 mod 4.
    if p % 4 == 3:
        r = _pow_fq(z, (p + 1) // 4)
        return r if (r.sqr() == z) else None
    # General Tonelli–Shanks.
    q, s = p - 1, 0
    while q % 2 == 0:
        q //= 2
        s += 1
    # Find a non-residue g.
    g_int = 2
    while True:
        g = F(g_int)
        if _pow_fq(g, (p - 1) // 2).v != 1:   # non-residue ⇒ == p−1
            break
        g_int += 1
    m = s
    c = _pow_fq(g, q)
    t = _pow_fq(z, q)
    r = _pow_fq(z, (q + 1) // 2)
    while t.v != 1:
        # find least i, 0<i<m, with t^(2^i)=1
        i, t2 = 0, t
        while t2.v != 1:
            t2 = t2.sqr()
            i += 1
        b = _pow_fq(c, 1 << (m - i - 1))
        m = i
        c = b.sqr()
        t = t * c
        r = r * b
    return r if (r.sqr() == z) else None


# ----------------------------- index calculus --------------------------------

def solve(E, G, Q, n):
    F = E.F
    p = F.p
    ca = E.a           # Fp — curve coefficient (renamed to avoid clash with the
    cb = E.b           # Fp — walk scalar `a`/`b` used in relation collection)
    xQ = Q.x           # Fp

    # Factor-base size. The decomposition SEARCH is Θ(n) field ops for ANY FIXED
    # |F| (decomp prob |F|²/2p × scan width |F| × relations ~|F|log ⇒ |F|
    # cancels), so a FIXED, small |F| gives the cleanest Θ(n) trend with trivial
    # LA (Θ(|F|³) = const). A growing |F| would mask the exponent with |F|-dependent
    # overhead (the relation count and LA scale with |F|), so we fix it. 50 is
    # large enough to connect the relation graph, small enough that LA is instant.
    target_N = 50
    B = 2 * target_N

    # ---- build factor base: x ∈ [0,B) on the curve; cache y (Fp) by x.v ----
    fb_y = {}          # x (int) -> y (Fp)
    fb_xs = []         # ordered x-values (ints)
    xR = F.zero()      # scratch
    for xv in range(B):
        X = F(xv)
        z = X.sqr() * X + ca * X + cb           # x³ + a x + b   (1 sqr + 2 mul)
        y = _sqrt_fq(z)                       # counted
        if y is not None:
            fb_y[xv] = y
            fb_xs.append(xv)
    fb_set = set(fb_xs)
    idx = {xv: i for i, xv in enumerate(fb_xs)}   # x -> column index
    N = len(fb_xs)

    if N < 4:
        # Factor base too small to connect; fall back to BSGS-style safety.
        return _fallback_bsgs(E, G, Q, n)

    # ---- relation collection + sparse linear system over Z/nZ -------------
    # Unknowns: c_x (N) and k (1). Row: col[x1]+=ε1, col[x2]+=ε2, col[k]-=b = a.
    # We also fold in the anchor log_G(G)=1 implicitly via the RHS a of b=0 rows.
    rows = []   # each: (dict col->coeff, rhs)

    def try_decompose(R):
        """Find (x1, x2, eps1, eps2) with eps1*P(x1)+eps2*P(x2) == R.
        Searches x1 over the factor base; solves the S_3 quadratic for x2.
        Returns the relation tuple or None."""
        xr = R.x                          # Fp
        for x1v in fb_xs:
            X1 = F(x1v)
            # α2 = (x1 − x_R)²
            d = X1 - xr
            if d.is_zero():
                continue
            a2 = d.sqr()                  # counted sqr
            # x1·x_R
            x1xr = X1 * xr                # counted mul
            # α1 = −2(x1+x_R)(a + x1·x_R) − 4b
            s = X1 + xr
            a1 = (s * (ca + x1xr)) * F(-2) - cb * F(4)     # 2 mul (counted) + free adds
            # α0 = (a − x1·x_R)² − 4(x1+x_R)b
            u = ca - x1xr
            a0 = u.sqr() - (s * cb) * F(4)               # 1 sqr + 1 mul (counted)
            # discriminant α1² − 4 α2 α0
            disc = a1.sqr() - (a2 * a0) * F(4)           # 1 sqr + 1 mul (counted)
            sq = _sqrt_fq(disc)                          # counted
            if sq is None:
                continue
            # roots x2 = (−α1 ± sq) / (2 α2)
            inv2a2 = (a2 * F(2)).inv()                   # counted mul + inv
            for root in ((F(0) - a1 + sq) * inv2a2, (F(0) - a1 - sq) * inv2a2):
                x2v = root.v
                if x2v in fb_set and x2v != x1v:
                    # Determine signs by checking the four ± combos sum to R.
                    P1 = E.point(x1v, fb_y[x1v].v)
                    P2 = E.point(x2v, fb_y[x2v].v)
                    nP1 = E.neg(P1)
                    nP2 = E.neg(P2)
                    for A, e1 in ((P1, 1), (nP1, -1)):
                        for Bp, e2 in ((P2, 1), (nP2, -1)):
                            if E.add(A, Bp) == R:        # counted add (×≤4)
                                return (x1v, x2v, e1, e2)
        return None

    # RNG (deterministic from p, so the field-op count is reproducible).
    seed = (p * 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    def nxt():
        nonlocal seed
        seed = (seed + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        z = seed
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
        return z ^ (z >> 31)

    # ---- jump table for an additive walk R_{t+1} = R_t + J_{r(R_t)} ---------
    # This forms random-looking a·G + b·Q points ONE CHEAP ADD per step (≈4
    # field ops) instead of a full scalar_mul (~log n ops) per attempt, so the
    # counted cost is the decomposition search, not R-formation overhead.
    RW = 32                                  # r-adding partitions (Teske mixing)
    jumps = []                               # (Jpoint, u, v)  with J = u·G + v·Q
    for _ in range(RW):
        u = 1 + nxt() % (n - 1)
        v = 1 + nxt() % (n - 1)
        jumps.append((E.add(E.scalar_mul(u, G), E.scalar_mul(v, Q)), u, v))

    # ---- relation collection via the additive walk ---------------------------
    # Each walk step is 1 counted add; we then try to decompose the new R.
    # Relation: e1·c_{x1} + e2·c_{x2} − b·k ≡ a (mod n)  (R = a·G + b·Q =
    # (a + b·k)·G = e1·P1 + e2·P2 = (e1·c1 + e2·c2)·G).  Collect until the
    # (N+1)-unknown system over Z/nZ determines k. LA is off-F_p (free in b1).
    rels = []
    # expected steps ≈ p·log/|F| (decomp prob |F|²/2p, need ~|F|·log relations);
    # the |F| cancels so the search is Θ(n) field ops for any |F|.
    expected = max(8 * N, int(4 * p * math.log(N + 2) / max(N, 1)))
    cap = 8 * expected + 2000
    R, a, b = G, 1, 0                       # start walk at G (a=1, b=0)
    steps = 0
    while steps < cap:
        r = R.x.v % RW
        Jp, ju, jv = jumps[r]
        R = E.add(R, Jp)                    # counted add (the walk step)
        a = (a + ju) % n
        b = (b + jv) % n
        steps += 1
        dec = try_decompose(R)
        if dec is None:
            # periodically re-seed the walk to keep points well-mixed
            if steps % (4 * N + 16) == 0:
                ar = 1 + nxt() % (n - 1)
                br = 1 + nxt() % (n - 1)
                R = E.add(E.scalar_mul(ar, G), E.scalar_mul(br, Q))
                a, b = ar, br
            continue
        x1v, x2v, e1, e2 = dec
        rels.append((idx[x1v], idx[x2v], e1 % n, e2 % n, a % n, b % n))
        if len(rels) >= N + 4 and (len(rels) % max(1, N // 2) == 0 or len(rels) >= 2 * N):
            k = _solve_system(rels, N, n)
            if k is not None:
                return k % n

    k = _solve_system(rels, N, n)
    if k is not None:
        return k % n
    # rank-deficient (graph not connected within cap); fall back to BSGS.
    return _fallback_bsgs(E, G, Q, n)


# --------------------- Z/nZ linear algebra (off-F_p, free) ------------------

def _solve_system(rels, N, n):
    """Dense mod-n Gaussian elimination over Z/nZ (n prime ⇒ field). Unknowns
    are c_0..c_{N-1} (factor-base logs) and k (column N); rhs is column N+1.
    Each relation row: e1·c_{i1} + e2·c_{i2} − b·k ≡ a (mod n). Returns k if the
    system determines it (full rank N+1 with a pivot on column N), else None."""
    import numpy as np
    rows = len(rels)
    if rows < N + 1:
        return None
    M = np.zeros((rows, N + 2), dtype=np.int64)
    for i, (c1, c2, e1, e2, a, b) in enumerate(rels):
        M[i, c1] = e1
        M[i, c2] = e2
        M[i, N] = (-b) % n
        M[i, N + 1] = a
    prow = 0
    piv_cols = []
    for col in range(N + 1):
        if prow >= rows:
            break
        nz = np.nonzero(M[prow:, col])[0]
        if len(nz) == 0:
            continue
        sw = prow + int(nz[0])
        if sw != prow:
            M[[prow, sw]] = M[[sw, prow]]
        inv = pow(int(M[prow, col]), -1, n)
        piv = (M[prow] * inv) % n
        piv[col] = 1
        factor = M[:, col].copy()                 # original column values
        M = (M - np.outer(factor, piv)) % n       # eliminate col from every row
        M[prow] = piv                             # restore the normalised pivot row
        piv_cols.append(col)
        prow += 1
    if prow < N + 1 or N not in piv_cols:
        return None
    r = piv_cols.index(N)
    return int(M[r, N + 1]) % n


# ----------------------------- fallback (safety) -----------------------------

def _fallback_bsgs(E, G, Q, n):
    """Deterministic BSGS so the meter always gets a valid k if index calculus
    hits a degenerate factor base. Counted, but only reached on tiny/odd cases."""
    m = math.isqrt(n) + 1
    table = {}
    R = IDENTITY
    for j in range(m + 1):
        if R not in table:
            table[R] = j
        R = E.add(R, G)
    stride = E.neg(E.scalar_mul(m, G))
    R = Q
    for i in range(m + 1):
        j = table.get(R)
        if j is not None:
            return (i * m + j) % n
        R = E.add(R, stride)
    return None
