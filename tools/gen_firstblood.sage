# Provenance-rigid First-Blood instance generator (replaces the seed-leaked ones).
#
# Curve is derived RIGIDLY from a public preimage by a first-hit rule, matching
# tools/derive_instance.py byte-for-byte (so `derive_instance.py verify` audits
# the (p,a,b) mapping in pure Python). The secret k is drawn from os.urandom and
# NEVER stored, printed, or returned — only Q = k*G is published, so the discrete
# log is genuinely unknown to everyone, including whoever runs this.
#
# Usage:  sage tools/gen_firstblood.sage <preimage> <bits> <outfile.json>
#
# The crypto predicates (prime order, n!=p, large embedding degree) are enforced
# here via Sage point counting; the cheap ones (prime p, non-singular, j not
# special) match derive_instance.py. curve_index is the smallest index passing
# ALL predicates.
import hashlib, json, os, sys


def H(*parts):
    s = "|".join(str(p) for p in parts)
    return int(hashlib.sha256(s.encode("utf-8")).hexdigest(), 16)


def derive_field(preimage, bits):
    base = (1 << (bits - 1)) | (H(preimage, "field", bits) % (1 << (bits - 1)))
    p = Integer(base) | 1
    while not (p % 4 == 3 and p.is_prime()):
        p += 2
    return p


def derive_ab(preimage, p, index):
    a = Integer(H(preimage, "a", index) % p)
    b = Integer(H(preimage, "b", index) % p)
    return a, b


def cheap_ok(a, b, p):
    if a == 0 or b == 0:
        return False
    if (4 * a**3 + 27 * b**2) % p == 0:
        return False
    return True


def embedding_ok(p, n, bound=500):
    acc = Integer(1)
    for _ in range(1, bound + 1):
        acc = (acc * p) % n
        if acc == 1:
            return False
    return True


def main():
    preimage = sys.argv[1]
    bits = int(sys.argv[2])
    outfile = sys.argv[3]

    p = derive_field(preimage, bits)
    F = GF(p)

    idx = None
    E = None
    n = None
    a = b = None
    for i in range(5000):
        a, b = derive_ab(preimage, p, i)
        if not cheap_ok(a, b, p):
            continue
        E = EllipticCurve(F, [a, b])
        n = Integer(E.order())
        if not n.is_prime():        # prime order only
            continue
        if n == p:                  # anomalous (Smart/SSSA)
            continue
        if not embedding_ok(p, n):  # large MOV embedding degree
            continue
        idx = i
        break
    if idx is None:
        raise RuntimeError(f"no prime-order generic curve within index budget at {bits} bits")

    # Deterministic generator: prime order => every non-identity point generates.
    G = None
    for j in range(10000):
        gx = F(H(preimage, "G", idx, j) % p)
        rhs = gx**3 + a * gx + b
        if not rhs.is_square():
            continue
        gy = rhs.sqrt()
        G = E(gx, gy)
        if not G.is_zero():
            break
    assert G is not None and G.order() == n, "generator search failed"

    # Secret target from OS entropy. k is created, used, and destroyed here; it is
    # never written to disk, printed, or returned. Only Q is published.
    nbytes = (int(n).bit_length() + 7) // 8
    while True:
        k = int.from_bytes(os.urandom(nbytes), "big")
        if 1 <= k < int(n):
            break
    Q = Integer(k) * G
    del k  # discard the discrete log

    Gx, Gy = int(G.xy()[0]), int(G.xy()[1])
    Qx, Qy = int(Q.xy()[0]), int(Q.xy()[1])

    out = {
        "name": "generic-prime-field-ecdlp",
        "encoding": "affine-weierstrass",
        "bits": bits,
        "preimage": preimage,
        "curve_index": idx,
        "p": int(p), "a": int(a), "b": int(b), "n": int(n),
        "Gx": Gx, "Gy": Gy, "Qx": Qx, "Qy": Qy,
        "j_invariant": int(E.j_invariant()),
        "note": ("Provenance-rigid First-Blood instance. Curve (p,a,b,G) is derived "
                 "from the public `preimage` by a first-hit rule (audit with "
                 "`python3 tools/derive_instance.py verify <this file>`); k was drawn "
                 "from os.urandom and DISCARDED, so k is unknown to everyone. Recover "
                 "k by ANY method; verify via k*G == Q. Not scored on the oracle "
                 "counter (not a generic-group computation)."),
    }
    json.dump(out, open(outfile, "w"), indent=2)
    open(outfile, "a").write("\n")
    # public confirmation only — never prints k
    print(f"wrote {outfile}: {int(p).bit_length()}-bit prime-order curve, "
          f"curve_index={idx}, embedding degree > 500, j={E.j_invariant()}")
    print(f"  sanity: n*G==O:{(n*G).is_zero()}  n*Q==O:{(n*Q).is_zero()}  Q on curve:{Q in E}")


main()
