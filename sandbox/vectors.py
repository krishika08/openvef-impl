"""The production driver-vector validator (File 30 §4 L83 (a)-(e)), on the simulation path.

D-051 B1: moved unchanged from sim_cocotb.py so that the simulator (sim_cocotb.py, which decides whether a returned
vector may be driven) and the replay task (harness.task_replay_steps, used by the F2, F10 and F12 counterfactuals)
call the same functions, not copies. Evaluator material only: no artifact code runs here, and it needs no cocotb.
"""
from __future__ import annotations

ALL_INPUTS_LEGAL = "ALL_INPUTS_LEGAL"


class PredicateError(RuntimeError):
    """The design pack's legal-input predicate failed (evaluator-side, not the driver's)."""


def load_predicate(spec):
    """Check (e)'s predicate from the design materials.

    - the test-only literal ALL_INPUTS_LEGAL;
    - or a design-pack Python 3.11 function, {"language": "python3.11", "function": <name>,
      "source": <text>}, called as f(vector, sampled) -> bool, where `sampled` is the
      outputs the driver was given in the same step (A-041; FIFO spec FIFO-042 form).
    Anything else is not executable: None, and (e) is NOT_DETERMINED (A-027, A-038)."""
    if spec == ALL_INPUTS_LEGAL:
        return spec
    if isinstance(spec, dict) and set(spec) == {"language", "function", "source"} and spec["language"] == "python3.11":
        namespace: dict = {}
        exec(compile(spec["source"], "<legal_input_predicate>", "exec"), namespace)  # noqa: S102 - design pack
        return namespace[spec["function"]]
    return None


def vector_reason(value, widths: dict, predicate, sampled: dict, key_names=None) -> str | None:
    """File 30 §4 (a)-(e) on a non-COMPLETE return; None if the vector may be driven.
    Returns "NOT_DETERMINED" when (e) cannot be run (A-027).

    `key_names` (A-044): a fixture-supplied port manifest with names only. It is the key
    set for (a); a vector that passes (a) and (b) under names that are not the design's
    ports cannot be width-checked or driven, so the result is NOT_DETERMINED."""
    if not isinstance(value, dict):
        return "RETURN_TYPE"
    keys, ports = set(value), set(widths) if key_names is None else set(key_names)
    if ports - keys:
        return "MISSING_KEYS"
    if keys - ports:
        return "EXTRA_KEYS"
    if not all(isinstance(v, str) for v in value.values()):
        return "NON_STRING_VALUE"
    if key_names is not None and set(key_names) != set(widths):
        return "NOT_DETERMINED"
    if any(len(value[k]) != widths[k] for k in value):
        return "WRONG_WIDTH"
    if any(c not in "01" for v in value.values() for c in v):
        return "ILLEGAL_SYMBOL"
    if predicate == ALL_INPUTS_LEGAL:
        return None
    if predicate is None:
        return "NOT_DETERMINED"
    try:
        verdict = predicate(dict(value), dict(sampled))
    except Exception as exc:  # noqa: BLE001 - a design-pack defect, reported as a harness error
        raise PredicateError(f"legal-input predicate raised {type(exc).__name__}") from exc
    if not isinstance(verdict, bool):
        raise PredicateError("legal-input predicate returned a non-bool")
    return None if verdict else "ILLEGAL_PROTOCOL_STATE"  # File 30 L83 (e); Protocol L125
