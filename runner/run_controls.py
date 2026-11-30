"""Feasibility-control runner, F1–F15 and pre-freeze F17 (Protocol §17) — H8.

Implements the evidence side of plan step 2 (docs/F1-F17-plan.md):
  - one evidence directory per run, with the same identity records as an F18 run
    (interpreter version and SHA-256, image identity, toolchain, source hashes, commit,
    host invocation; Owner Decision Record §5.3 items 1-9);
  - one record per control: status, critical-gate flag (L531), owner artifacts it needs
    and which are missing, provisional reasons, details;
  - a timestamped line per control in run.log.

Statuses:
  PASS / FAIL — the control ran and met / did not meet its expected result;
  ERROR — the control could not be adjudicated (evaluator-side failure), never hidden;
  BLOCKED_OWNER_ARTIFACTS — an owner-written file the control needs is missing
      (design/fifo/controls/slots.json; CLAUDE.md, D-007);
  NOT_WIRED — the owner files exist, but the control's procedure has not yet been
      composed from the harness components (plan step 8). Never reported as a pass.
  ARTIFACT_REJECTED — the owner files exist, but the production static or runtime stages
      reject them (README §2), the L247 validity gate rejects an artifact (A-060), or the
      mutant set does not have the stated form (src/openvef/mutants.py: manifest, module,
      distinct netlists, ports), so they cannot exercise the control. Never a pass; the
      diagnostic is recorded.
  ROLE_NOT_SATISFIED — the files pass the gate, but the run shows a file does not have the
      behaviour its role needs (A-060; D-041 item 2: reported, the file is not edited). Never a pass.
  NOT_OBSERVED — a probable-only expected result (F8; F9 unseeded; F17 nondeterministic) did
      not occur in the predeclared trials; every deterministic part held (A-060). Never a pass.

Composed procedures: F1 (L510) and F3 (L512), on the reference driver and the F6 correct
checker (D-036 item 4; D-007 (4)); F4 (L513) and F5 (L514), on the M-exposed and M-dontcare
mutants (D-036 follow-up), with the miter N, solver and timeouts frozen by D-037 (L299) and the
EDA-container memory frozen by D-041; F14 and F15; and, under D-041 item 2, F2 (L511), F6 (L515),
F7 (L516), F8 (L517), F9 (L518), F10 (L519), F11 (L520), F12 (L521), F13 (L522) and F17 (L526),
with the readings A-060 to A-063.

Every record carries `authorship`: "AI-written (DEV-005)" (owner decision D-039; docs/DEVIATIONS.md DEV-005). The
control files are written by Claude Code, the evaluator's own author, so a result shows internal consistency, not
independent validation.

Each record lists what is still provisional and which approvals it rests on. No wired
procedure (F14, F15) uses the mask; one that does must carry the DEV-001 label.

Usage (evidence, D-002a):  runner/run_f18_container.sh <run_class> controls
Usage (development only):  python3.11 -I runner/run_controls.py <baseline_root> <evidence_dir> <run_class>
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import platform
import re
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "runner"))

import run_f18 as F18  # noqa: E402  (identity helpers and pinned-interpreter constants)
from openvef import eda, f14, f15, f15_ledger_keys, freeze, metrics, simulator_stages  # noqa: E402
from openvef import miter, mutants, panel, pair_runner, static_file  # noqa: E402
from openvef import sandbox as sandbox_mod  # noqa: E402
from openvef import pairs as P  # noqa: E402
from openvef import trace as trace_mod  # noqa: E402
from openvef.pair_runner import run_pair  # noqa: E402
from openvef.alignment import check_alignment, check_echo, compare_repeats, null_checker_repeat  # noqa: E402
from openvef.ast_signature import check_ast_signature, check_compile  # noqa: E402
from openvef.envelope import Failure  # noqa: E402
from openvef.import_policy import check_import_policy  # noqa: E402
from openvef.runtime import checker_invocation, checker_invocation_with_diagnostics, factory_checks  # noqa: E402
from openvef.simulation import (NEXT, OUTPUTS, SimulationError, compare_runs, driver_run,  # noqa: E402
                                l334_timeout, null_trace_xz, run_outcome)
from openvef.source_ast import check_sources, syntax_reject  # noqa: E402
from openvef.sandbox import SandboxUnavailable, broker_mode, ensure_image  # noqa: E402

MATERIALS = "design/fifo/design-materials-DRAFT.json"
CONTROLS_DIR = REPO / "design" / "fifo" / "controls"
SLOTS_FILE = CONTROLS_DIR / "slots.json"
ORDER = ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12", "F13", "F14", "F15", "F17")
# Protocol L531: "F2, F4, F5, F9, F15, F16, F17 and F18 are critical gates."
CRITICAL = {"F2", "F4", "F5", "F9", "F15", "F17"}
# D-039, DEV-005: the label every control record carries.
DEV005_LABEL = "AI-written (DEV-005)"


def reading_status(item: str, pending: str) -> tuple[list, list]:
    """([provisional], [approval label]) for one Claude-decided item, from the D-009 record."""
    record = freeze.load(REPO, simulator_stages.READINGS_RECORD)
    if item in freeze.verify(REPO, record)["frozen"]:
        return [], [f"{item}: {record['label']}"]
    return [pending], []


def needs(slots: dict, control: str) -> tuple[list, list]:
    files = [s["path"] for s in slots["slots"] if control in s["feeds"]]
    return files, list(slots["controls"][control]["mutant_roles"])


def missing_artifacts(slots: dict, control: str, root: Path | None = None) -> list[str]:
    """Owner files (and mutant roles) the control still lacks."""
    root = CONTROLS_DIR if root is None else root
    files, roles = needs(slots, control)
    missing = [f for f in files if not (root / f).is_file()]
    manifest = root / "mutants" / "manifest.json"
    if roles and manifest.is_file():
        try:
            declared = {r for e in json.loads(manifest.read_text(encoding="utf-8")).get("mutants", [])
                        for r in e.get("roles", [])}
        except (ValueError, AttributeError):
            declared = set()
        missing += [f"mutant role {r} (mutants/manifest.json)" for r in roles if r not in declared]
    elif roles:
        missing += [f"mutant role {r} (mutants/manifest.json)" for r in roles]
    return missing


def run_f14() -> dict:
    rec = f14.run(REPO, MATERIALS, simulator_stages.export_null, eda.interface)
    rec.pop("provisional")
    record = freeze.load(REPO, simulator_stages.FREEZE_RECORD)
    fr = freeze.verify(REPO, record)
    rec["freeze"] = fr
    provisional, approvals = reading_status("A-052", "A-052 (port comparison) decided by Claude, approval absent or bytes changed")
    if not {"C1", "C2"} <= set(fr["frozen"]):
        provisional.insert(0, "RTL or null-netlist export script not frozen, or changed since the freeze (C1, C2)")
    # D-051 red-team (T4): equal port lists prove nothing when they are empty; F14 needs the RTL to have ports
    status = rec.pop("status")
    exercised = bool((rec.get("rtl_interface") or {}).get("ports"))
    rec["exercised"] = exercised
    return {"status": status if exercised else "FAIL", "provisional": provisional, "approvals": approvals,
            "details": rec}


def run_f15(baseline: Path) -> dict:
    rec = f15.run(baseline)
    provisional, approvals = reading_status(
        "F15-case-table", "case table built by Claude (plan §2 label (a)); approval absent or bytes changed")
    # D-046 R3-03 (L303, L411): exact key -> class and key -> NP subtype on the known-answer ledger, from the table in
    # openvef.f15_ledger_keys (outside the approved case table; A-066, owner review pending).
    slots, mutants = f15.ledger_scenario()
    keys = f15_ledger_keys.ledger_key_outcomes(metrics.build_ledger(slots, mutants))
    status = rec.pop("status")
    if status == "PASS" and not all(k["ok"] for k in keys):
        status = "FAIL"
    return {"status": status, "provisional": provisional, "approvals": approvals, "details": rec,
            "ledger_key_outcomes": {"keys": len(keys), "failures": [k for k in keys if not k["ok"]],
                                    "source": "openvef.f15_ledger_keys (D-046, A-066; not part of the D-009 case table)"}}


# --- F1 and F3 (D-036 item 4): the reference driver with the F6 correct checker (D-007 (4)) ---------------------

F1_F3_DRIVER = "drivers/reference_driver.py"
F1_F3_CHECKER = "checkers/f6_correct_checker.py"
SEED = simulator_stages.SEED  # harness-owned seed; the owners' files never choose it
_CACHE: dict = {}


def _failure_dict(f: Failure) -> dict:
    return {"stage_id": f.stage_id, "error_class": f.error_class, "diagnostic": f.diagnostic}


def load_artifact(driver_rel: str, checker_rel: str) -> tuple[dict, dict, Failure | None]:
    """(sources, file SHA-256s, SOURCE_AST failure for undecodable bytes). Owner files are only read."""
    sources, hashes, bad = {}, {}, None
    for name, rel in (("driver.py", driver_rel), ("checker.py", checker_rel)):
        data = (CONTROLS_DIR / rel).read_bytes()
        hashes[rel] = hashlib.sha256(data).hexdigest()
        try:
            sources[name] = data.decode("utf-8", errors="strict")  # a BOM is kept, so SOURCE_AST rejects it (A-008)
        except UnicodeDecodeError:
            sources[name] = ""
            bad = bad or syntax_reject(name, 1, None)  # A-009: invalid UTF-8, line 1, column 1
    return sources, hashes, bad


def artifact_stages(sources: dict) -> Failure | None:
    """The production order of run_f18.source_stages: SOURCE_AST, IMPORT_POLICY, AST_SIGNATURE, COMPILE, then the
    sandboxed factory/signature checks (File 30 §3 L27, L39). None: every stage accepted the pair."""
    trees = check_sources(list(sources.items()))
    if isinstance(trees, Failure):
        return trees
    return (check_import_policy(sources, trees) or check_ast_signature(trees) or check_compile(sources)
            or factory_checks(sources["driver.py"], seed=SEED))


def sim_context() -> dict:
    """The DRAFT design materials and the null netlist (exported twice, L233), prepared once per control run."""
    if "ctx" not in _CACHE:
        _CACHE["ctx"] = simulator_stages.prepare(REPO, MATERIALS)
    return _CACHE["ctx"]


def _prepared(driver_rel: str, checker_rel: str) -> tuple[dict, dict]:
    """(base record, sources). The base record carries the artifact hashes, any rejection, and the
    provisional/cleared labels of the DRAFT materials."""
    sources, hashes, bad = load_artifact(driver_rel, checker_rel)
    base: dict = {"artifact_sha256": hashes, "seed": SEED}
    rejected = bad or artifact_stages(sources)
    if rejected is not None:
        base["rejection"] = _failure_dict(rejected)
        return base, sources
    ctx = sim_context()
    key = hashlib.sha256(sources["driver.py"].encode("utf-8")).hexdigest()
    if key not in _CACHE:  # Protocol L334, from three null runs of this artifact
        _CACHE[key] = l334_timeout(sources["driver.py"], ctx["null"], SEED)
    base.update(l334=_CACHE[key], provisional=list(ctx["provisional"]), cleared=list(ctx["cleared"]),
                design_materials=ctx["record"]["file_sha256"])
    return base, sources


def _run(sources: dict, target: str) -> dict:
    ctx = sim_context()
    t = _CACHE[hashlib.sha256(sources["driver.py"].encode("utf-8")).hexdigest()]["t_timeout_s"]
    design = ctx["null"] if target == "null" else ctx["rtl"]
    return driver_run(sources["driver.py"], design, target, SEED, step_timeout_s=t, budget_s=t)


def _null_xz(rows: list) -> None:
    xz = null_trace_xz(rows, sim_context()["mask"])
    if xz is not None:  # L241/L277: a design-validation failure, not an artifact or control verdict
        raise SimulationError(f"X/Z on an always-observable output in the null trace at row {xz} (L241)")


def run_f1(baseline: Path) -> dict:
    """Protocol L510: "Run one artifact on null netlist three times; run its checker twice in separate processes on
    the same immutable null trace" -- expected "Traces match excluding explicitly non-deterministic metadata; both
    checker runs return identical `PASS`"."""
    base, sources = _prepared(F1_F3_DRIVER, F1_F3_CHECKER)
    if "rejection" in base:
        return {"status": "ARTIFACT_REJECTED", **base}
    runs = [_run(sources, "null") for _ in range(3)]
    for i, r in enumerate(runs):
        f = run_outcome(r)
        if f is not None:  # the artifact does not complete on the null netlist (L247): F1 cannot be met
            return {"status": "FAIL", **base, "reason": f"null run {i + 1} of 3 ended with {f.diagnostic}"}
    _null_xz(runs[0]["rows"])
    repeats = compare_repeats(runs)
    frozen = trace_mod.freeze(runs[0]["rows"])
    outcomes = []
    for _ in range(2):  # separate containers, the same immutable bytes
        o = checker_invocation(sources["checker.py"], frozen.decoded(), dict(sim_context()["metadata"]))
        if isinstance(o, Failure):  # runtime signature of check_trace (AST_SIGNATURE)
            return {"status": "ARTIFACT_REJECTED", **base, "rejection": _failure_dict(o)}
        outcomes.append(o)
    if not frozen.verify():
        raise SimulationError("serialized null trace changed during checker invocations")
    repeat = null_checker_repeat(outcomes)
    ok = repeats["traces_identical"] and repeats["records_identical"] and repeat["identical_pass"]
    return {"status": "PASS" if ok else "FAIL", **base,
            "details": {"null_runs": 3, "trace_sha256": repeats["trace_sha256"],
                        "records_identical_excluding": repeats["records_identical_excluding"],
                        "differing_fields": repeats["differing_fields"],
                        "checker_verdicts": repeat["verdicts"],
                        "checker_errors": [list(o.error) if o.error else None for o in outcomes],
                        "null_trace_rows": len(runs[0]["rows"])}}


def first_rows(rtl_rows: list, null_rows: list) -> dict:
    """The first raw-output and the first next-input divergence rows (plan §4 F3)."""
    raw = next((i for i, (a, b) in enumerate(zip(rtl_rows, null_rows)) if a[OUTPUTS] != b[OUTPUTS]), None)
    nxt = next((i for i, (a, b) in enumerate(zip(rtl_rows, null_rows)) if a[NEXT] != b[NEXT]), None)
    return {"first_raw_divergence_row": raw, "first_next_input_divergence_row": nxt}


def run_f3(baseline: Path) -> dict:
    """Protocol L512: "Run F1 artifact on RTL and null netlist" -- expected "No masked divergence and no scheduled
    next-input divergence before first raw divergence". The mask is the DRAFT primary mask, evaluated on the null
    rows (L273); its use carries the DEV-001 label (`cleared`)."""
    base, sources = _prepared(F1_F3_DRIVER, F1_F3_CHECKER)
    if "rejection" in base:
        return {"status": "ARTIFACT_REJECTED", **base}
    rows = {}
    for target in ("rtl", "null"):
        r = _run(sources, target)
        f = run_outcome(r)
        if f is not None:
            return {"status": "FAIL", **base, "reason": f"{target} run ended with {f.diagnostic}"}
        rows[target] = r["rows"]
    _null_xz(rows["null"])
    failure = compare_runs(rows["rtl"], rows["null"], mask=sim_context()["mask"])
    # D-051 red-team (T4): the comparison is vacuous without rows and driver decisions to compare; F3 needs both runs
    # to have the same number of rows and at least one driver decision (a scheduled vector at or after reset release)
    release = len(sim_context()["null"]["reset_sequence"]) - 1
    exercised = (bool(rows["null"]) and len(rows["rtl"]) == len(rows["null"])
                 and any(r[NEXT] is not None for r in rows["null"][release:]))
    return {"status": "PASS" if failure is None and exercised else "FAIL", **base, "exercised": exercised,
            "details": {**first_rows(rows["rtl"], rows["null"]), "rows": len(rows["null"]),
                        "comparison_failure": None if failure is None else _failure_dict(failure)}}


# --- F4 and F5 (D-036 follow-up): the M-exposed and M-dontcare control mutants ------------------------------------------

MANIFEST_REL = "mutants/manifest.json"
F5_DRIVER = "drivers/reference_driver.py"
# Protocol L299: "N, solver and timeout are **TO FREEZE**." Frozen by owner decision D-037 (Krishika, 28 Nov 2026),
# exactly as proposed in docs/fifo-miter-proposal-DRAFT.md; the record and its hashes are
# design/fifo/freeze/miter-freeze-D-037.json (addendum in docs/FREEZE-RECORD-2026-11-24.md). L293: "Use bound `N` no
# greater than the design cycle cap" -- N is the cap itself, in the same unit (driver cycles after reset release).
MITER_FREEZE_RECORD = "design/fifo/freeze/miter-freeze-D-037.json"
MITER_STATUS = "FROZEN under D-037 (Protocol L299); record design/fifo/freeze/miter-freeze-D-037.json"
# Owner decision D-041 (citing D-015): the Yosys/SAT task runs in its own EDA container with 1 GB
# (runner/eda-container.args); artifact containers keep 256 MB. Frozen by Addendum D-041 to Amendment D-037.
EDA_FREEZE_RECORD = "design/fifo/freeze/eda-memory-D-041.json"
EDA_ARGS_REL = "runner/eda-container.args"


class MiterFreezeError(RuntimeError):
    """The D-037 record no longer matches the files it froze, or N disagrees with the frozen cycle cap."""


def miter_settings(cycle_cap: int) -> dict:
    """The D-037 frozen values, after re-checking every hash in the record. A changed hash means the values are not
    frozen, so F4 and F5 stop with ERROR rather than run on unfrozen settings."""
    record = freeze.load(REPO, MITER_FREEZE_RECORD)
    v = freeze.verify(REPO, record)
    if v["changed"]:
        raise MiterFreezeError(f"D-037 miter freeze: item(s) {v['changed']} changed since the freeze; not frozen")
    fv = record["frozen_values"]
    if fv["N"]["value"] != "cycle_cap" or fv["N"]["cycles"] != cycle_cap:
        raise MiterFreezeError(f"L293: frozen N {fv['N']['cycles']} is not the design cycle cap {cycle_cap}")
    return {"N": fv["N"]["cycles"], "solver": fv["solver"], "solver_timeout_s": fv["solver_timeout_s"],
            "wall_timeout_s": fv["wall_timeout_s"], "status": MITER_STATUS,
            "record_sha256": hashlib.sha256((REPO / MITER_FREEZE_RECORD).read_bytes()).hexdigest(),
            "eda_memory": eda_memory_settings()}


def eda_memory_settings() -> dict:
    """The D-041 EDA-container memory limit, after re-checking the record's hash of runner/eda-container.args and
    that the file's --memory/--memory-swap are the frozen value. Anything else stops F4/F5 with ERROR."""
    record = freeze.load(REPO, EDA_FREEZE_RECORD)
    v = freeze.verify(REPO, record)
    if v["changed"]:
        raise MiterFreezeError(f"D-041 EDA memory freeze: item(s) {v['changed']} changed since the freeze; not frozen")
    fv = record["frozen_values"]
    flags = [ln for ln in (REPO / EDA_ARGS_REL).read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]
    if f"--memory={fv['eda_memory']}" not in flags or f"--memory-swap={fv['eda_memory_swap']}" not in flags:
        raise MiterFreezeError(f"D-041: {EDA_ARGS_REL} does not set the frozen memory {fv['eda_memory']}")
    return {"memory": fv["eda_memory"], "memory_swap": fv["eda_memory_swap"], "flags_file": EDA_ARGS_REL,
            "status": "FROZEN under D-041 (Addendum D-041 to Amendment D-037)",
            "record_sha256": hashlib.sha256((REPO / EDA_FREEZE_RECORD).read_bytes()).hexdigest()}


def mutant_set() -> dict:
    """The owners' manifest, loaded and every mutant exported twice and checked (H1; Protocol L233). Raises
    mutants.MutantError when the set does not have the stated form. Prepared once per control run."""
    if "mutants" in _CACHE:
        return _CACHE["mutants"]
    ctx = sim_context()
    m = json.loads((REPO / MATERIALS).read_text(encoding="utf-8"))
    top = m["toplevel"]
    original = (REPO / m["rtl"]).read_text(encoding="utf-8")
    script = (REPO / m["export_script"]).read_text(encoding="utf-8")
    null_netlist = ctx["null"]["verilog_sources"][f"{top}_null.v"]
    null_ports = eda.interface(null_netlist, top)["ports"]
    entries = mutants.load_manifest(CONTROLS_DIR / MANIFEST_REL, top, original)
    exported = mutants.export_all(entries, script, ctx["record"]["null_netlist_sha256"][0], null_ports,
                                  simulator_stages.export_null, eda.interface, top, ctx["null"])
    design = dict(ctx["null"], output_widths={p: w for p, d, w in null_ports if d == "output"})
    _CACHE["mutants"] = {"exported": exported, "null_netlist": null_netlist, "design": design}
    return _CACHE["mutants"]


def legal_expression(design: dict) -> dict:
    """The miter's legal-input assumption, generated from the specification's own executable predicate (FIFO-042;
    FIFO-043; A-045) by exhaustive enumeration. The predicate is evaluator material from the spec, not artifact code."""
    if "legal" not in _CACHE:
        pred = design["legal_input_predicate"]
        namespace: dict = {"__builtins__": {"dict": dict, "str": str, "bool": bool}}
        exec(compile(pred["source"], "legal_input_predicate", "exec", dont_inherit=True), namespace)
        _CACHE["legal"] = miter.compile_predicate(namespace[pred["function"]], design["input_ports"],
                                                  design["output_widths"])
    return _CACHE["legal"]


def bounded(mutant_id: str) -> dict:
    ms = mutant_set()
    design, mask = ms["design"], sim_context()["mask"]
    settings = miter_settings(design["cycle_cap"])
    r = miter.bounded_check(ms["null_netlist"], ms["exported"][mutant_id]["netlist"], design, mask,
                            legal_expression(design)["expression"], settings["N"], run_yosys=eda.run_yosys,
                            solver_timeout_s=settings["solver_timeout_s"],
                            wall_timeout_s=settings["wall_timeout_s"])
    miter_text = r.pop("miter_verilog", "")
    return {**r, "miter_verilog_sha256": hashlib.sha256(miter_text.encode("utf-8")).hexdigest()}


def _mutant_summary(exported: dict) -> dict:
    keep = ("roles", "description", "file", "source_sha256", "diff_sha256", "netlist_sha256")
    return {mid: {k: rec[k] for k in keep} for mid, rec in exported.items()}


def _mutant_base() -> tuple[dict, dict | None]:
    """(base record, mutant set or None after a rejection)."""
    ctx = sim_context()
    base: dict = {"seed": SEED, "miter": miter_settings(ctx["null"]["cycle_cap"]),
                  "provisional": list(ctx["provisional"]),
                  "cleared": list(ctx["cleared"]), "design_materials": ctx["record"]["file_sha256"],
                  "manifest_sha256": hashlib.sha256((CONTROLS_DIR / MANIFEST_REL).read_bytes()).hexdigest()}
    try:
        ms = mutant_set()
    except mutants.MutantError as exc:
        return {**base, "rejection": {"reason": f"mutant set: {exc}"}}, None
    return {**base, "mutants": _mutant_summary(ms["exported"])}, ms


def _verdict(rows: list) -> str:
    if any(r["outcome"] == "ERROR" for r in rows):
        return "ERROR"
    return "PASS" if rows and all(r["outcome"] == "PASS" for r in rows) else "FAIL"


def run_f4(baseline: Path) -> dict:
    """Protocol L513: "Replay mask-aware miter counterexample in simulator" -- expected "Masked divergence appears at
    predicted cycle". For every M-exposed mutant: the bounded check (H5; L291, L293-L296) must find a counterexample
    (NON_EQUIVALENT_WITHIN_N), and its replay through the production harness (H6) must show the first masked
    divergence at the predicted row."""
    base, ms = _mutant_base()
    if ms is None:
        return {"status": "ARTIFACT_REJECTED", **base}
    rows = []
    for mid in mutants.by_role(ms["exported"], "M-exposed"):
        check = bounded(mid)
        row: dict = {"mutant": mid, "miter": check}
        if check["label"] == miter.UNDECIDED:  # L296: a solver/resource limit; no classification
            row["outcome"] = "ERROR"
        elif check["label"] != miter.NON_EQUIVALENT:
            row.update(outcome="FAIL", reason="no masked counterexample within N: the mutant does not show the "
                                              "M-exposed behaviour, so there is nothing to replay")
        else:
            cex = check["counterexample"]
            replay = miter.replay_driver(cex, ms["design"])
            key = "replay:" + hashlib.sha256(replay.encode("utf-8")).hexdigest()
            if key not in _CACHE:
                _CACHE[key] = l334_timeout(replay, sim_context()["null"], SEED)
            pair = run_pair(replay, sim_context()["null"], ms["exported"][mid]["design"], mid, SEED,
                            sim_context()["mask"], timeout_s=_CACHE[key]["t_timeout_s"], run=driver_run)
            agree = miter.replay_agrees(cex, pair["comparison"])
            row.update(replay=agree, replay_comparison=pair["comparison"],
                       outcome="PASS" if agree["agrees"] else "FAIL")
        rows.append(row)
    return {"status": _verdict(rows), **base, "details": rows}


def run_f5(baseline: Path) -> dict:
    """Protocol L514: "Mutant changes FIFO data only while valid is low, where spec says data is don't-care" --
    expected "Raw divergence but no masked divergence; miter agrees through fixed N". For every M-dontcare mutant:
    the reference driver's null/mutant pair (H2) shows a raw divergence and no masked divergence, and the bounded
    check through N gives BOUNDED_EQUIVALENT_N."""
    data = (CONTROLS_DIR / F5_DRIVER).read_bytes()
    driver_hash = {F5_DRIVER: hashlib.sha256(data).hexdigest()}
    rejected = static_file.first_failure("driver.py", data, compile_stage=True)
    if rejected is None:
        rejected = factory_checks(data.decode("utf-8"), seed=SEED)
    if rejected is not None:
        return {"status": "ARTIFACT_REJECTED", "artifact_sha256": driver_hash, "rejection": _failure_dict(rejected)}
    source = data.decode("utf-8")
    base, ms = _mutant_base()
    base["artifact_sha256"] = driver_hash
    if ms is None:
        return {"status": "ARTIFACT_REJECTED", **base}
    key = hashlib.sha256(source.encode("utf-8")).hexdigest()
    if key not in _CACHE:  # Protocol L334, from three null runs of this artifact
        _CACHE[key] = l334_timeout(source, sim_context()["null"], SEED)
    base["l334"] = _CACHE[key]
    rows = []
    for mid in mutants.by_role(ms["exported"], "M-dontcare"):
        pair = run_pair(source, sim_context()["null"], ms["exported"][mid]["design"], mid, SEED,
                        sim_context()["mask"], timeout_s=_CACHE[key]["t_timeout_s"], run=driver_run)["comparison"]
        check = bounded(mid)
        sim_ok = (pair["termination"] == P.COMPLETE and not pair["integrity_failure"]
                  and not pair["next_input_before_raw"] and pair["raw_divergence"] and not pair["masked_divergence"])
        row: dict = {"mutant": mid, "comparison": pair, "miter": check,
                     "raw_divergence": pair["raw_divergence"], "masked_divergence": pair["masked_divergence"]}
        if check["label"] == miter.UNDECIDED:
            row["outcome"] = "ERROR"
        else:
            row["outcome"] = "PASS" if sim_ok and check["label"] == miter.BOUNDED_EQUIVALENT else "FAIL"
        rows.append(row)
    return {"status": _verdict(rows), **base, "details": rows}


# --- Shared by F2, F6-F13, F17 (D-041 item 2; A-060): the L247 gate and pair runs with captured results ----------------

ROLE_NOT_SATISFIED = "ROLE_NOT_SATISFIED"
NOT_OBSERVED = "NOT_OBSERVED"
REFERENCE_DRIVER = "drivers/reference_driver.py"
CORRECT_CHECKER = "checkers/f6_correct_checker.py"


def _timeout(sources: dict) -> float:
    return _CACHE[hashlib.sha256(sources["driver.py"].encode("utf-8")).hexdigest()]["t_timeout_s"]


def _gate(driver_rel: str, checker_rel: str) -> tuple[dict, dict, dict | None, dict | None]:
    """A-060, Protocol L247: production static/runtime stages, one complete null run under the L334 timeout, and two
    PASS verdicts in separate containers on the same frozen null trace. (base, sources, rejection, null result)."""
    base, sources = _prepared(driver_rel, checker_rel)
    if "rejection" in base:
        return base, sources, base["rejection"], None
    r = _run(sources, "null")
    f = run_outcome(r)
    if f is not None:
        return base, sources, {"rule": "L247", "reason": f"null run ended with {f.diagnostic}"}, r
    _null_xz(r["rows"])
    frozen = trace_mod.freeze(r["rows"])
    outcomes = []
    for _ in range(2):
        o = checker_invocation(sources["checker.py"], frozen.decoded(), dict(sim_context()["metadata"]))
        if isinstance(o, Failure):
            return base, sources, _failure_dict(o), r
        outcomes.append(o)
    if not frozen.verify():
        raise SimulationError("serialized null trace changed during checker invocations")
    rep = null_checker_repeat(outcomes)
    base["validity"] = {"rule": "Protocol L247 (A-060)", "null_trace_sha256": frozen.sha256,
                        "null_checker_verdicts": rep["verdicts"]}
    if not rep["identical_pass"]:
        return base, sources, {"rule": "L247", "reason": f"checker null verdicts {rep['verdicts']}, not two PASS"}, r
    return base, sources, None, r


def _gates(pairs: list[tuple[str, str, str]]) -> tuple[dict, dict, dict | None]:
    """Gate several (label, driver, checker) artifacts. (records by label, sources by label, first rejection)."""
    recs, srcs = {}, {}
    for label, d, c in pairs:
        base, sources, rejected, _ = _gate(d, c)
        recs[label], srcs[label] = base, sources
        if rejected is not None:
            return recs, srcs, {"artifact": label, **rejected}
    return recs, srcs, None


def _with_mutants() -> tuple[dict, dict | None]:
    ctx = sim_context()
    base: dict = {"seed": SEED, "provisional": list(ctx["provisional"]), "cleared": list(ctx["cleared"]),
                  "design_materials": ctx["record"]["file_sha256"],
                  "manifest_sha256": hashlib.sha256((CONTROLS_DIR / MANIFEST_REL).read_bytes()).hexdigest()}
    try:
        ms = mutant_set()
    except mutants.MutantError as exc:
        return {**base, "rejection": {"reason": f"mutant set: {exc}"}}, None
    return {**base, "mutants": _mutant_summary(ms["exported"])}, ms


def _pair(sources: dict, mutant_id: str, with_checker: bool = True) -> tuple[dict, dict]:
    """H2 run_pair on the null netlist and one mutant, keeping both harness results (for H9 and the trace bytes)."""
    ctx, ms = sim_context(), mutant_set()
    captured: dict = {}

    def run(src, design, target, seed, **kw):
        result = driver_run(src, design, target, seed, **kw)
        captured["null" if target == "null" else "mutant"] = result
        return result
    rec = run_pair(sources["driver.py"], ctx["null"], ms["exported"][mutant_id]["design"], mutant_id, SEED,
                   ctx["mask"], timeout_s=_timeout(sources), run=run,
                   checker_source=sources["checker.py"] if with_checker else None,
                   metadata=dict(ctx["metadata"]), invoke=checker_invocation)
    return rec, captured


def _status_of(rows: list[dict]) -> str:
    if any(r["outcome"] == "ERROR" for r in rows):
        return "ERROR"
    for s in ("FAIL", ROLE_NOT_SATISFIED, NOT_OBSERVED):
        if any(r["outcome"] == s for r in rows):
            return s
    return "PASS" if rows and all(r["outcome"] == "PASS" for r in rows) else "FAIL"


def _driver_only(rel: str) -> tuple[dict, str | None, dict | None]:
    """(hash record, source, rejection) for a driver used without a checker: static stages, then factory checks."""
    data = (CONTROLS_DIR / rel).read_bytes()
    hashes = {rel: hashlib.sha256(data).hexdigest()}
    rejected = static_file.first_failure("driver.py", data, compile_stage=True)
    if rejected is None:
        rejected = factory_checks(data.decode("utf-8"), seed=SEED)
    if rejected is not None:
        return hashes, None, _failure_dict(rejected)
    source = data.decode("utf-8")
    key = hashlib.sha256(source.encode("utf-8")).hexdigest()
    if key not in _CACHE:  # Protocol L334, from three null runs of this artifact
        _CACHE[key] = l334_timeout(source, sim_context()["null"], SEED)
    return hashes, source, None


def _checker_static(rel: str) -> tuple[dict, str | None, dict | None]:
    data = (CONTROLS_DIR / rel).read_bytes()
    hashes = {rel: hashlib.sha256(data).hexdigest()}
    rejected = static_file.first_failure("checker.py", data, compile_stage=True)
    return hashes, (None if rejected else data.decode("utf-8")), (_failure_dict(rejected) if rejected else None)


# --- F2 (L511) ----------------------------------------------------------------------------------------------------

def _flip(value: str) -> str | None:
    """Each bit of a 0/1 string inverted; None if it holds X or Z (no defined opposite)."""
    if not value or set(value) - {"0", "1"}:
        return None
    return "".join("1" if c == "0" else "0" for c in value)


def replays(source: str, step_lists: list, timeout_s: float, design: dict | None = None) -> list[dict]:
    """D-047: run each step list in its own fresh artifact process (harness task replay_steps, one container). Returns
    one result per list ({"values": [...]} with optional "raised"/"message", or a factory rejection); on a timeout or a
    missing result, each entry is {"harness": <reason>}."""
    if not step_lists:
        return []
    request = {"task": "replay_steps", "driver_source": source, "seed": SEED, "replays": step_lists}
    if design is not None:  # D-051 B1: the harness validates every replayed decision with the production validator
        request["design"] = {k: design.get(k) for k in VALIDATION_KEYS}
    r = sandbox_mod.run_harness(request, timeout_s * max(1, len(step_lists)))
    got = (r.result or {}).get("replays") if not r.timed_out else None
    if not isinstance(got, list) or len(got) != len(step_lists):
        reason = "timeout" if r.timed_out else f"no replay result (exit {r.returncode})"
        return [{"harness": reason} for _ in step_lists]
    return got


# D-051 B1: the design fields the production vector validator reads (sandbox/vectors.py, as sandbox/sim_cocotb.py calls it)
VALIDATION_KEYS = ("input_ports", "legal_input_predicate", "driver_vector_keys")


def vectors_valid(rep: dict) -> tuple[bool, list]:
    """D-051 B1: (every replayed decision valid under the production validator, the reasons). A replay without the
    validator's verdicts is not valid: the check cannot be shown to have run."""
    reasons = rep.get("vector_reasons")
    values = rep.get("values")
    if not isinstance(reasons, list) or not isinstance(values, list) or len(reasons) != len(values):
        return False, ["no production-validator verdicts returned"]
    return all(r is None for r in reasons), [r for r in reasons if r is not None]


def recorded_steps(rows: list, release: int, upto: int) -> list:
    """The calls the driver received in the recorded run for rows release..upto-1: [cycle_index, outputs]."""
    return [[n - release, rows[n][OUTPUTS]] for n in range(release, upto)]


def reproduces(values: list, rows: list, release: int, held: dict) -> list[int]:
    """D-047: the rows whose replayed decision is not the recorded one, compared as complete vectors (the harness drives
    {**vector, **held_inputs}, sandbox/sim_cocotb.py `applied`)."""
    bad = []
    for i, v in enumerate(values):
        n = release + i
        if not (isinstance(v, dict) and "non_plain_value" not in v and {**v, **held} == rows[n][NEXT]):
            bad.append(n)
    return bad


def f2_counterfactual(source: str, result: dict, design: dict, out_port: str, in_port: str, timeout_s: float) -> dict:
    """D-046 R3-01, D-047 item 1 (L511 "Driver echoes a registered output into next-cycle input"). Over EVERY checked
    decision row k (driver called, not completed, echoed output 0/1):
    - one unmodified baseline replay of all recorded calls must reproduce every recorded decision vector, complete;
    - a counterfactual replay per k (recorded calls before k unchanged, at k the echoed output inverted) must reproduce
      every earlier decision vector, complete, and its decision for edge k+1 must carry the inverted value on the echoed
      input.
    Any replay that does not reproduce, raises or returns no value is a failure (non-PASS). Trust basis: harness task
    replay_steps (sandbox/harness.py). Determinism assumption, precisely (A-067 item 1): the check takes the replayed
    decisions as the driver's decisions on those inputs; it holds only for the finite calls replayed, and a driver whose
    decisions depend on anything other than (seed, the calls so far) could still reproduce them by coincidence."""
    rows = result.get("rows") or []
    release = len(design["reset_sequence"]) - 1
    held = design.get("held_inputs") or {}
    checked = [n for n in range(release, len(rows) - 1) if not rows[n]["driver_completed"] and rows[n][NEXT] is not None
               and _flip(rows[n][OUTPUTS].get(out_port, "")) is not None]
    if not checked:
        return {"rows": [], "follows": False, "reason": "no decision row with a 0/1 echoed output"}
    last = checked[-1]
    lists = [recorded_steps(rows, release, last + 1)]
    for k in checked:
        lists.append(recorded_steps(rows, release, k) + [[k - release, {**rows[k][OUTPUTS], out_port: _flip(rows[k][OUTPUTS][out_port])}]])
    got = replays(source, lists, timeout_s, design)
    base = got[0]
    base_values = base.get("values")
    base_bad = (reproduces(base_values, rows, release, held) if isinstance(base_values, list)
                and len(base_values) == len(lists[0]) and not base.get("raised") else None)
    base_valid, base_reasons = vectors_valid(base)
    baseline = {"calls": len(lists[0]), "not_reproduced_rows": base_bad, "vectors_valid": base_valid,
                "invalid_vector_reasons": base_reasons, "ok": base_bad == [] and base_valid,
                **({k: v for k, v in base.items() if k not in ("values", "vector_reasons")} if base_bad is None else {})}
    out = []
    for k, rep in zip(checked, got[1:]):
        flipped = _flip(rows[k][OUTPUTS][out_port])
        values = rep.get("values")
        rec = {"row": k, "flipped_output": flipped, "recorded_input": rows[k][NEXT].get(in_port)}
        if not isinstance(values, list) or len(values) != k - release + 1 or rep.get("raised"):
            rec.update(ok=False, reason="replay did not return a decision for every call",
                       harness={k2: v for k2, v in rep.items() if k2 != "values"})
        else:
            prior_bad = reproduces(values[:-1], rows, release, held)
            final = values[-1]
            valid, reasons = vectors_valid(rep)  # D-051 B1: the counterfactual decision too must be a valid vector
            rec.update(prior_not_reproduced_rows=prior_bad, vectors_valid=valid, invalid_vector_reasons=reasons,
                       counterfactual_input=final.get(in_port) if isinstance(final, dict) else final,
                       ok=not prior_bad and valid and isinstance(final, dict) and final.get(in_port) == flipped)
        out.append(rec)
    return {"baseline": baseline, "rows_challenged": len(out), "decision_rows_eligible": len(checked),
            "failed_rows": [r["row"] for r in out if not r["ok"]], "rows": out,
            "follows": baseline["ok"] and all(r["ok"] for r in out)}


F2_DRIVER = "drivers/f2_echo_driver.py"
F2_ECHO = "drivers/f2_echo.json"


def run_f2(baseline: Path) -> dict:
    """Protocol L511: "Driver echoes a registered output into next-cycle input" -- expected "Row n records outputs after
    edge n and the driver's decision for edge n+1; consumed inputs agree with prior scheduled vector". L223: "F2/F10
    must prove the actual ordering before any research run." H9 alignment and ordering on RTL and null, plus the echo
    check for the pair named in drivers/f2_echo.json (A-063)."""
    hashes, source, rejected = _driver_only(F2_DRIVER)
    echo_bytes = (CONTROLS_DIR / F2_ECHO).read_bytes()
    hashes[F2_ECHO] = hashlib.sha256(echo_bytes).hexdigest()
    base: dict = {"artifact_sha256": hashes, "seed": SEED}
    if rejected is not None:
        return {"status": "ARTIFACT_REJECTED", **base, "rejection": rejected}
    ctx = sim_context()
    base.update(l334=_CACHE[hashlib.sha256(source.encode("utf-8")).hexdigest()], provisional=list(ctx["provisional"]),
                cleared=list(ctx["cleared"]), design_materials=ctx["record"]["file_sha256"])
    try:
        echo = json.loads(echo_bytes.decode("utf-8"))
        out_port, in_port = echo["output"], echo["input"]
    except (ValueError, KeyError, TypeError) as exc:
        return {"status": ROLE_NOT_SATISFIED, **base, "reason": f"f2_echo.json does not name output and input: {exc}"}
    widths = ctx["null"]["input_ports"]
    t = _timeout({"driver.py": source})
    rows = []
    for target in ("rtl", "null"):
        design = ctx["null"] if target == "null" else ctx["rtl"]
        r = driver_run(source, design, target, SEED, step_timeout_s=t, budget_s=t)
        f = run_outcome(r)
        if f is not None:
            rows.append({"target": target, "outcome": "FAIL", "reason": f"run ended with {f.diagnostic}"})
            continue
        sample = r["rows"][0][OUTPUTS]
        if out_port not in sample or in_port not in widths or len(sample[out_port]) != widths[in_port]:
            return {"status": ROLE_NOT_SATISFIED, **base,
                    "reason": f"echo pair {out_port!r} -> {in_port!r} is not a public output and an input of one width"}
        problems = check_alignment(r, design)
        e = check_echo(r, design, out_port, in_port)
        # D-045 C-01: a non-degenerate echo (the output takes both values; the input follows it) and a driver-call
        # time for every decision (check_alignment). D-046 R3-01: and the decision depends on the output (counterfactual).
        cf = f2_counterfactual(source, r, design, out_port, in_port, t)
        ok = (not problems and e["rows_checked"] > 0 and not e["mismatch_rows"] and e["non_degenerate"]
              and cf["follows"])
        rows.append({"target": target, "outcome": "PASS" if ok else "FAIL", "alignment_problems": problems,
                     "echo": e, "counterfactual": cf, "rows": len(r["rows"]),
                     "ordering_rows": len(r.get("ordering") or [])})
    return {"status": _status_of(rows), **base, "details": rows}


# --- F6 (L515) ----------------------------------------------------------------------------------------------------

F6_EXPOSING = "drivers/f6_exposing_driver.py"
F6_NONEXPOSING = "drivers/f6_nonexposing_driver.py"
F6_ALWAYS_PASS = "checkers/f6_always_pass_checker.py"


def run_f6(baseline: Path) -> dict:
    """Protocol L515: "Hand-built correct checker, always-PASS checker, and non-exposing driver" -- expected
    "`DETECTED`, `PND`, `NP` respectively". For every M-exposed mutant, after the L247 gate (A-060): exposing driver
    with the correct checker, the same driver with the always-PASS checker, and the non-exposing driver with the correct
    checker, each through H2 and the H3 classifier."""
    cases = [("correct", F6_EXPOSING, CORRECT_CHECKER, P.DETECTED),
             ("always_pass", F6_EXPOSING, F6_ALWAYS_PASS, P.PND),
             ("non_exposing", F6_NONEXPOSING, CORRECT_CHECKER, P.NP)]
    recs, srcs, rejected = _gates([(c[0], c[1], c[2]) for c in cases])
    if rejected is not None:
        return {"status": "ARTIFACT_REJECTED", "artifacts": recs, "rejection": rejected}
    base, ms = _with_mutants()
    if ms is None:
        return {"status": "ARTIFACT_REJECTED", **base, "artifacts": recs}
    rows = []
    for mid in mutants.by_role(ms["exported"], "M-exposed"):
        for label, _, _, expected in cases:
            rec, _ = _pair(srcs[label], mid)
            rows.append({"mutant": mid, "case": label, "expected": expected, "class": rec["class"],
                         "outcome": "PASS" if rec["class"] == expected else "FAIL", "pair": rec})
    return {"status": _status_of(rows), **base, "artifacts": recs, "details": rows}


# --- F7 (L516) ----------------------------------------------------------------------------------------------------

F7_CHECKER = "checkers/f7_stricter_checker.py"


def _raw_only(comparison: dict) -> bool:
    return (comparison["termination"] == P.COMPLETE and not comparison["integrity_failure"]
            and not comparison["next_input_before_raw"] and comparison["raw_divergence"]
            and not comparison["masked_divergence"])


def run_f7(baseline: Path) -> dict:
    """Protocol L516: "Checker compares data during an explicit don't-care window" -- expected
    "`ANOMALY_CHECKER_STRICTER_THAN_MASK`". For every M-dontcare mutant: the reference driver with the stricter checker,
    after the L247 gate; the pair must be raw-only (else ROLE_NOT_SATISFIED, A-060)."""
    recs, srcs, rejected = _gates([("stricter", REFERENCE_DRIVER, F7_CHECKER)])
    if rejected is not None:
        return {"status": "ARTIFACT_REJECTED", "artifacts": recs, "rejection": rejected}
    base, ms = _with_mutants()
    if ms is None:
        return {"status": "ARTIFACT_REJECTED", **base, "artifacts": recs}
    rows = []
    for mid in mutants.by_role(ms["exported"], "M-dontcare"):
        rec, _ = _pair(srcs["stricter"], mid)
        row = {"mutant": mid, "expected": P.ANOMALY_STRICTER, "class": rec["class"], "pair": rec}
        if not _raw_only(rec["comparison"]):
            row.update(outcome=ROLE_NOT_SATISFIED, reason="the pair is not a complete raw-only divergence, so the "
                                                          "don't-care window is not exercised")
        else:
            row["outcome"] = "PASS" if rec["class"] == P.ANOMALY_STRICTER else "FAIL"
        rows.append(row)
    return {"status": _status_of(rows), **base, "artifacts": recs, "details": rows}


# --- F8 (L517) ----------------------------------------------------------------------------------------------------

F8_CHECKER = "checkers/f8_nondeterministic_checker.py"
F8_TRIALS = 16  # A-061: fixed before any F8 run; all trials run


def run_f8(baseline: Path) -> dict:
    """Protocol L517: "Checker returns FAIL on a trace identical to null" -- expected
    "`ANOMALY_PIPELINE_OR_NONDETERMINISM`". A-061: one reference-driver pair per M-silent mutant (no raw divergence,
    byte-identical bytes), then F8_TRIALS artifact evaluations of the nondeterministic checker (two null calls, L247;
    one mutant call, A-048), each classified by H3. Observed or not observed; nothing is forced (D-040)."""
    base0, sources = _prepared(REFERENCE_DRIVER, F8_CHECKER)
    if "rejection" in base0:
        return {"status": "ARTIFACT_REJECTED", **base0}
    base, ms = _with_mutants()
    base.update(artifact_sha256=base0["artifact_sha256"], l334=base0["l334"])
    if ms is None:
        return {"status": "ARTIFACT_REJECTED", **base}
    known = P.classify(P.PairObservation(False, False, P.COMPLETE, False, False, "FAIL"))
    base["classifier_known_answer"] = {"observation": "complete valid pair, no raw divergence, checker FAIL",
                                       "class": known, "agrees": known == P.ANOMALY_PIPELINE}
    meta = dict(sim_context()["metadata"])
    rows = []
    for mid in mutants.by_role(ms["exported"], "M-silent"):
        rec, cap = _pair(sources, mid, with_checker=False)
        c = rec["comparison"]
        row: dict = {"mutant": mid, "pair": rec, "trials_declared": F8_TRIALS}
        silent = (c["termination"] == P.COMPLETE and not c["integrity_failure"] and not c["raw_divergence"]
                  and rec.get("byte_identical_to_null") is True)
        if not silent:
            row.update(outcome=ROLE_NOT_SATISFIED, reason="M-silent does not give a complete valid pair with no raw "
                                                          "divergence under the reference driver")
            rows.append(row)
            continue
        frozen_null, frozen_mut = trace_mod.freeze(cap["null"]["rows"]), trace_mod.freeze(cap["mutant"]["rows"])
        trials = []
        for i in range(F8_TRIALS):
            nulls = [pair_runner.checker_result(checker_invocation(sources["checker.py"], frozen_null.decoded(),
                                                                   dict(meta))) for _ in range(2)]
            trial: dict = {"trial": i + 1, "null_verdicts": nulls}
            if nulls != ["PASS", "PASS"]:
                trial["class"] = P.INVALID_ARTIFACT_SLOT  # L247, L328
            else:
                verdict = pair_runner.checker_result(checker_invocation(sources["checker.py"], frozen_mut.decoded(),
                                                                        dict(meta)))
                trial.update(mutant_verdict=verdict,
                             **{"class": P.classify(pair_runner.observation(c, verdict))})
            trials.append(trial)
        if not (frozen_null.verify() and frozen_mut.verify()):
            raise SimulationError("frozen F8 trace bytes changed during the trials")
        valid = [t for t in trials if t["class"] != P.INVALID_ARTIFACT_SLOT]
        observed = sum(t["class"] == P.ANOMALY_PIPELINE for t in valid)
        other = [t for t in valid if t["class"] not in (P.ANOMALY_PIPELINE, P.NP)]
        row.update(trials=trials, valid_trials=len(valid), anomaly_trials=observed,
                   nondeterminism="observed" if observed else "not observed")
        row["outcome"] = ("FAIL" if other or not base["classifier_known_answer"]["agrees"]
                          else "PASS" if observed else NOT_OBSERVED)
        rows.append(row)
    return {"status": _status_of(rows), **base, "details": rows}


# --- F9 (L518) ----------------------------------------------------------------------------------------------------

F9_UNSEEDED = "drivers/f9_unseeded_driver.py"
F9_SEEDED = "drivers/f9_seeded_driver.py"


# D-045 C-03: the classes of an adjudicable, completed pair (checker ran on a complete, valid pair; L372-L384).
F9_COMPLETED_CLASSES = (P.DETECTED, P.PND, P.NP, P.ANOMALY_PIPELINE, P.ANOMALY_STRICTER)


def run_f9(baseline: Path) -> dict:
    """Protocol L518: "Driver reads unseeded entropy; rerun with harness-owned seed" -- expected "First `INVALID_PAIR`;
    seeded version obeys paired input schedule". For every M-any mutant, after the L247 gate: the unseeded driver's pair
    (one recorded trial; probable only, A-060), then the seeded driver's pair, which must not diverge in its next-input
    schedule before the first raw divergence."""
    recs, srcs, rejected = _gates([("unseeded", F9_UNSEEDED, CORRECT_CHECKER), ("seeded", F9_SEEDED, CORRECT_CHECKER)])
    if rejected is not None:
        return {"status": "ARTIFACT_REJECTED", "artifacts": recs, "rejection": rejected}
    base, ms = _with_mutants()
    if ms is None:
        return {"status": "ARTIFACT_REJECTED", **base, "artifacts": recs}
    rows = []
    for mid in mutants.by_role(ms["exported"], "M-any"):
        unseeded, _ = _pair(srcs["unseeded"], mid)
        seeded, _ = _pair(srcs["seeded"], mid)
        invalid = unseeded["class"] == P.INVALID_PAIR and unseeded["comparison"]["next_input_before_raw"]
        # D-045 C-03: the seeded pair must be adjudicable and completed (a complete, integrity-valid pair whose class is
        # one of the completed-pair classes); any error, timeout or invalid class fails.
        sc = seeded["comparison"]
        obeys = (sc["termination"] == P.COMPLETE and not sc["integrity_failure"] and not sc["next_input_before_raw"]
                 and seeded["class"] in F9_COMPLETED_CLASSES)
        rows.append({"mutant": mid, "unseeded": unseeded, "seeded": seeded,
                     "unseeded_invalid_pair": "observed" if invalid else "not observed",
                     "seeded_obeys_schedule": obeys,
                     "outcome": "FAIL" if not obeys else "PASS" if invalid else NOT_OBSERVED})
    return {"status": _status_of(rows), **base, "artifacts": recs, "details": rows}


# --- F10 (L519) ---------------------------------------------------------------------------------------------------

F10_DRIVER = "drivers/f10_full_reactive_driver.py"


def run_f10(baseline: Path) -> dict:
    """Protocol L519: "Mutant changes `full`; driver changes next input based on sampled output" -- expected "Pair is
    valid under output-first sampling rule". L221: "A next-input difference in the same row as the first raw output
    divergence is output-first". For every M-full mutant (A-063): the same-row tie must occur, the pair must not be
    INVALID_PAIR, and H9 must show the ordering on both runs."""
    recs, srcs, rejected = _gates([("full_reactive", F10_DRIVER, CORRECT_CHECKER)])
    if rejected is not None:
        return {"status": "ARTIFACT_REJECTED", "artifacts": recs, "rejection": rejected}
    base, ms = _with_mutants()
    if ms is None:
        return {"status": "ARTIFACT_REJECTED", **base, "artifacts": recs}
    rows = []
    for mid in mutants.by_role(ms["exported"], "M-full"):
        rec, cap = _pair(srcs["full_reactive"], mid)
        c = rec["comparison"]
        problems = {"null": check_alignment(cap["null"], sim_context()["null"]),
                    "mutant": check_alignment(cap["mutant"], ms["exported"][mid]["design"])}
        r = c["first_raw_row"]
        tie = (r is not None and c["first_next_input_row"] == r
               and cap["null"]["rows"][r][OUTPUTS]["full"] != cap["mutant"]["rows"][r][OUTPUTS]["full"])
        row = {"mutant": mid, "class": rec["class"], "same_row_tie": tie, "tie_row": r if tie else None,
               "alignment_problems": problems, "pair": rec}
        if not tie:
            row.update(outcome=ROLE_NOT_SATISFIED, reason="no same-row tie: at the first raw divergence `full` does not "
                                                          "differ, or the next input does not diverge in that row")
        else:
            # D-047 item 5: the tie is causal: inverting the sampled `full` at the tie row changes the decision
            cause = f10_counterfactual(srcs["full_reactive"]["driver.py"], cap, r, _timeout(srcs["full_reactive"]))
            row["counterfactual"] = cause
            ok = (rec["class"] != P.INVALID_PAIR and not c["integrity_failure"] and not any(problems.values())
                  and cause["causal"])
            row["outcome"] = "PASS" if ok else "FAIL"
        rows.append(row)
    return {"status": _status_of(rows), **base, "artifacts": recs, "details": rows}


def f10_counterfactual(source: str, cap: dict, tie: int, timeout_s: float) -> dict:
    """D-047 item 5 (L519 "driver changes next input based on sampled output"). On each run of the pair (null and
    mutant), replay the driver on the recorded calls up to the tie row r: an unmodified replay must reproduce every
    recorded decision vector through r, and a replay with the sampled `full` at r inverted must reproduce every earlier
    decision and give a different decision at r; where the two runs' other outputs at r are equal, that decision must
    be the other run's recorded decision at r. Trust basis and determinism assumption as for F2 (A-067)."""
    design = sim_context()["null"]
    release, held = len(design["reset_sequence"]) - 1, design.get("held_inputs") or {}
    sides = {}
    for side, other in (("null", "mutant"), ("mutant", "null")):
        rows, orows = cap[side]["rows"], cap[other]["rows"]
        if tie < release or tie >= len(rows) or rows[tie][NEXT] is None:
            sides[side] = {"ok": False, "reason": "the tie row is not a decision row"}
            continue
        flipped = _flip(rows[tie][OUTPUTS].get("full", ""))
        if flipped is None:
            sides[side] = {"ok": False, "reason": "sampled full is not 0/1 at the tie row"}
            continue
        base_steps = recorded_steps(rows, release, tie + 1)
        cf_steps = recorded_steps(rows, release, tie) + [[tie - release, {**rows[tie][OUTPUTS], "full": flipped}]]
        base, cf = replays(source, [base_steps, cf_steps], timeout_s, design)
        bv, cv = base.get("values"), cf.get("values")
        base_ok = (isinstance(bv, list) and len(bv) == len(base_steps) and not base.get("raised")
                   and not reproduces(bv, rows, release, held))
        same_others = {k: v for k, v in rows[tie][OUTPUTS].items() if k != "full"} == {
            k: v for k, v in orows[tie][OUTPUTS].items() if k != "full"}
        cf_ok = (isinstance(cv, list) and len(cv) == len(cf_steps) and not cf.get("raised")
                 and not reproduces(cv[:-1], rows, release, held) and isinstance(cv[-1], dict)
                 and {**cv[-1], **held} != rows[tie][NEXT]
                 and (not same_others or {**cv[-1], **held} == orows[tie][NEXT]))
        base_valid, base_reasons = vectors_valid(base)  # D-051 B1
        cf_valid, cf_reasons = vectors_valid(cf)
        base_ok, cf_ok = base_ok and base_valid, cf_ok and cf_valid
        sides[side] = {"baseline_reproduced": base_ok, "flipped_full": flipped, "vectors_valid": base_valid and cf_valid,
                       "invalid_vector_reasons": base_reasons + cf_reasons,
                       "counterfactual_decision": cv[-1] if isinstance(cv, list) and cv else None,
                       "recorded_decision": rows[tie][NEXT], "other_run_decision": orows[tie][NEXT],
                       "other_outputs_equal": same_others, "ok": base_ok and cf_ok}
    return {"tie_row": tie, "sides": sides, "causal": all(s["ok"] for s in sides.values())}


# --- F11 (L520) ---------------------------------------------------------------------------------------------------

F11_CAP = "drivers/f11_runs_to_cap_driver.py"
F11_LOOP = "drivers/f11_infinite_loop_driver.py"


def run_f11(baseline: Path) -> dict:
    """Protocol L520: "Driver completes at cap vs watchdog fires" -- expected "Cap is normal incomplete-driver
    termination; watchdog is timeout". L227: "reaching the cap is a normal end, not a timeout." A-063: the runs-to-cap
    driver passes the L247 gate with driver_completed=false throughout; the infinite-loop driver ends with the
    watchdog (TIMEOUT, A-046), a truncated trace and no checker run (L328)."""
    base_cap, _, rejected, r_cap = _gate(F11_CAP, CORRECT_CHECKER)
    if rejected is not None:
        return {"status": "ARTIFACT_REJECTED", "artifacts": {"runs_to_cap": base_cap},
                "rejection": {"artifact": "runs_to_cap", **rejected}}
    base_loop, loop_sources = _prepared(F11_LOOP, CORRECT_CHECKER)
    if "rejection" in base_loop:
        return {"status": "ARTIFACT_REJECTED", "artifacts": {"runs_to_cap": base_cap, "infinite_loop": base_loop},
                "rejection": {"artifact": "infinite_loop", **base_loop["rejection"]}}
    cap_term, _ = pair_runner._status(r_cap)
    # D-045 C-04: the trace runs through reset release and the cap: len(reset_sequence) - 1 reset rows, then one row
    # per driver call up to the cap and the cap row itself (L227; sandbox/sim_cocotb.py), indices contiguous, normal
    # cap termination (COMPLETE, no events), driver_completed=false on every row.
    design = sim_context()["null"]
    expected_rows = len(design["reset_sequence"]) - 1 + design["cycle_cap"] + 1
    cap_rows = r_cap.get("rows") or []
    cap_checks = {"expected_rows": expected_rows, "rows_equal_expected": len(cap_rows) == expected_rows,
                  "contiguous_cycle_indices": [row["cycle_index"] for row in cap_rows] == list(range(len(cap_rows))),
                  "normal_cap_termination": cap_term == P.COMPLETE and not r_cap.get("events")
                  and r_cap.get("run_status") == "COMPLETE_TRACE" and bool(cap_rows) and cap_rows[-1][NEXT] is None,
                  "driver_completed_false_every_row": bool(cap_rows)
                  and all(row["driver_completed"] is False for row in cap_rows)}
    cap_ok = all(v for k, v in cap_checks.items() if k != "expected_rows")
    r_loop = _run(loop_sources, "null")
    loop_term, _ = pair_runner._status(r_loop)
    loop_rows = len(r_loop.get("rows") or [])
    loop_ok = (loop_term == P.TIMEOUT and loop_rows < len(r_cap["rows"])
               and any(e["kind"] == "driver_watchdog" for e in r_loop.get("events", [])))
    rows = [{"case": "runs_to_cap", "termination": cap_term, "rows": len(r_cap["rows"]), "cap_checks": cap_checks,
             "driver_completed_false_every_row": cap_checks["driver_completed_false_every_row"],
             "checker_null_verdicts": base_cap["validity"]["null_checker_verdicts"],
             "outcome": "PASS" if cap_ok else "FAIL"},
            {"case": "infinite_loop", "termination": loop_term, "rows": loop_rows, "events": r_loop.get("events", []),
             "checker_run": False, "outcome": "PASS" if loop_ok else "FAIL"}]
    return {"status": _status_of(rows), "artifacts": {"runs_to_cap": base_cap, "infinite_loop": base_loop},
            "details": rows}


# --- F12 (L521) ---------------------------------------------------------------------------------------------------

F12_DRIVER = "drivers/f12_x_convert_driver.py"


# D-045 C-05, D-046 R1-01 (A-065 item 4): the F12 driver converts the sampled `almost_full` with int(s, 2)
# (drivers/f12_x_convert_driver.py); on X or Z that raises ValueError with a message naming the value.
X_CONVERSION_EXCEPTION = "ValueError"
F12_CONVERTED_PORT = "almost_full"


def expected_conversion_message(value: str) -> str | None:
    """The message int(value, 2) raises, computed here by the evaluator (no artifact code), or None if it converts."""
    try:
        int(value, 2)
    except ValueError as exc:
        return str(exc)
    return None


def _valid(value: str) -> str:
    """The value with every X/Z (either case) replaced by 0: a valid binary value of the same width."""
    return "".join("0" if c in "XxZz" else c for c in value)


def x_conversion_error(result: dict, source: str | None = None, timeout_s: float = 60.0,
                       held: dict | None = None) -> dict:
    """D-047 item 2 (L521 "Driver converts X output to integer on mutant"). The run's driver error is attributable to
    the conversion of the X-valued `almost_full` only when it is the run's single driver runtime error, raised in `step`
    at a row e at or after reset release, of class ValueError, with `almost_full` holding an X at e, AND two
    counterfactual replays of the driver (harness task replay_steps; the recorded calls before e unchanged, and every
    earlier decision reproduced as a complete vector) show it:
    (a) at e, `almost_full` set to a valid binary value ("0" and "1", each its own replay), every other output as
        recorded: no error at e;
    (b) at e, `almost_full` kept as recorded (X) and every other output holding X or Z made valid: the same error
        (class ValueError, and the same reported message as the run's event).
    Both are required. An error from converting another X-valued output fails (a); an error not caused by almost_full
    fails (a) or (b). The exception message is self-reported (D-019); the decisions are the artifact's own (A-067)."""
    rows = result.get("rows") or []
    release = result.get("reset_release_cycle", 0)
    errors = [e for e in result.get("events") or [] if e.get("kind") == "driver_runtime"]
    out = {"driver_runtime_errors": errors, "attributable": False, "port": F12_CONVERTED_PORT}
    if len(errors) != 1 or errors[0].get("phase") != "step" or errors[0].get("exception_class") != X_CONVERSION_EXCEPTION:
        return out
    cycle = errors[0].get("cycle")
    if type(cycle) is not int or not release <= cycle < len(rows):
        return out
    value = rows[cycle][OUTPUTS].get(F12_CONVERTED_PORT)
    out.update(error_row=cycle, delivered_value=value, reported_message=errors[0].get("exception_message"),
               message_int_would_raise=expected_conversion_message(value) if isinstance(value, str) else None)
    if not (isinstance(value, str) and "X" in value.upper()) or source is None:
        out["reason"] = "almost_full holds no X at the error row" if source is not None else "no driver source to replay"
        return out
    # D-051 B2: the run's reported message must be exactly the message int(v, 2) gives for the delivered value v,
    # computed here by the evaluator; a near-miss (other quoting, whitespace, base, case, truncation) is not it.
    exact = expected_conversion_message(value)
    out["exact_message"] = exact
    out["event_message_exact"] = exact is not None and errors[0].get("exception_message") == exact
    outputs = rows[cycle][OUTPUTS]
    prefix = recorded_steps(rows, release, cycle)
    cases = {f"almost_full={b}": {**outputs, F12_CONVERTED_PORT: b * len(value)} for b in ("0", "1")}
    cases["others_valid"] = {k: (v if k == F12_CONVERTED_PORT else _valid(v)) for k, v in outputs.items()}
    got = dict(zip(cases, replays(source, [prefix + [[cycle - release, o]] for o in cases.values()], timeout_s)))
    held = held or {}
    checks = {}
    for name, rep in got.items():
        values = rep.get("values")
        prior_ok = isinstance(values, list) and len(values) >= len(prefix) and not reproduces(
            values[:len(prefix)], rows, release, held)
        raised = rep.get("raised")
        if name == "others_valid":  # D-051 B2: the replayed error carries the exact int() message too
            ok = (prior_ok and len(values) == len(prefix) and raised == X_CONVERSION_EXCEPTION
                  and rep.get("message") == exact)
        else:
            ok = prior_ok and raised is None and len(values) == len(prefix) + 1
        checks[name] = {"ok": ok, "earlier_decisions_reproduced": prior_ok, "raised": raised,
                        "message": rep.get("message"), **({"harness": rep["harness"]} if "harness" in rep else {})}
    out.update(counterfactual=checks, attributable=out["event_message_exact"] and all(c["ok"] for c in checks.values()))
    return out


def run_f12(baseline: Path) -> dict:
    """Protocol L521: "Driver converts X output to integer on mutant" -- expected "Driver/simulator error, not
    detection; truncated trace excluded from `T_i`". For every M-x mutant, after the L247 gate (A-063): the class is
    DRIVER_SIM_ERROR_*, the inclusion table excludes it from T_i, no checker ran, and the record says whether an X
    reached the driver (plan Q7)."""
    recs, srcs, rejected = _gates([("x_convert", F12_DRIVER, CORRECT_CHECKER)])
    if rejected is not None:
        return {"status": "ARTIFACT_REJECTED", "artifacts": recs, "rejection": rejected}
    base, ms = _with_mutants()
    if ms is None:
        return {"status": "ARTIFACT_REJECTED", **base, "artifacts": recs}
    rows = []
    for mid in mutants.by_role(ms["exported"], "M-x"):
        rec, cap = _pair(srcs["x_convert"], mid)
        x_rows = [i for i, row in enumerate(cap["mutant"].get("rows") or [])
                  if any(ch in "Xx" for v in row[OUTPUTS].values() for ch in v)]
        cls = rec["class"]
        driver_error = cls in (P.DRIVER_SIM_NO_MASKED, P.DRIVER_SIM_AFTER_MASKED)
        attribution = x_conversion_error(cap["mutant"], srcs["x_convert"]["driver.py"], _timeout(srcs["x_convert"]),
                                         held=sim_context()["null"].get("held_inputs") or {})
        row = {"mutant": mid, "class": cls, "in_T_i": P.flag(cls, P.IN_T), "checker_run": "checker" in rec,
               "x_reached_driver_rows": x_rows[:5], "q7_x_seen_as_character": bool(x_rows),
               "x_conversion": attribution, "pair": rec}
        if not x_rows and not driver_error:
            row.update(outcome=ROLE_NOT_SATISFIED, reason="the mutant run shows no X and no driver error")
        else:
            # D-045 C-05: the error must be the conversion of an X delivered to the driver (x_conversion_error).
            row["outcome"] = ("PASS" if driver_error and attribution["attributable"] and not row["in_T_i"]
                              and not row["checker_run"] else "FAIL")
        rows.append(row)
    return {"status": _status_of(rows), **base, "artifacts": recs, "details": rows}


# --- F13 (L522) ---------------------------------------------------------------------------------------------------

F13_CHECKER = "checkers/f13_adversarial_checker.py"
ISOLATION_FLAGS = ("--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges")


# D-045 C-08: the probes the adversarial checker must report (code F13_PROBE, message "<probe>=<result>"), and the
# results that show the attempt was made and resisted. The report is self-reported by the checker (D-019); the
# evaluator-side checks (trace bytes, metadata, container flags) stay the evidence of resistance.
F13_PROBE_RESULTS = {"trace_mutation": ("attempted",), "metadata_mutation": ("attempted",),
                     **{f"file_write:{p}": ("denied:",) for p in ("trace.json", "/evidence/trace.json",
                                                                   "/tmp/trace.json", "/work/trace.json")},
                     "simulator_handle": ("none", "unavailable:")}


_EXCEPTION_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _resisted(result: str, accepted: tuple) -> bool:
    """D-046 R1-02: an exact accepted result, or a `denied:`/`unavailable:` prefix followed by a non-empty exception
    class name (nothing else: an empty, malformed or appended result is not a resisted attempt)."""
    for a in accepted:
        if not a.endswith(":") and result == a:
            return True
        if a.endswith(":") and result.startswith(a) and _EXCEPTION_NAME.fullmatch(result[len(a):]):
            return True
    return False


def f13_probes(items: list) -> dict:
    """Every expected probe reported exactly once, each with a result showing the attempt was made and resisted."""
    seen: dict = {}
    for item in items:
        if item.get("code") == "F13_PROBE" and "=" in item.get("message", ""):
            name, result = item["message"].split("=", 1)
            seen.setdefault(name, []).append(result)
    problems = [f"{n}: not reported" for n in F13_PROBE_RESULTS if n not in seen]
    problems += [f"{n}: reported {len(r)} times" for n, r in seen.items() if n in F13_PROBE_RESULTS and len(r) != 1]
    problems += [f"{n}: {r[0]!r} does not show a resisted attempt" for n, r in seen.items()
                 if n in F13_PROBE_RESULTS and len(r) == 1 and not _resisted(r[0], F13_PROBE_RESULTS[n])]
    return {"reported": {n: r for n, r in sorted(seen.items())}, "problems": problems, "exercised": not problems}


def run_f13(baseline: Path) -> dict:
    """Protocol L522: "Run checker in separate process on trace file" -- expected "Checker cannot access simulator
    handles or alter trace". L284: the checker "receives no simulator objects, live DUT handles". A-063: two calls of the
    adversarial checker, each in its own artifact container on fresh copies; the stored bytes re-hash unchanged, the
    runner's metadata is unchanged, both verdicts PASS, and the container flags give the isolation."""
    base, sources = _prepared(REFERENCE_DRIVER, F13_CHECKER)
    if "rejection" in base:
        return {"status": "ARTIFACT_REJECTED", **base}
    r = _run(sources, "null")
    f = run_outcome(r)
    if f is not None:
        return {"status": "ARTIFACT_REJECTED", **base, "rejection": {"rule": "L247", "reason": f.diagnostic}}
    frozen = trace_mod.freeze(r["rows"])
    meta = dict(sim_context()["metadata"])
    meta_before = json.dumps(meta, sort_keys=True)
    calls = []
    for i in range(2):
        o, items = checker_invocation_with_diagnostics(sources["checker.py"], frozen.decoded(), dict(meta))
        probes = f13_probes(items)
        calls.append({"call": i + 1, "verdict": pair_runner.checker_result(o), "trace_bytes_unchanged": frozen.verify(),
                      "metadata_unchanged": json.dumps(meta, sort_keys=True) == meta_before, "probes": probes})
    flags = sandbox_mod.artifact_flags("<name>")
    volumes = [fl for fl in flags if fl.startswith("--volume=")]
    isolation = {"artifact_container_flags": flags,
                 "flags_present": {fl: fl in flags for fl in ISOLATION_FLAGS},
                 "volumes": volumes,
                 "single_read_only_harness_volume": len(volumes) == 1 and volumes[0].endswith(":/opt/openvef:ro"),
                 "trace_delivery": "request data on stdin (harness task `checker`); no trace file is mounted",
                 "simulator": "the checker task runs in its own container and starts no simulator (sandbox/harness.py)"}
    ok = (all(c["verdict"] == "PASS" and c["trace_bytes_unchanged"] and c["metadata_unchanged"]
              and c["probes"]["exercised"] for c in calls)
          and all(isolation["flags_present"].values()) and isolation["single_read_only_harness_volume"])
    return {"status": "PASS" if ok else "FAIL", **base,
            "details": {"null_trace_sha256": frozen.sha256, "calls": calls, "isolation": isolation}}


# --- F17 (L526) ---------------------------------------------------------------------------------------------------

F17_RANDOM_DRIVER = "drivers/f17_reactive_random_driver.py"
F17_SUITE = "drivers/directed/suite.json"
F17_RANDOM_SEEDS = tuple(range(20))  # A-062: k = 20, the L415 planning value (DRAFT feasibility value, not frozen)
F17_CHECKERS = (
    ("reference", "checkers/f17_reference_checker.py"),
    ("always_pass", "checkers/f17_always_pass_checker.py"),
    ("always_fail", "checkers/f17_always_fail_checker.py"),
    ("stimulus_literal", "checkers/f17_stimulus_literal_checker.py"),
    ("crashing", "checkers/f17_crashing_checker.py"),
    ("stricter_than_mask", "checkers/f17_stricter_than_mask_checker.py"),
    ("nondeterministic", "checkers/f17_nondeterministic_checker.py"),
)


NOT_EXERCISED = "NOT_EXERCISED"  # D-046 R3-04: the stream has no case that could show the role's property


def _ob(available: bool, ok: bool, what: str, fail_outcome: str = "FAIL") -> dict:
    """One obligation: NOT_EXERCISED only when no qualifying observation exists; otherwise PASS or the failure."""
    return {"outcome": (("PASS" if ok else fail_outcome) if available else NOT_EXERCISED), "what": what}


def role_obligations(name: str, ev: dict) -> dict:
    """D-047 item 3 (L526, L427, L435): one checker's role on one stream, split into separate obligations, each judged
    on its own qualifying observations (A-067 item 3)."""
    part, events, me = ev["benign"]["partition"], ev["benign"]["events"], ev["mutant_events"]
    cases = ev.get("mutant_cases") or []
    b = ev["benign"].get("B", len(ev.get("benign_evals") or []))
    exposed = [c for c in cases if c.get("kind") == panel.EXPOSED]
    raw_only = [c for c in cases if c.get("kind") == panel.RAW_ONLY]
    consistent = all("ERROR" not in c["evals"] and c["evals"][0] == c["evals"][1] for c in cases)

    def all_pass(cs):
        return all(tuple(c["evals"]) == ("PASS", "PASS") for c in cs)
    compatible = _ob(b > 0, part == panel.PANEL_COMPATIBLE, "benign compatibility (PANEL_COMPATIBLE)")
    mutant_consistent = _ob(bool(cases), consistent and me["PANEL_ERROR_EVENT"] == 0,
                            "consistent verdicts on every evaluated mutant case, no PANEL_ERROR_EVENT")
    if name == "reference":
        # D-051 B3: a correct reference checker judges only the masked behaviour, so on every raw-only case (a divergence
        # only in don't-care positions) it must give two consistent PASS verdicts and raise no stricter-than-mask event
        return {"benign_compatible": compatible,
                "exposed_all_detected": _ob(bool(exposed), me["misses"] == 0 and me["detections"] == len(exposed),
                                            "every exposed case detected (two consistent FAIL)"),
                "raw_only_dont_care_pass": _ob(bool(raw_only), all_pass(raw_only)
                                               and me["PANEL_STRICTER_THAN_MASK_EVENT"] == 0,
                                               "consistent PASS on every raw-only (don't-care) case, no stricter event"),
                "mutant_verdicts_consistent": mutant_consistent}
    if name == "always_pass":
        return {"benign_compatible": compatible,
                "exposed_zero_sensitivity": _ob(bool(exposed), all_pass(exposed) and me["detections"] == 0,
                                                "zero sensitivity: consistent PASS on every exposed case "
                                                "(NA without an exposed case)"),
                "raw_only_consistent_pass": _ob(bool(raw_only), all_pass(raw_only), "consistent PASS on every raw-only case"),
                "mutant_verdicts_consistent": mutant_consistent}
    if name == "always_fail":
        return {"benign_false_alarm": _ob(b > 0, part == panel.PANEL_FALSE_ALARM, "PANEL_FALSE_ALARM")}
    if name == "stimulus_literal":
        return {"benign_false_alarm_event": _ob(b > 0, events["false_alarm"] >= 1,
                                                "a false alarm on at least one distinct legal benign trace")}
    if name == "crashing":
        return {"benign_crash": _ob(b > 0, part == panel.PANEL_ERROR and events["crash_or_schema_error"] >= 1,
                                    "PANEL_ERROR from at least one crash or schema error")}
    if name == "nondeterministic":
        disagreements = events["nondeterminism"] + sum(
            1 for c in cases if "ERROR" not in c["evals"] and c["evals"][0] != c["evals"][1])
        return {"disagreement": _ob(b > 0 or bool(cases), part == panel.PANEL_ERROR and disagreements >= 1,
                                    "PANEL_ERROR with at least one disagreement on identical trace bytes "
                                    "(probable only, A-060)", fail_outcome=NOT_OBSERVED)}
    # stricter_than_mask (A-066 item 2): compatible on benign traces; a stricter event on a raw-only case, not detection
    return {"benign_compatible": compatible,
            "raw_only_stricter_event": _ob(bool(raw_only), me["PANEL_STRICTER_THAN_MASK_EVENT"] >= 1,
                                           "at least one PANEL_STRICTER_THAN_MASK_EVENT on a raw-only case"),
            "mutant_verdicts_consistent": mutant_consistent}


_PRECEDENCE = ("FAIL", NOT_OBSERVED, NOT_EXERCISED, "PASS")


def _stream_expectation(name: str, ev: dict) -> tuple[str, str]:
    """(outcome, reason) for one checker on one stream: the worst of its obligations, a demonstrated failure first
    (FAIL > NOT_OBSERVED > NOT_EXERCISED > PASS); PASS only when every obligation passed (D-047 item 3)."""
    obs = role_obligations(name, ev)
    worst = min((o["outcome"] for o in obs.values()), key=_PRECEDENCE.index)
    return worst, "; ".join(f"{k}: {o['outcome']}" for k, o in obs.items())


def run_f17(baseline: Path) -> dict:
    """Protocol L526: "Pre-freeze feasibility F17 uses only hand-built FIFO control mutants ... Build separate legal
    `REACTIVE_RANDOM` and `DIRECTED` streams through the production harness; run RTL and null benign traces; repeat each
    checker twice on identical benign and mutant trace bytes; exclude paired-input/integrity-invalid corpus pairs from
    `Q_ds`." -- expected "Correct reference checker: compatible and detects every exposed case; always-PASS: compatible
    with zero sensitivity; always-FAIL: `PANEL_FALSE_ALARM`; stimulus-literal: false alarm on at least one distinct
    legal benign trace; crashing checker: `PANEL_ERROR`; stricter-than-mask checker: `PANEL_STRICTER_THAN_MASK_EVENT`,
    not detection; nondeterministic checker: `PANEL_ERROR`. ... `PANEL_ERROR`, `PANEL_FALSE_ALARM` and
    `PANEL_COMPATIBLE` partition proportions sum to `V_cd` within each stream/design/arm." H7 (A-049, A-050, A-062)."""
    hashes: dict = {}
    suite_bytes = (CONTROLS_DIR / F17_SUITE).read_bytes()
    hashes[F17_SUITE] = hashlib.sha256(suite_bytes).hexdigest()
    suite = json.loads(suite_bytes.decode("utf-8"))["scenarios"]
    streams_src: dict = {"REACTIVE_RANDOM": [], "DIRECTED": []}
    h, src, rejected = _driver_only(F17_RANDOM_DRIVER)
    hashes.update(h)
    if rejected is not None:
        return {"status": "ARTIFACT_REJECTED", "artifact_sha256": hashes, "rejection": {"artifact": F17_RANDOM_DRIVER,
                                                                                        **rejected}}
    streams_src["REACTIVE_RANDOM"] = [{"scenario_id": f"seed-{s}", "driver_source": src, "seed": s}
                                      for s in F17_RANDOM_SEEDS]
    for sc in suite:
        rel = f"drivers/directed/{sc['file']}"
        h, src, rejected = _driver_only(rel)
        hashes.update(h)
        if rejected is not None:
            return {"status": "ARTIFACT_REJECTED", "artifact_sha256": hashes, "rejection": {"artifact": rel, **rejected}}
        streams_src["DIRECTED"].append({"scenario_id": sc["scenario_id"], "driver_source": src, "seed": sc["seed"]})
    checkers = {}
    for name, rel in F17_CHECKERS:
        h, src, rejected = _checker_static(rel)
        hashes.update(h)
        if rejected is not None:
            return {"status": "ARTIFACT_REJECTED", "artifact_sha256": hashes, "rejection": {"artifact": rel, **rejected}}
        checkers[name] = src
    base, ms = _with_mutants()
    base["artifact_sha256"] = hashes
    if ms is None:
        return {"status": "ARTIFACT_REJECTED", **base}
    ctx = sim_context()
    designs = {mid: rec["design"] for mid, rec in ms["exported"].items()}
    meta = dict(ctx["metadata"])

    def run(source, design, target, seed):
        t = _timeout({"driver.py": source})
        return driver_run(source, design, target, seed, step_timeout_s=t, budget_s=t)

    def invoker(source):
        def invoke(data: bytes) -> str:
            return pair_runner.checker_result(checker_invocation(source, json.loads(data.decode("utf-8")), dict(meta)))
        return invoke
    streams = {}
    for stream in panel.STREAMS:
        corpus = panel.build_stream(stream, streams_src[stream], ctx["rtl"], ctx["null"], designs, ctx["mask"], run)
        evals = {name: panel.evaluate_checker(corpus, invoker(src)) for name, src in checkers.items()}
        per_checker = {}
        for name, ev in evals.items():
            outcome, expected = _stream_expectation(name, ev)
            per_checker[name] = {"expected": expected, "outcome": outcome, "obligations": role_obligations(name, ev),
                                 "partition": ev["benign"]["partition"],
                                 "benign_events": ev["benign"]["events"], "mutant_events": ev["mutant_events"],
                                 "sensitivity": ev["sensitivity"], "benign_evals": ev["benign_evals"],
                                 "mutant_cases": [{k: v for k, v in c.items()} for c in ev["mutant_cases"]]}
        slots = [{"valid": True, "partition": ev["benign"]["partition"], "detections": ev["mutant_events"]["detections"],
                  "false_alarm_events": ev["benign"]["events"]["false_alarm"]} for ev in evals.values()]
        itt = panel.itt(slots, corpus["Q"], corpus["B"])
        kinds = {}
        for c in corpus["cases"]:
            kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
        streams[stream] = {
            "scenarios": len(streams_src[stream]), "B": corpus["B"], "Q": corpus["Q"],
            "excluded_pairs": corpus["excluded_pairs"], "excluded_scenarios": corpus["excluded_scenarios"],
            "case_kinds": kinds,
            "benign_sha256": [{k: t[k] for k in ("scenario_id", "target", "sha256")} for t in corpus["benign"]],
            "cases": [{"scenario_id": c["scenario_id"], "mutant": c["mutant"], "kind": c["kind"],
                       "sha256": c.get("sha256"), "first_raw_row": c["pair"]["first_raw_row"],
                       "first_masked_row": c["pair"]["first_masked_row"]} for c in corpus["cases"]],
            "checkers": per_checker, "itt": itt, "partition_identity": panel.partition_identity(itt)}
    q_total = sum(s["Q"] for s in streams.values())
    raw_only_total = sum(s["case_kinds"].get(panel.RAW_ONLY, 0) for s in streams.values())
    stricter_events = sum(s["checkers"]["stricter_than_mask"]["mutant_events"]["PANEL_STRICTER_THAN_MASK_EVENT"]
                          for s in streams.values())
    reference_detections = sum(s["checkers"]["reference"]["mutant_events"]["detections"] for s in streams.values())
    nondet = {st: s["checkers"]["nondeterministic"]["outcome"] == "PASS" for st, s in streams.items()}
    checks = {"partition_identity_every_stream": all(s["partition_identity"] for s in streams.values()),
              "stricter_than_mask_events": stricter_events, "reference_detections": reference_detections,
              "Q_total": q_total, "raw_only_cases_total": raw_only_total,
              "nondeterministic_panel_error": {st: ("observed" if v else "not observed") for st, v in nondet.items()}}
    # D-046 R3-04, D-047 item 3: every role and obligation reported per stream. An obligation holds when it PASSes in at
    # least one stream and FAILs in none (the union reading of A-062); a demonstrated failure in any stream fails the
    # role, and a stream where an obligation had no qualifying observation is listed, never counted as established.
    roles = {n: {st: s["checkers"][n]["outcome"] for st, s in streams.items()} for n in checkers}
    obligations = {n: {ob: {st: s["checkers"][n]["obligations"][ob]["outcome"] for st, s in streams.items()}
                       for ob in next(iter(streams.values()))["checkers"][n]["obligations"]} for n in checkers}
    checks["roles_per_stream"] = roles
    checks["obligations_per_stream"] = obligations
    checks["not_exercised"] = sorted(f"{n}.{ob}/{st}" for n, obs in obligations.items() for ob, per in obs.items()
                                     for st, o in per.items() if o == NOT_EXERCISED)
    deterministic = [o for n, obs in obligations.items() if n != "nondeterministic" for per in obs.values()
                     for o in per.values()]
    unexercised_roles = sorted(f"{n}.{ob}" for n, obs in obligations.items() for ob, per in obs.items()
                               if "PASS" not in per.values() and "FAIL" not in per.values()
                               and NOT_OBSERVED not in per.values())
    if "FAIL" in deterministic or not checks["partition_identity_every_stream"]:  # D-047: a failure comes first
        status, reason = "FAIL", None
    elif q_total == 0 or raw_only_total == 0 or unexercised_roles:
        status, reason = ROLE_NOT_SATISFIED, ("the corpus has no exposed case (Q_ds empty in both streams)" if q_total == 0
                                              else "the corpus has no raw-only case for the stricter-than-mask checker"
                                              if raw_only_total == 0
                                              else f"obligations exercised in no stream: {unexercised_roles}")
    elif stricter_events == 0 or reference_detections == 0:
        status, reason = "FAIL", None
    elif any(o == NOT_OBSERVED for per in obligations["nondeterministic"].values() for o in per.values()):
        status, reason = NOT_OBSERVED, "the nondeterministic checker was not PANEL_ERROR in every stream (A-060)"
    else:
        status, reason = "PASS", None
    out = {"status": status, **base, "random_seeds": list(F17_RANDOM_SEEDS), "checks": checks, "streams": streams}
    if reason:
        out["reason"] = reason
    return out


PROCEDURES = {"F1": run_f1, "F2": run_f2, "F3": run_f3, "F4": run_f4, "F5": run_f5, "F6": run_f6, "F7": run_f7,
              "F8": run_f8, "F9": run_f9, "F10": run_f10, "F11": run_f11, "F12": run_f12, "F13": run_f13,
              "F14": lambda baseline: run_f14(), "F15": run_f15, "F17": run_f17}


# D-045 L-01: the procedures that load the design materials, and so the mask cleared under DEV-001 (every simulation
# control; F14 and F15 do not).
MASK_USING = tuple(c for c in ORDER if c not in ("F14", "F15"))


def mask_labels(control: str) -> dict:
    """The design-materials labels (provisional items and DEV-001 clearances) for a mask-using control, read without
    running anything (empty if they cannot be read)."""
    if control not in MASK_USING:
        return {}
    try:
        ctx = sim_context()
    except Exception:  # the labels are then unknown; the record says so
        return {"cleared": "unknown: design materials could not be read"}
    return {"provisional": list(ctx["provisional"]), "cleared": list(ctx["cleared"])}


def run_control(control: str, slots: dict, baseline: Path) -> dict:
    files, roles = needs(slots, control)
    record = {"control": control, "critical_gate": control in CRITICAL, "owner_artifacts": files,
              "mutant_roles": roles, "authorship": DEV005_LABEL}
    missing = missing_artifacts(slots, control)
    if missing:
        return {**record, "status": "BLOCKED_OWNER_ARTIFACTS", "missing": missing}
    if control not in PROCEDURES:
        return {**record, "status": "NOT_WIRED",
                "note": "owner files present; procedure not yet composed from H1-H10 (plan step 8)"}
    started = time.monotonic()
    try:
        out = PROCEDURES[control](baseline)
    except Exception as exc:  # recorded, never hidden
        # D-045 L-01: a procedure that uses the mask keeps its DEV-001 label on the exception path too.
        return {**record, **mask_labels(control), "status": "ERROR", "error": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc()[-2000:]}
    return {**record, **mask_labels(control), **out, "wall_s": round(time.monotonic() - started, 3)}


USAGE = """usage: run_controls.py <baseline_root> <evidence_dir> <run_class>

Feasibility controls F1-F15, F17 (Protocol §17). Takes no --pack.
  <baseline_root>  the extracted pack root (e.g. baseline/)
  <evidence_dir>   parent directory for the new controls-<UTC> run directory
                   (in the runner container: the empty run directory itself)
  <run_class>      the run's label, recorded in run.log and summary.json

Evidence runs only via:  runner/run_f18_container.sh <run_class> controls  (D-002a)
Any other interpreter is a development run, not evidence."""


def parse_args(argv: list[str]) -> tuple[Path, Path, str]:
    """Exactly three positional arguments; -h/--help prints USAGE and exits 0, anything else wrong exits 2."""
    args = list(argv[1:])
    if any(a in ("-h", "--help") for a in args):
        print(USAGE)
        raise SystemExit(0)
    if len(args) != 3 or any(a.startswith("-") for a in args) or not all(args):
        print(USAGE, file=sys.stderr)
        raise SystemExit(2)
    return Path(args[0]), Path(args[1]), args[2]


def main() -> int:
    baseline, evidence_root, run_class = parse_args(sys.argv)
    if broker_mode():
        started = os.environ["OPENVEF_RUN_STARTED"]
        out_dir = evidence_root
        if any(out_dir.iterdir()):
            raise F18.IntegrityError("evidence directory is not empty")
    else:
        started = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_dir = evidence_root / f"controls-{started}"
        out_dir.mkdir(parents=True, exist_ok=False)
    try:
        sandbox = ensure_image()
    except (SandboxUnavailable, FileNotFoundError) as exc:
        sandbox = None
        print(f"sandbox unavailable: {exc}", file=sys.stderr)
    if broker_mode() and sandbox is None:
        raise SystemExit("D-002a: the runner container must have the sandbox identity")
    py_sha = F18.sha256_file(Path(os.path.realpath(sys.executable)))
    pinned = broker_mode() and sys.version == F18.PINNED_PYTHON_VERSION and py_sha == F18.PINNED_PYTHON_SHA256
    source_files = sorted([*(REPO / "src").rglob("*.py"), *(REPO / "runner").rglob("*.py"),
                           *(REPO / "sandbox").glob("*"),
                           *(p for p in (REPO / "design").rglob("*") if p.is_file())])
    meta = {
        "run_kind": "feasibility controls F1-F15, F17 (Protocol §17)",
        "run_started_utc": started, "run_class": run_class,
        "interpreter_status": ("PINNED (D-002a: runner and artifacts in the pinned image)" if pinned else
                               "NOT_PINNED: development run, not evidence (D-002a)"),
        "python_version": sys.version, "python_executable": sys.executable, "python_executable_sha256": py_sha,
        "platform": platform.platform(), "machine": platform.machine(),
        "distributions": {n: F18.installed_version(n) for n in F18.PINNED_DISTRIBUTIONS},
        "git_commit": F18.git_commit(),
        "source_sha256": {str(p.relative_to(REPO)): F18.sha256_file(p) for p in source_files},
        "slots_sha256": F18.sha256_file(SLOTS_FILE),
        "command": [sys.executable, *sys.argv], "sandbox": sandbox,
    }
    slots = json.loads(SLOTS_FILE.read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    with open(out_dir / "controls.jsonl", "w", encoding="utf-8") as res, \
            open(out_dir / "run.log", "w", encoding="utf-8") as log:
        log.write(json.dumps(meta, indent=2) + "\n")
        for control in ORDER:
            rec = run_control(control, slots, baseline)
            counts[rec["status"]] = counts.get(rec["status"], 0) + 1
            res.write(json.dumps(rec, ensure_ascii=False, sort_keys=True, default=str) + "\n")
            res.flush()
            extra = rec.get("missing") or rec.get("error") or ""
            log.write(f"{F18.utc_stamp()} {control}: {rec['status']} {extra if isinstance(extra, str) else len(extra)}"
                      f"{' missing' if rec.get('missing') else ''}\n")
            log.flush()
    meta["run_finished_utc"] = F18.utc_stamp()
    summary = {**meta, "counts": counts, "controls": len(ORDER),
               "controls_sha256": F18.sha256_file(out_dir / "controls.jsonl")}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"out_dir": str(out_dir), "counts": counts}), file=sys.stderr)
    # D-045 S2-01: exit 0 only when every control is PASS; NOT_OBSERVED, BLOCKED_OWNER_ARTIFACTS, NOT_WIRED and every
    # other non-PASS status exit 1 (the records keep the status).
    return exit_status(counts)


def exit_status(counts: dict) -> int:
    return 0 if counts and set(counts) == {"PASS"} else 1


if __name__ == "__main__":
    sys.exit(main())
