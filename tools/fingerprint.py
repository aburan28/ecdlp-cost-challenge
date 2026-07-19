#!/usr/bin/env python3
"""Self-computing fingerprint of the TRUSTED METERED PATH.

RULES.md pins a `rules_version` (semver). The version is meaningless if the code
that produces the numbers can drift underneath it, so this tool binds them: it
hashes the exact bytes of every trusted meter/oracle/instance file and records
the digest in `rules.fingerprint.json`. CI runs `--check`: if the metered code
changed without a matching digest update (which RULES.md requires to accompany a
MAJOR bump), the build fails. It also fails if a file the constitution names as
normative is missing or present only as compiled bytecode.

The metered path is the code whose behaviour a leaderboard number depends on:
the Shoup oracle, the counted add/neg/scalar_mul, the rho_ref/shoup_floor
constants, the curve/field arithmetic behind the meter, and the instance
generator that fixes each curve. The contestant-editable `src/solver/` is NOT in
the path — a solver change must never require a rules bump.

Pure standard library. No third-party dependencies.

Usage:
  python3 tools/fingerprint.py --write     # (re)write rules.fingerprint.json
  python3 tools/fingerprint.py --check      # CI gate: fail on drift / missing file
  python3 tools/fingerprint.py --print      # print the current digest
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FINGERPRINT = REPO / "rules.fingerprint.json"

# The trusted metered path. Order is significant (it is part of the hash input).
# Keep in sync with RULES.md §Metered path. repr_track/*.py are intentionally
# absent: that source is not committed in this tree yet, and RULES.md v1 marks it
# as a REQUIRED pre-v2 addition rather than a current normative file.
METERED_PATH = [
    "src/oracle.rs",
    "src/bin/oracle.rs",
    "src/curve.rs",
    "src/field.rs",
    "src/instance.rs",
    "src/rng.rs",
    "src/client.rs",
    "src/lib.rs",
    "src/bin/gen_instance.rs",
]


def _read_rules_version() -> str:
    """Best-effort parse of `rules_version:` from RULES.md front-matter."""
    rules = REPO / "RULES.md"
    if not rules.exists():
        return "unknown"
    for line in rules.read_text(encoding="utf-8").splitlines():
        s = line.strip().lstrip("-*` ").strip()
        if s.lower().startswith("rules_version"):
            # forms: "rules_version: 1.0.0" or "`rules_version`: 1.0.0"
            val = s.split(":", 1)[1].strip().strip("`").strip()
            return val.split()[0] if val else "unknown"
    return "unknown"


def compute() -> tuple[str, list[dict]]:
    """Return (hex_digest, per-file records). Raises FileNotFoundError on a
    missing normative file so callers can fail loudly."""
    h = hashlib.sha256()
    records = []
    missing = []
    for rel in METERED_PATH:
        p = REPO / rel
        if not p.is_file():
            missing.append(rel)
            continue
        data = p.read_bytes()
        fh = hashlib.sha256(data).hexdigest()
        # Domain-separate each file so reordering/renaming changes the digest.
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(fh.encode("ascii"))
        h.update(b"\n")
        records.append({"path": rel, "sha256": fh, "bytes": len(data)})
    if missing:
        raise FileNotFoundError(
            "metered-path files missing (present only as .pyc, or deleted): "
            + ", ".join(missing)
        )
    return h.hexdigest(), records


def write() -> int:
    digest, records = compute()
    doc = {
        "_comment": (
            "Self-computing fingerprint of the trusted metered path. CI runs "
            "`python3 tools/fingerprint.py --check`. If the metered code changed, "
            "bump RULES.md rules_version (MAJOR if it changes number-to-number "
            "comparability) and re-run `--write`. See RULES.md §Metered path."
        ),
        "rules_version": _read_rules_version(),
        "algorithm": "sha256",
        "metered_path": METERED_PATH,
        "files": records,
        "digest": digest,
    }
    FINGERPRINT.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {FINGERPRINT.name}: digest={digest[:16]}… rules_version={doc['rules_version']}")
    return 0


def check() -> int:
    try:
        digest, _ = compute()
    except FileNotFoundError as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    if not FINGERPRINT.exists():
        print(f"FAIL: {FINGERPRINT.name} missing; run `--write`.", file=sys.stderr)
        return 1
    doc = json.loads(FINGERPRINT.read_text(encoding="utf-8"))
    recorded = doc.get("digest")
    if recorded != digest:
        print(
            "FAIL: metered-path digest drift.\n"
            f"  recorded: {recorded}\n"
            f"  computed: {digest}\n"
            "The trusted meter/oracle/instance code changed without updating the\n"
            "fingerprint. Per RULES.md, bump rules_version (MAJOR if it breaks\n"
            "number-to-number comparability) and run `tools/fingerprint.py --write`.",
            file=sys.stderr,
        )
        return 1
    rv_code = _read_rules_version()
    if doc.get("rules_version") not in (rv_code, "unknown"):
        print(
            f"FAIL: rules_version mismatch (RULES.md={rv_code}, "
            f"fingerprint={doc.get('rules_version')}). Re-run `--write` after bumping.",
            file=sys.stderr,
        )
        return 1
    print(f"OK: metered-path fingerprint matches (digest={digest[:16]}…, rules_version={rv_code}).")
    return 0


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) > 1 else "--check"
    if mode == "--write":
        return write()
    if mode == "--check":
        return check()
    if mode == "--print":
        digest, _ = compute()
        print(digest)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
