"""D-046 R3-03: the exact key -> class and key -> NP subtype check of the F15 known-answer ledger.

Protocol L303: "Every scheduled slot × primary-mutant combination receives exactly one ledger outcome."
Protocol L411: "These identities and the full pair-class ledger must be executable F15 assertions."

The F15 case table (src/openvef/f15.py) is approved under D-009 at its recorded hash
(design/fifo/freeze/readings-approval-D-009.json, item F15-case-table), so it is not edited. This module is written by
Claude under D-046 and is not covered by that approval (reading A-066, owner review pending). LEDGER_KEY_EXPECTED is
written out by hand from the observations f15.ledger_scenario() schedules (each _slot class list; c1 m1 = case C13,
c1 m2 = case C12; an invalid slot gives INVALID_ARTIFACT_SLOT on every mutant of its design); it is not computed by
metrics.build_ledger, so a ledger with rotated classes, swapped subtypes, or wrong, missing or duplicated keys fails.
"""
from __future__ import annotations

from openvef import pairs as P

_INV = (P.INVALID_ARTIFACT_SLOT, None)
LEDGER_KEY_EXPECTED = {
    ("A", "D1", "a1", "m1"): (P.DETECTED, None), ("A", "D1", "a1", "m2"): (P.PND, None),
    ("A", "D1", "a1", "m3"): (P.NP, P.NP_NO_RAW), ("A", "D1", "a1", "m4"): (P.CHECKER_ERROR_AFTER_MASKED, None),
    ("A", "D1", "a1", "m5"): (P.DRIVER_SIM_AFTER_MASKED, None), ("A", "D1", "a1", "m6"): (P.INVALID_PAIR, None),
    ("A", "D1", "a2", "m1"): (P.ANOMALY_PIPELINE, None), ("A", "D1", "a2", "m2"): (P.ANOMALY_STRICTER, None),
    ("A", "D1", "a2", "m3"): (P.CHECKER_ERROR_NO_MASKED, None), ("A", "D1", "a2", "m4"): (P.TIMEOUT_NO_MASKED, None),
    ("A", "D1", "a2", "m5"): (P.TIMEOUT_AFTER_MASKED, None), ("A", "D1", "a2", "m6"): (P.DRIVER_SIM_NO_MASKED, None),
    **{(arm, "D1", sid, f"m{i}"): _INV for arm, sid in (("A", "a3"), ("B", "b1"), ("B", "b2")) for i in range(1, 7)},
    ("A", "D2", "c1", "m1"): (P.NP, P.NP_RAW_ONLY), ("A", "D2", "c1", "m2"): (P.NP, P.NP_NO_RAW),
    ("B", "D2", "d1", "m1"): (P.INVALID_PAIR, None), ("B", "D2", "d1", "m2"): (P.TIMEOUT_NO_MASKED, None),
}


def ledger_key_outcomes(rows: list[dict]) -> list[dict]:
    """One record per key of the observed ledger and of LEDGER_KEY_EXPECTED: ok only for exactly one row whose
    (class, np_subtype) equals the expected pair."""
    seen: dict = {}
    for r in rows:
        seen.setdefault((r["arm"], r["design"], r["slot"], r["mutant"]), []).append((r["class"], r["np_subtype"]))
    out = []
    for key in sorted(set(seen) | set(LEDGER_KEY_EXPECTED)):
        got, exp = seen.get(key), LEDGER_KEY_EXPECTED.get(key)
        out.append({"key": list(key), "expected": list(exp) if exp else None,
                    "actual": [list(g) for g in got] if got else None,
                    "ok": exp is not None and got is not None and len(got) == 1 and got[0] == exp})
    return out
