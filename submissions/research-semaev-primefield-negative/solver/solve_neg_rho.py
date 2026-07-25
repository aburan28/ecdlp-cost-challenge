"""Negation-map, full-memory parallel-style Pollard rho for the representation track.

This is the representation-track analogue of the arena's shipped generic solver,
but written against the *metered* curve (`counted_curve.Curve` over a
`CountedField`) so every field mul/sqr/inv is scored. It is a real
representation-level computation (it manipulates coordinates, not opaque tokens),
and it is the strongest *generic* move available on a prime-field curve:

  * Pollard rho optimum (no neg map):  √(πn/2) ≈ 1.2533·√n group ops
  * negation-map rho optimum:          √(πn/4) ≈ 0.8866·√n group ops   (√2 fewer)
  * generic floor with free negation:  √(n/2)   ≈ 0.7071·√n             (Shoup)

Because `neg` is FREE on a curve (−P = (x, −y)) and the counted meter charges only
mul/sqr/inv, the negation map's √2 is legitimate here exactly as in the arena. With
memory unscored we store *every* canonical class {±P} (θ = 1) and detect the
collision the instant it happens, deleting the distinguished-point tail.

What this is NOT: a sub-√n (α<0.5) algorithm. Shoup's generic-group bound floors
the *expected* count at √(n/2) for any representation-blind method, and rho — even
with the negation map — is Θ(√n). So the meter should fit α≈0.5 with a constant c
noticeably below the BSGS reference (≈6): a constant-factor speedup over plain
rho / BSGS, not an asymptotic one. A genuine sub-√n result on a generic prime
field is an open problem and would have to come from a non-generic
(representation-exploiting) attack; this module is the honest generic ceiling
against which such an attack is measured.

Deterministic: the walk is seeded from the public instance (n, p) so the field-op
count is a fixed, reproducible function of the instance — the meter re-runs the
solver and gets the same number.
"""
import hashlib

from counted_curve import IDENTITY

R = 64          # r-adding-walk partitions (Teske: ≳20 ⇒ near-ideal mixing)
MBITS = 10      # bit-length of jump coefficients (small ⇒ cheap counted setup)


class _SplitMix64:
    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFFFFFFFFFF

    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
        return z ^ (z >> 31)

    def below(self, m):
        return self.next() % m


def _seed_from(n, p):
    h = hashlib.sha256(b"neg-rho|" + n.to_bytes(32, "little") + p.to_bytes(64, "little")).digest()
    return int.from_bytes(h[:8], "little")


def _canon(E, P, a, b, n):
    """Canonical representative of {±P}: the one with smaller y (as an int).
    Returns (rep, a, b) with coefficients negated mod n if we flipped."""
    negP = E.neg(P)
    if negP.y.v < P.y.v:
        return negP, (-a) % n, (-b) % n
    return P, a, b


def solve(E, G, Q, n):
    F = E.F
    rng = _SplitMix64(_seed_from(n, F.p))
    mbits = min(MBITS, max(8, E.F.p.bit_length() - 1))
    cmax = 1 << mbits

    # --- jump table J_r = u_r·G + v_r·Q, small coefficients via shared ladders ---
    pl = [G]                      # pl[j] = 2^j · G
    ql = [Q]                      # ql[j] = 2^j · Q
    for j in range(1, mbits):
        pl.append(E.double(pl[-1]))
        ql.append(E.double(ql[-1]))

    def combine(ladder, e):
        acc = None
        for j, t in enumerate(ladder):
            if (e >> j) & 1:
                acc = t if acc is None else E.add(acc, t)
        return acc

    ju = [0] * R
    jv = [0] * R
    jtok = [None] * R
    for r in range(R):
        u = 1 + rng.below(cmax - 1)
        v = 1 + rng.below(cmax - 1)
        jtok[r] = E.add(combine(pl, u), combine(ql, v))
        ju[r] = u
        jv[r] = v

    # --- one starting point a0·G + b0·Q (full-range for randomness) ---
    a0 = 1 + rng.below(n - 1)
    b0 = 1 + rng.below(n - 1)
    cur = E.add(E.scalar_mul(a0, G), E.scalar_mul(b0, Q))
    a, b = a0, b0
    cur, a, b = _canon(E, cur, a, b, n)

    # --- full-memory negation-map walk (θ = 1) ---
    # Table keyed by x-coordinate (canonical for {±P}); store (a, b, point).
    seen = {cur.x: (a, b, cur)}

    while True:
        r = cur.x.v % R
        nxt = E.add(cur, jtok[r])
        na = (a + ju[r]) % n
        nb = (b + jv[r]) % n
        nxt, na, nb = _canon(E, nxt, na, nb, n)

        prev = seen.get(nxt.x)
        if prev is not None:
            a2, b2, P2 = prev
            if P2 == nxt:
                # same point: (na-a2)G = (b2-nb)Q  ⇒  k = (na-a2)/(b2-nb)
                db = (b2 - nb) % n
                if db != 0:
                    return ((na - a2) * pow(db, -1, n)) % n
                # db == 0: fruitless return — escape with a doubling
            else:
                # P2 == -nxt: (na+a2)G = -(nb+b2)Q  ⇒  k = -(na+a2)/(nb+b2)
                db = (nb + b2) % n
                if db != 0:
                    return ((-(na + a2)) * pow(db, -1, n)) % n
                # fruitless (negation class re-entered with cancelling coeffs)
            # escape: double the current rep, stay canonical, re-insert
            esc = E.double(nxt)
            ea = (na + na) % n
            eb = (nb + nb) % n
            esc, ea, eb = _canon(E, esc, ea, eb, n)
            pre = seen.get(esc.x)
            if pre is not None:
                a3, b3, P3 = pre
                if P3 == esc:
                    db2 = (b3 - eb) % n
                    if db2 != 0:
                        return ((ea - a3) * pow(db2, -1, n)) % n
                else:
                    db2 = (eb + b3) % n
                    if db2 != 0:
                        return ((-(ea + a3)) * pow(db2, -1, n)) % n
            else:
                seen[esc.x] = (ea, eb, esc)
            cur, a, b = esc, ea, eb
            continue

        seen[nxt.x] = (na, nb, nxt)
        cur, a, b = nxt, na, nb
