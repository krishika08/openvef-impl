# **OpenVEF implementation re-audit #6 report**

## **NOT CLEARED**

Independent AI implementation re-audit · D-044

**ZIP and manifest integrity verified**

**D-042 F18 critical-field regression check passed**

**False-PASS paths identified in feasibility controls**

Docker and pinned-interpreter execution unavailable

| Audit identity                                    | Value                                      |
| ------------------------------------------------- | ------------------------------------------ |
| Project                                           | OpenVEF Phase 1 implementation             |
| Auditor model and version                         | OpenAI GPT-6.2                             |
| Implementation author                             | Claude (Anthropic), via Claude Code        |
| Operator                                          | Krishika                                   |
| Audit number                                      | Implementation re-audit #6                 |
| Date (UTC)                                        | 29 November 2026                           |
| Not a Claude model, not the implementation author | Yes                                        |
| Audit classification                              | AI-assisted audit — DEV-002                |
| Recorded bundle build commit                      | `249646573c32471295bc9f4de072f82f77253238` |
| Local Python                                      | CPython 3.13.5                             |
| Docker available                                  | No                                         |
| Git history included                              | No                                         |

## **1. Bundle identity and integrity**

**Computed SHA-256 of the uploaded ZIP:**

47389c92546cac85ef835642e7d9ef20a520cd87e51207b70132f71db5d710fd

**MANIFEST.sha256 verified: Yes.**

Entries checked

# **643**

Matching hashes

# **643**

Hash mismatches

# **0**

**Method: RAN.** I computed the archive hash directly from the uploaded ZIP and executed `sha256sum -c MANIFEST.sha256` against the extracted bundle. The verification returned exit code `0`.

The latest F18 runs, the controls run and the container-test summary also have matching recorded source hashes against the bundled files. The recorded results-file hashes match their corresponding bundled bytes.

The older D-042 comparison runs have historical source differences, as disclosed in the brief; their results-file hashes match.

### **Audit standing**

I read `docs/AUDIT-BRIEF-6.md`, including the section 0 stopping rule and section 6 severity definitions. I apply that stopping rule without modifying finding severities to accommodate the owners' desired outcome.

This audit does not satisfy Protocol L555(5), does not replace the independent human mask review required by L271, does not establish F18 acceptance, and authorises no LLM calls or opening of F16.

No Docker execution is claimed. The author's bundled container-test results are distinguished from independently executed checks throughout this report.

## **2. Summary**

| Area                            | Verdict      | BLOCKER | MAJOR | MINOR | LIMITATION | Method            |
| ------------------------------- | ------------ | ------- | ----- | ----- | ---------- | ----------------- |
| S1 — v1.3.7 adapters            | FINDINGS     | 0       | 1     | 1     | 2          | Ran / read        |
| S2 — Control harness and wiring | FINDINGS     | 0       | 0     | 1     | 0          | Ran / read        |
| S3 — D-041 EDA memory isolation | FINDINGS     | 0       | 0     | 0     | 1          | Ran / read        |
| S4 — D-042 watchdog             | FINDINGS     | 0       | 0     | 0     | 1          | Ran / read / logs |
| S5 — D-043 image guard          | FINDINGS     | 0       | 0     | 0     | 1          | Ran / read        |
| S6 — Historical regression      | FINDINGS     | 0       | 0     | 0     | 11         | Ran / read / logs |
| C — Control-breaking attempts   | FINDINGS     | 7       | 0     | 1     | 1          | Ran / reasoned    |
| L — DEV-005 labelling           | FINDINGS     | 0       | 0     | 1     | 2          | Ran / read        |
| **Total**                       | **FINDINGS** | **7**   | **1** | **4** | **19**     |                   |

### **Finding distribution**

BLOCKER

### **7**

MAJOR

### **1**

MINOR

### **4**

LIMITATION

### **19**

The principal issue is not that all seven affected controls necessarily produced incorrect observations in the bundled run. Rather, their acceptance procedures permit PASS without adequately establishing their required behaviour. Under section 6 of the audit brief, this is a BLOCKER.

The distinction between a demonstrated weakness in a control and a demonstrated failure of the underlying evaluator is maintained throughout.

## **3. Findings**

For the references below:

- **Protocol 02** refers to `02_OpenVEF_Experimental_Protocol_v1.3.7-candidate.md` in the adopted v1.3.7 pack.
- **Contract 30** refers to `30_Response_Parser_and_Execution_Contract_v1.3.7-candidate.md` in that pack.
- **Catalog 36** refers to `36_F18_Parser_and_Repair_Fixture_Catalog_v1.3.7-candidate.md` in that pack.

### **C-01 [BLOCKER] F2 can PASS without demonstrating an actual output-dependent echo**

**File and line:**

`runner/run_controls.py:611–620`

`src/openvef/alignment.py:35–91`

**Pack text (exact):** Protocol 02, L511:

> Driver echoes a registered output into next-cycle input

Protocol 02, L223:

> F2/F10 must prove the actual ordering before any research run.

**Check or input:** Construct a trace in which `full` remains zero, `wr_en` remains zero, and the ordering records contain sample and drive timestamps but no driver-call timestamps.

The production `check_alignment()` and `check_echo()` functions were called directly using this constructed record.

**Expected:** The procedure must distinguish a genuine driver echo from a constant input that coincidentally equals a constant output. It must also establish that the driver was invoked in the required ordering.

**Actual:**

```
Alignment problems: []
Output: full
Input: wr_en
Rows checked: 2
Mismatch rows: []
```

These satisfy the F2 acceptance predicate.

A plausible scratch-artifact counterexample is a driver that never reads `outputs_after_edge`, never writes to the FIFO, and always schedules zero for `wr_en`, with the echo declaration:

```
{"output": "full", "input": "wr_en"}
```

An empty FIFO is not full. The values can therefore agree throughout the test without any actual echo operation.

Additionally, `check_alignment()` does not require `driver_call_ns` to be present. When absent, it substitutes the sample timestamp for the decision timestamp.

**Ran or reasoned:** RAN the production alignment and echo predicates on synthetic records. REASONED the corresponding scratch-driver case. No Docker execution.

**Confidence:** High for the acceptance-predicate weakness.

**Required correction:** Require a non-degenerate echo stimulus that exercises differing output values and require driver-call ordering evidence for each actual driver decision.

### **C-02 [BLOCKER] F4 accepts an invalid replay when the divergence row matches**

**File and line:**

`runner/run_controls.py:413–424`

`src/openvef/miter.py:272–276`

**Pack text (exact):** Protocol 02, L513:

> Replay mask-aware miter counterexample in simulator

Expected:

> Masked divergence appears at predicted cycle

Protocol 02, L221:

> A next-input difference in the same row as the first raw output divergence is output-first; a difference in an earlier row makes the pair invalid.

**Check or input:** Invoke the actual `miter.replay_agrees()` with a pair record containing both integrity failure and premature next-input divergence:

```
cex = {    "predicted_masked_divergence_row": 4}pair = {    "first_masked_row": 4,    "integrity_failure": True,    "next_input_before_raw": True,    "termination": "COMPLETE"}
```

**Expected:** Replay agreement must not be established from an integrity-invalid or paired-input-invalid comparison.

**Actual:**

```
{    "predicted_row": 4,    "observed_row": 4,    "agrees": True}
```

The F4 procedure bases the row's PASS status directly on this `agrees` field.

Consequently, the matching divergence index is sufficient even when the validity conditions necessary to establish miter/simulation agreement are absent.

**Ran or reasoned:** RAN the actual replay-agreement function. REASONED its propagation through F4.

**Confidence:** High.

**Required correction:** Validate the replay's paired-input integrity, trace integrity and relevant termination conditions in addition to its divergence index.

F4 does correctly reject `UNDECIDED` miter outcomes. That protection does not resolve this separate defect.

### **C-03 [BLOCKER] F9 accepts a seeded execution that terminates with a driver error**

**File and line:**

`runner/run_controls.py:754–775`, specifically L769–774.

**Pack text (exact):** Protocol 02, L518:

> Driver reads unseeded entropy; rerun with harness-owned seed

Expected:

> First `INVALID_PAIR`; seeded version obeys paired input schedule

**Check or input:** Execute `run_f9()` with controlled pair results:

```
unseeded = {    "class": "INVALID_PAIR",    "comparison": {        "next_input_before_raw": True    }}seeded = {    "class": "DRIVER_SIM_ERROR_NO_MASKED_DIVERGENCE",    "comparison": {        "next_input_before_raw": False    }}
```

Production pair acquisition was substituted with these synthetic results; the F9 acceptance procedure itself was executed unchanged.

**Expected:** An incomplete, error-terminated seeded execution must not constitute evidence that the seeded driver successfully obeys the paired input schedule.

**Actual:**

```
F9 seeded driver error: PASS
```

The seeded acceptance condition is effectively:

```
obeys = (    seeded["class"] != P.INVALID_PAIR    and not seeded["comparison"]["next_input_before_raw"])
```

It does not require successful completion of the relevant execution.

A seeded driver can therefore fail before sufficient stimulus has been applied, without exhibiting an observed input divergence, and satisfy this condition.

**Ran or reasoned:** RAN the actual F9 procedure with mocked pair acquisition.

**Confidence:** High.

**Required correction:** Require an adjudicable, sufficiently exercised seeded pair, with explicit acceptable termination and integrity conditions.

### **C-04 [BLOCKER] F11 does not establish that the runs-to-cap execution reached the configured cap**

**File and line:**

`runner/run_controls.py:826–848`

`design/fifo/design-materials-DRAFT.json:38`

**Pack text (exact):** Protocol 02, L227:

> If the driver has not completed at the cap, record `driver_completed=false`; reaching the cap is a normal end, not a timeout.

Protocol 02, L520:

> Cap is normal incomplete-driver termination; watchdog is timeout

**Check or input:** Execute the actual F11 procedure with synthetic harness responses:

- Runs-to-cap result: `COMPLETE_TRACE`, no events, only two recorded rows, both with `driver_completed=false`.
- Infinite-loop result: one recorded row followed by `driver_watchdog`.

The bundled design cycle cap is 64.

**Expected:** FAIL because the alleged cap run has not established execution through the configured cycle cap.

**Actual:**

```
F11 complete trace two rows (cap 64): PASS
```

The cap predicate is:

```
cap_ok = (    cap_term == P.COMPLETE    and all(        row["driver_completed"] is False        for row in r_cap["rows"]    ))
```

There is no explicit comparison against the expected number of rows through reset release and the cycle cap.

The second half checks that the watchdog trace is shorter than the first trace, rather than independently establishing that the first trace reached the cap.

**Ran or reasoned:** RAN `run_f11()` with mocked harness responses.

**Confidence:** High for the missing acceptance condition.

This finding does not assert that the production simulator currently stops after two rows. It demonstrates that F11 would fail to detect such a simulator regression.

**Required correction:** Check the actual expected terminal cycle, reset-adjusted row count, contiguous cycle indices and normal cap termination explicitly.

### **C-05 [BLOCKER] F12 can PASS without any X-valued output reaching the driver**

**File and line:**

`runner/run_controls.py:868–881`

`tests/test_controls_wired.py:111–120`

**Pack text (exact):** Protocol 02, L521:

> Driver converts X output to integer on mutant

Expected:

> Driver/simulator error, not detection; truncated trace excluded from `T_i`

**Check or input:** Execute the production F12 procedure with a mutant result containing:

- A driver/simulator error class.
- No checker invocation.
- No X-valued sampled output.

**Expected:** `ROLE_NOT_SATISFIED` or FAIL because the X-conversion behaviour was not exercised.

**Actual:**

```
F12 no X: PASS
```

The source explains the result:

```
if not x_rows and not driver_error:    row.update(outcome=ROLE_NOT_SATISFIED)else:    row["outcome"] = (        "PASS"        if driver_error        and not row["in_T_i"]        and not row["checker_run"]        else "FAIL"    )
```

An arbitrary driver exception can substitute for the intended X-conversion failure.

The existing test covers the absence of both an X and an error, but not the critical combination of an error without an X.

**Ran or reasoned:** RAN the actual F12 acceptance procedure with mocked upstream execution.

**Confidence:** High.

**Bundled-run distinction:** The supplied F12 record does contain X observations:

| Recorded property | Value                                      |
| ----------------- | ------------------------------------------ |
| Mutant            | `m_af_undriven`                            |
| X-valued rows     | 0, 1                                       |
| Class             | `DRIVER_SIM_ERROR_AFTER_MASKED_DIVERGENCE` |
| Included in T_i   | No                                         |
| Checker run       | No                                         |

I have not established that this particular historical observation is incorrect. I have established that its acceptance procedure does not require the behaviour it is intended to validate.

**Required correction:** Require the relevant X-valued signal to reach the driver and establish that the resulting error is attributable to its conversion, rather than an unrelated exception or simulator failure.

### **C-06 [BLOCKER] F15 passes when every ledger mutant identifier is wrong**

**File and line:**

`src/openvef/metrics.py:134–159`

`src/openvef/f15.py:192–251`

**Pack text (exact):** Protocol 02, L524:

> Exactly one ledger class for every scheduled slot × mutant

**Check or input:** Execute the entire F15 procedure while wrapping the genuine `build_ledger()` function so that every returned mutant identifier is replaced by an unregistered identifier.

The original class values, row counts, slot identifiers and metric inputs remain intact.

```
original = metrics.build_ledgerdef wrong_ledger(*args, **kwargs):    return [        dict(row, mutant="unregistered-" + row["mutant"])        for row in original(*args, **kwargs)    ]with patch.object(    metrics,    "build_ledger",    side_effect=wrong_ledger):    result = f15.run(baseline)
```

**Expected:** FAIL. None of the emitted mutant identifiers belongs to the scheduled mutant set.

**Actual:**

```
F15 all mutant IDs unregistered: PASS
```

The ordinary F15 execution also returned PASS:

| Ordinary F15 result          | Count  |
| ---------------------------- | ------ |
| Pair cases                   | 16     |
| Known answers                | 84     |
| Scenario identity assertions | 88     |
| Random identity assertions   | 34,159 |
| Reported failures            | 0      |

The large assertion count does not prevent the demonstrated defect.

`metrics.check_identities()` checks uniqueness of the keys it received and aggregate row counts. It does not compare the observed ledger-key set with the exact scheduled slot × mutant Cartesian product.

A ledger containing unique but entirely incorrect mutant identifiers can consequently satisfy every aggregate check.

**Ran or reasoned:** RAN both ordinary F15 and the mutated-output F15 on local Python.

**Confidence:** Very high.

**Required correction:** Independently construct the expected ledger keys from the scheduled slots and eligible mutant manifests. Compare them against the exact observed keys, including arm and design identity, and reject any missing, duplicated or unexpected entry.

The current production `build_ledger()` appears to use the supplied mutant identifiers correctly. The BLOCKER concerns F15's inability to detect a regression in that behaviour.

### **C-07 [BLOCKER] F17 reports observed nondeterminism for an entirely deterministic crashing checker**

**File and line:**

`runner/run_controls.py:937–956`

`runner/run_controls.py:1042–1058`

`tests/test_controls_wired.py:151–154`

**Pack text (exact):** Protocol 02, L526:

> crashing checker: `PANEL_ERROR`

and:

> nondeterministic checker: `PANEL_ERROR`

Protocol 02, L417:

> A disagreement between the two verdicts is nondeterminism and a `PANEL_ERROR`.

**Check or input:** Take the crashing-checker event records from both streams of the bundled F17 run and supply them to the production nondeterministic-checker expectation function.

The actual bundled crashing checker had:

| Stream          | Crash/schema errors | Nondeterministic disagreements |
| --------------- | ------------------- | ------------------------------ |
| DIRECTED        | 4                   | 0                              |
| REACTIVE_RANDOM | 40                  | 0                              |

**Expected:** The nondeterministic role must not be reported as observed when there were no inconsistent repeated verdicts.

**Actual:**

```
DIRECTED crashing as nondeterministic: PASS
REACTIVE_RANDOM crashing as nondeterministic: PASS
```

The expectation uses only the final partition:

```
if name == "nondeterministic":    return (        "PASS" if part == panel.PANEL_ERROR        else NOT_OBSERVED    ), "PANEL_ERROR (probable only, A-060)"
```

The runner subsequently derives its reported observation directly from this PASS outcome.

Replacing the nondeterministic checker with a deterministic crashing checker would satisfy this role without demonstrating nondeterminism.

This directly defeats the probable-only observation safeguard in A-060.

**Ran or reasoned:** RAN the production expectation function using actual bundled crashing-checker event records. REASONED the resulting final F17 aggregation.

**Confidence:** Very high.

The actual bundled nondeterministic checker did exhibit disagreement:

| Stream          | Observed disagreements |
| --------------- | ---------------------- |
| DIRECTED        | 2                      |
| REACTIVE_RANDOM | 22                     |

Thus, the historical observation is not contradicted by the supplied event counts. The false-PASS path nevertheless remains.

**Required correction:** Require at least one disagreement on identical trace bytes for the nondeterministic role. Separately require an actual crash or schema error for the crashing role.

Do not treat membership in the broad `PANEL_ERROR` partition as proof of either underlying cause.

### **S1-01 [MAJOR] The v1.3.7 legal-input adapter rejects four-state sampled outputs**

**File and line:**

`runner/adapters_v137.py:72–73, 138–156`

**Pack text (exact):** Protocol 02, L223:

> Preserve four-state `0`, `1`, `X`, `Z` values distinctly.

Contract 30, L83:

> the driver vector, and the outputs sampled in the same row, each mapping a port name to its bit string.

The same line explicitly prohibits X/Z on **driven inputs**. It does not impose that prohibition on sampled outputs.

**Check or input:**

```
driver_return = {"a": "0"}input_port_widths = {"a": 1}sampled_outputs = {"busy": "X"}def legal(vector, sampled):    return sampled["busy"] != "X"
```

The predicate source was supplied with its correct UTF-8 SHA-256. The test used the same in-process `PACK_VERIFIED` condition that the adapter tests use.

**Expected:** The validly represented four-state sample reaches the frozen predicate. The predicate returns `False`, producing the illegal-protocol-state vector failure.

**Actual:**

```
NotDetermined:
sampled_outputs outside its cited domain
```

The adapter's `_bits()` helper accepts only `0` and `1`. This applies an input-driving restriction to sampled output data.

**Ran or reasoned:** RAN the actual adapter with the synthetic input.

**Confidence:** High.

**Severity rationale:** This is an unsupported restriction on the adapter's input contract, not proof that the bundled fixture PASS records are fabricated. MAJOR rather than BLOCKER.

**Required correction:** Distinguish binary driven input values from four-state sampled output values. Add synthetic X/Z cases and corresponding domain boundaries.

### **S1-02 [MINOR] DEV-004 label absent from the v1.3.6 machine-readable run records**

**File and line:**

`runner/run_f18.py:398–399, 592–599, 635–640`

`docs/DEVIATIONS.md:330–331`

`evidence/run-20261128T210526Z/summary.json`

**Required text (exact):**

> Label on every covered run (D-034): "v1.3.6 gate recorded as met; gaps DEV-004".

**Check:** Inspect the latest v1.3.6 summary and the corresponding older comparison run.

**Expected:** The specified D-034 label accompanies the applicable run evidence.

**Actual:** The v1.3.6 pack configuration sets `label` to `None`. Consequently, the `pack_label` field is not written by the runner. The required phrase is also absent from the inspected latest summary and run log.

The surrounding traceability documentation does disclose DEV-004 and identifies the run as development-only.

**Ran or reasoned:** RAN the record inspection and read the runner configuration.

**Confidence:** High.

**Severity rationale:** The gate caveat is disclosed elsewhere, and no change to fixture adjudication was established. This is an incomplete record-level disclosure rather than a newly demonstrated false gate claim.

### **S2-01 [MINOR] A non-observed or blocked control can produce a successful process exit status**

**File and line:**

`runner/run_controls.py:1168–1169`

**Pack text (exact):** Protocol 02, L531:

> A failure requires an arm-symmetric instrument correction and rerun of affected controls.

**Applicable implementation reading:** A-060 states that `NOT_OBSERVED` and `ROLE_NOT_SATISFIED` are never a pass.

**Check or input:** A control run in which all exercised controls PASS except one critical control returning `NOT_OBSERVED`.

**Expected:** The top-level process should not indicate complete successful control validation when a required behaviour remains unobserved.

**Actual:**

```
bad = (    "FAIL",    "ERROR",    "ARTIFACT_REJECTED",    ROLE_NOT_SATISFIED)return 0 if not any(counts.get(b) for b in bad) else 1
```

`NOT_OBSERVED`, `BLOCKED_OWNER_ARTIFACTS` and `NOT_WIRED` are absent from this tuple.

The JSONL record still correctly preserves the non-PASS status.

**Ran or reasoned:** REASONED directly from the exit predicate.

**Confidence:** High.

**Severity rationale:** I did not establish a downstream gate that treats exit code zero as formal control acceptance. Accordingly, this is a MINOR status-contract weakness, not a demonstrated false PASS record.

### **C-08 [MINOR] F13 does not establish that its adversarial probes were exercised**

**File and line:**

`runner/run_controls.py:890–921`

`design/fifo/controls/checkers/f13_adversarial_checker.py`

**Pack text (exact):** Protocol 02, L522:

> Checker cannot access simulator handles or alter trace

**Check or input:** Replace the adversarial checker with a valid checker that immediately returns PASS.

**Expected:** The control should distinguish successful resistance to an attempted interference from a checker that never attempts interference.

**Actual:** F13 checks the returned verdicts, unchanged evaluator-owned copies and the configured container flags. It does not require observable evidence that the adversarial checker performed the attempted operations.

The bundled adversarial checker also suppresses exceptions from its probe operations.

The absence of simulator handles is supported structurally by the production architecture, but F13 itself does not dynamically establish attempted simulator-handle access.

**Ran or reasoned:** REASONED from the checker and the production acceptance conditions.

**Confidence:** High for the missing probe-observation condition; no sandbox escape demonstrated.

**Severity rationale:** Unlike the seven BLOCKERs, the source supplies independent structural reasons for the intended isolation property, and I have not demonstrated that the property itself is absent. This is a missing adversarial-test assertion.

### **L-01 [MINOR] Mask-use disclosure can disappear on an exceptional control return**

**File and line:**

`runner/run_controls.py:1070–1086`

For example, F3 at L267–269.

**Required text:** Audit brief section 4:

> records that use the mask also carry "cleared under DEV-001 (non-independent review saved)"

**Check or input:** A mask-using procedure reaches mask comparison and subsequently raises an exception.

**Expected:** Its resulting ERROR record retains the applicable DEV-001 disclosure.

**Actual:** The generic exception handler returns the initial control record, status, error and traceback. It does not preserve the procedure's locally constructed `cleared` metadata.

The DEV-005 authorship label survives because it is constructed before procedure invocation. The DEV-001 label need not survive.

**Ran or reasoned:** REASONED from the exception path.

**Confidence:** High.

No successful bundled record was found to omit its applicable mask disclosure.

## **4. Regression of prior findings — S6**

The earlier reports are treated as historical claims. Their closure statements were not automatically accepted.

| Historical finding     | Re-audit #6 assessment                                                                                      | Method                     |
| ---------------------- | ----------------------------------------------------------------------------------------------------------- | -------------------------- |
| A1-1                   | Original stop-citation correction remains supported; v1.3.7 introduces separate domain finding S1-01        | Ran / read                 |
| A1-1-L1                | Still open: semantic citation support is not independently guaranteed                                       | Read                       |
| A2-1                   | Pinned Python 3.11.18 verification remains unavailable independently                                        | Read logs                  |
| A3-1                   | Independent Docker-backed runtime verification remains unavailable                                          | Read logs                  |
| A4-1                   | No regression found in full serializer tuple validation                                                     | Ran                        |
| A5-1                   | Pinned interpreter and image cannot be independently attested locally                                       | Read                       |
| A7-1                   | Independent human mask review and full Docker mask validation remain unmet                                  | Read                       |
| A8-1                   | Halt-signature domain enforcement remains present                                                           | Ran                        |
| A8-2                   | Canonical reserved-heading enforcement remains present                                                      | Ran                        |
| A9-1                   | No regression identified in the separate-process/plain-data boundary; full dynamic verification unavailable | Read / logs                |
| A9-2                   | Literal `inspect.signature` enforcement remains present                                                     | Read / logs                |
| SELF_REPORTED residual | Open; remains applicable to runtime checks outside the statically PROVEN fragment                           | Ran labelling tests / read |

### **Historical regression tests independently executed**

| Test suite                    | Result    |
| ----------------------------- | --------- |
| `test_local_rules.py`         | 26 passed |
| `test_dispatch_shapes.py`     | 22 passed |
| `test_self_reported_label.py` | 3 passed  |

These are local CPython 3.13.5 results, not pinned-container evidence.

I also inspected the supplied `test_artifact_isolation.log`, which reports 33 passing tests, including the runtime-isolation regression coverage.

### **SELF_REPORTED residual**

The existing architecture retains a distinction between statically established runtime facts and facts reported from the artifact process after artifact execution.

The runtime code continues to check trusted code-object measurements and literal signature results, including the D-022 `inspect.signature` correction.

However, this does not independently establish the truthfulness of every runtime fact returned outside the PROVEN fragment.

The residual therefore remains applicable to the newer control harness wherever the same runtime validation mechanisms are used.

I do not classify this as a new finding because it is already disclosed with its underlying consequence. It must not be described as resolved.

### **D-016 wall-clock residuals**

All previously disclosed residuals remain:

| Residual                                     | Assessment                                                              |
| -------------------------------------------- | ----------------------------------------------------------------------- |
| Hardware/kernel coverage limited to one host | Not independently extended                                              |
| TPAUSE                                       | Untested on suitable hardware                                           |
| UMWAIT                                       | Untested on suitable hardware                                           |
| RDPRU                                        | Blocking supported by observation, not a universal documented guarantee |
| Native-code execution                        | Residual remains within confinement                                     |
| Interpreter startup clock remnants           | Residual remains                                                        |
| Static import-policy paths to clock modules  | Runtime denial remains necessary                                        |
| Variable process IDs and addresses           | Residual remains                                                        |
| Unseeded random generators                   | Residual remains relevant, including F8/F9/F17                          |

I found no basis to claim universal wall-clock or entropy isolation.

### **Re-audit #5 limitations**

| ID      | Status in re-audit #6                                                                                                                  |
| ------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| A1-1-L1 | Semantic support remains partly dependent on author judgment                                                                           |
| L-02    | Full pinned F18 execution not independently repeated                                                                                   |
| L-03    | Complete parser/schema adversarial audit not repeated                                                                                  |
| L-04    | Full simulator, trace and checker execution unavailable                                                                                |
| L-05    | Complete assembler and lifecycle audit not repeated                                                                                    |
| L-06    | Complete freeze and signed-record audit not repeated                                                                                   |
| L-07    | Full mask-to-specification review and independent human mask review not completed                                                      |
| L-08    | All 17 historical NOT_IMPLEMENTED records were inspected; comprehensive re-adjudication of every historical reading remains incomplete |
| L-09    | Hardware and native-instruction testing remains limited                                                                                |
| L-10    | SELF_REPORTED runtime-forgery residual remains open                                                                                    |
| L-11    | Exhaustive claims, assistance-log and disclosure review not completed                                                                  |

## **5. Control-breaking attempts — F1–F15 and F17**

Each control was assessed against its corresponding Protocol L510–L526 row and implementation procedure.

| Control | Adversarial attempt                                                       | Result                                                                                                           | Method                    |
| ------- | ------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- | ------------------------- |
| F1      | Unequal repeated traces; non-PASS checker; always-PASS substitution       | Unequal traces or failed checker prevent PASS. Always-PASS alone does not violate F1's narrow determinism target | Reasoned                  |
| F2      | Constant input/output equality; missing driver-call timestamps            | **False-PASS path — C-01**                                                                                       | Ran predicates            |
| F3      | Masked divergence or pre-raw input divergence                             | Comparison failure prevents PASS; no specific bypass established                                                 | Reasoned                  |
| F4      | UNDECIDED solver; matching divergence index on invalid replay             | UNDECIDED rejected; **invalid replay accepted — C-02**                                                           | Ran predicate             |
| F5      | Equivalent/non-divergent mutant; missing raw divergence; UNDECIDED miter  | Explicit conditions reject these cases                                                                           | Reasoned                  |
| F6      | Always-PASS checker in correct-checker slot; non-exposing exposing driver | Exact class comparison rejects ordinary substitutions                                                            | Reasoned                  |
| F7      | No raw-only divergence; always-PASS checker                               | Raw-only role or expected anomaly fails                                                                          | Reasoned                  |
| F8      | All checker verdicts PASS; all null validity trials rejected              | No observed anomaly leads to NOT_OBSERVED rather than PASS                                                       | Reasoned                  |
| F9      | Seeded driver error before sufficient schedule comparison                 | **False-PASS path — C-03**                                                                                       | Ran procedure with mocks  |
| F10     | No same-row tie; next-input divergence before raw divergence              | Explicit tie and integrity predicates reject these cases                                                         | Reasoned                  |
| F11     | Short complete-labelled trace substituted for full cap execution          | **False-PASS path — C-04**                                                                                       | Ran procedure with mocks  |
| F12     | Driver error with no X observation                                        | **False-PASS path — C-05**                                                                                       | Ran procedure with mocks  |
| F13     | Non-adversarial always-PASS checker substitution                          | Probe coverage not established — C-08                                                                            | Reasoned                  |
| F14     | Changed export hash, top module or ports                                  | Explicit equality checks reject these cases                                                                      | Reasoned                  |
| F15     | Replace every emitted mutant ID with an unregistered ID                   | **False-PASS path — C-06**                                                                                       | Ran full F15              |
| F17     | Deterministic crashing checker substituted for nondeterministic checker   | **False-PASS path — C-07**                                                                                       | Ran expectation predicate |

“Ran procedure with mocks” means the actual production control adjudication was executed with deliberately constructed upstream results. It does not mean an edited artifact was executed in Docker.

### **F17 — additional degenerate-corpus checks**

The bundled F17 run reports:

### **Recorded F17 corpus**

Benign traces

# **44**

Exposed cases

# **65**

Raw-only cases

# **22**

**Exposed cases**

65

60 reactive random5 directed

**Raw-only cases**

22

20 reactive random2 directed

**Benign traces**

44

40 reactive random4 directed

| Stream          | Benign B | Exposed Q | Raw-only | Reference detections |
| --------------- | -------- | --------- | -------- | -------------------- |
| REACTIVE_RANDOM | 40       | 60        | 20       | 60                   |
| DIRECTED        | 4        | 5         | 2        | 5                    |
| Total           | 44       | 65        | 22       | 65                   |

**Checks and conclusions:**

- Globally empty exposure corpus: explicitly rejected.
- Globally absent raw-only cases: explicitly rejected.
- Completely empty benign stream: the stimulus-literal and other role expectations prevent an ordinary full F17 PASS.
- Empty exposure set in only one stream: the reference expectation can hold vacuously for that stream. The global aggregate can still pass.
- Missing raw-only cases in one stream: the other stream can satisfy the combined stricter-than-mask condition.
- Crashing checker substituted for nondeterministic checker: accepted, as demonstrated in C-07.

I did not separately grade the cross-stream aggregation choice because A-062 expressly defines the exposure and stricter-event non-emptiness conditions across the combined streams. That reading remains owner-review pending.

Nevertheless, future confirmatory implementation must preserve the pack's stream-specific estimands and denominator handling. A feasibility union must not silently replace those requirements.

## **6. Pack defects noticed — PACK**

### **PACK-01 — Original single-fixture-shape criterion**

The original single-fixture-shape restriction remains unmet by design, as disclosed under D-013 and D-019.

The historical five shapes are:

| Fixture | Adapter                   |
| ------- | ------------------------- |
| M18     | `adapt_reserved_headings` |
| M19     | `adapt_rendered`          |
| M25     | `adapt_runtime_signature` |
| M26     | `adapt_vector_keys`       |
| M28     | `adapt_paired_runs`       |

D-013 supersedes the original restriction with cited input contracts and synthetic-vector requirements.

I do not classify the mere existence of these shapes as a new implementation BLOCKER under the superseding rule.

### **PACK-02 — P17 remains insufficiently specified**

Catalog 36, L207, OS-3 leaves the adapter without sufficient information to reproduce the expected driver-vector rejection through actual execution.

The supplied descriptor does not determine the required design, RTL and complete port information.

P17 is correctly retained as NOT_IMPLEMENTED rather than being forced to PASS by inventing an execution context.

This is a previously disclosed pack limitation. It is not a newly discovered implementation defect.

### **Previously disclosed v1.3.6 halt-signature defects**

M42 and M47 use the historical component value `simulator`, which does not satisfy the closed domain expected by the corresponding halt-signature rules.

These remain disclosed historical pack issues. The v1.3.7 corrections are assessed separately.

No new independent PACK finding is asserted beyond the documented issues above.

## **7. Checks performed, per area**

### **S1 — v1.3.7 adapters**

**Method: RAN and READ.**

I inspected the v1.3.7 adapter implementation, its dispatch table, input-contract declarations, synthetic vectors and boundary-test machinery.

Because the original proposal candidate directory is intentionally omitted, I redirected the candidate dispatch test module in memory to the bundled adopted v1.3.7 pack.

I did not edit the source files.

v1.3.7 adapter dispatch tests against adopted pack bytes

# **19/19**

Passed locally

CPython 3.13.5 · candidate path substituted in memory · not pinned-container evidence

The tests cover:

- Adapter contracts and quoted pack text.
- Cited property domains and selecting values.
- VALUE_SUPPORT declarations.
- Synthetic non-fixture vectors.
- Boundary pairs and closed-domain exceptions.
- Shape ambiguity and fixture-ID branching checks.
- OWNER-SPECIFIED and OWNER-DECIDED classifications.
- Paired-outcome adapter execution boundaries.

No direct fixture-ID, filename or expected-output matching branch was identified in the inspected v1.3.7 adapters.

However, the independently constructed four-state sampled-output case exposes the unsupported domain restriction in S1-01.

The existing test suite passing is therefore not sufficient to establish complete D-013 semantic compliance.

#### **Fixture results**

**v1.3.6**

144 fixtures

# **127**

PASS

17

NOT_IMPLEMENTED

0 FAIL · 0 ERROR · supplied development run

**v1.3.7**

144 fixtures

# **143**

PASS

1

NOT_IMPLEMENTED

0 FAIL · 0 ERROR · supplied development run

#### **All 17 v1.3.6 NOT_IMPLEMENTED records**

| Fixture | Recorded reason                                     |
| ------- | --------------------------------------------------- |
| M13     | Lifecycle halt-event input shape unsupported        |
| M14     | Truncation primitive input shape unsupported        |
| M15     | Allowed-diagnostics input shape unsupported         |
| M17     | JSON-serialization primitive shape unsupported      |
| M27     | Legal-input predicate shape unsupported             |
| M36     | Parser syntax-error unit vector unsupported         |
| M37     | Runtime-pair outcome shape unsupported              |
| M41     | Operational-recovery input shape unsupported        |
| M42     | PD-01: invalid halt-signature component             |
| M47     | PD-01: invalid halt-signature component             |
| M48     | Change-class shape unsupported                      |
| M50     | Change-class shape unsupported                      |
| M53     | Change-class shape unsupported                      |
| M54     | Change-class shape unsupported                      |
| M58     | Change-class shape unsupported                      |
| P17     | Response object and port-manifest shape unsupported |
| R07     | Design-preflight shape unsupported                  |

The v1.3.7 remaining NOT_IMPLEMENTED record is P17, with its explicit OS-3 explanation.

**Method:** RAN extraction of every NOT_IMPLEMENTED record and inspected the adapter dispatch mechanisms. I did not independently reproduce all historical policy adjudications.

#### **Pack manifest verification**

| Pack           | Available entries verified | Mismatches |
| -------------- | -------------------------- | ---------- |
| v1.3.6         | 173                        | 0          |
| Adopted v1.3.7 | 176                        | 0          |

Both commands used `sha256sum -c --ignore-missing`, as instructed by the brief for packs with intentionally omitted exports.

The adopted v1.3.7 run is labelled as adopted, document-audit cleared and not F18 acceptance. Its recorded run class is development.

The v1.3.6 DEV-004 machine-readable labelling issue remains S1-02.

### **S2 — Control harness wiring**

**Method: RAN and READ.**

The control order contains F1–F15 and F17. F16 remains absent from the implemented procedures.

The shared status aggregators require nonempty result rows and propagate FAIL, ERROR, ROLE_NOT_SATISFIED and NOT_OBSERVED rather than unconditionally passing.

The production paths inspected include:

- Source AST and import checks.
- Static API signature and compile checks.
- Sandboxed factory checks.
- Null execution and repeated checker evaluation.
- Production pair comparison and classification.
- Mask-aware miter execution and replay.
- Panel corpus construction and evaluation.

The identified failures are concentrated in the acceptance predicates used to decide whether the specific behaviours have been demonstrated.

A-060 through A-064 remain author-decided readings with owner review pending. Nothing in this audit converts them into owner-approved interpretations.

### **S3 — D-041 Yosys memory isolation**

**Method: RAN local tests and READ source.**

Artifact container

# **256 MB**

Driver / checker execution

EDA container

# **1 GB**

Evaluator Yosys/SAT task

Architecture supported by the inspected launch and dispatch code; live kernel/container isolation was not independently exercised.

I verified that:

- `runner/artifact-container.args` retains both memory and memory-swap at `256m`.
- `runner/eda-container.args` changes those values to `1g`.
- The other substantive container flags remain equal.
- `src/openvef/sandbox.py:280–288` rejects non-Yosys requests using `eda=True`.
- The EDA harness is launched using its fixed `--eda` command.
- `sandbox/harness.py:214–226` independently rejects non-EDA tasks in that mode.
- The control runner verifies the D-041 freeze record before F4/F5 and validates the memory flags against the frozen values.

**Executed test suite:** `test_eda_container.py`

```
Ran 14 tests
OK
```

**Conclusion:** No source-level path was identified whereby the ordinary driver or checker task obtains the increased 1 GB limit. The inspected D-041 separation does not show a regression in the artifact-container memory restriction.

Live Docker memory enforcement remains a LIMITATION.

### **S4 — D-042 watchdog regression**

**Method: RAN both required diffs, RAN local watchdog tests, READ implementation and container logs.**

The exact commands executed were:

```
python tools/diff_runs.py \
  evidence/run-20261127T134112Z/results.jsonl \
  evidence/run-20261128T210526Z/results.jsonl
```

```
python tools/diff_runs.py \
  evidence/run-v137-20261128T110824Z/results.jsonl \
  evidence/run-v137-20261128T210331Z/results.jsonl
```

## **D-042 critical-field regression: passed**

Both bundled before/after comparisons independently recomputed

**v1.3.6**

# **0**

Critical-field changes

144 fixtures compared

135 byte-identical rows

9 timing-only changed rows

**v1.3.7**

# **0**

Critical-field changes

144 fixtures compared

135 byte-identical rows

9 timing-only changed rows

| Comparison field           | v1.3.6 | v1.3.7 |
| -------------------------- | ------ | ------ |
| Fixtures compared          | 144    | 144    |
| Missing fixtures           | 0      | 0      |
| Added fixtures             | 0      | 0      |
| Fixture order changed      | No     | No     |
| Status changes             | 0      | 0      |
| Category changes           | 0      | 0      |
| Actual changes             | 0      | 0      |
| Expected changes           | 0      | 0      |
| Changed field paths        | 5      | 5      |
| Changed fixture/path pairs | 45     | 45     |

The only changed paths in either pack are:

```
simulator.l334.median_s
simulator.l334.t_timeout_s
simulator.l334.wall_times_s[0]
simulator.l334.wall_times_s[1]
simulator.l334.wall_times_s[2]
```

The nine affected fixtures in both comparisons are M07, M31, M32, M33, M57, P01, P14, P21 and P42.

**I confirm the specific D-042 requirement: no bundled fixture status, category, actual or expected value changed.**

#### **Watchdog implementation**

The code implements the requested principal changes:

1. The simulation run clock starts after the iverilog build.
2. The per-step watchdog is evaluated before the total-run limit.
3. Total-run expiry during the `step` phase returns `driver_watchdog`.
4. Expiry during the `sim` phase continues to return `simulator_error`.
5. Import/factory expiry retains its A-037 handling.

The relevant pack references are Protocol L153, L154, L229, L247, L333, L334, L336 and L520.

**Local test suite:** `test_watchdog_timeout.py`

```
Ran 7 tests
OK (skipped=1)
```

Six tests passed; the Docker-backed infinite-loop test was skipped.

#### **Residual attribution limitation**

The heartbeat surrounds the entire trusted host call to `artifact.step()`.

In `sandbox/artifact_proc.py:138–177`, that call includes trusted pipe communication, receiving a reply and decoding the result. A trusted IPC or host-side failure that stalls during this interval could still leave the heartbeat in phase `step`.

D-042 establishes the intended classification for an actual hung driver. It does not independently distinguish every possible trusted communication hang from an artifact hang.

I did not reproduce a real evaluator-induced IPC hang. I therefore retain this as a LIMITATION rather than asserting an established new MAJOR.

The F11 incomplete-cap validation defect in C-04 is independent of the successful D-042 row-level regression.

### **S5 — D-043 image guard**

**Method: RAN local guard tests and READ shell implementation.**

I verified the intended sequence in `tools/ensure_pinned_image.sh`:

- Reject an unexpected requested tag.
- Inspect the current image ID.
- Accept immediately if it matches the pin.
- Download a missing tarball to a `.part` file.
- Check its byte size and SHA-256 before moving it into place.
- Recheck the final tarball before `docker load`.
- Reinspect the image ID after loading.
- Fail if the resulting ID does not match the configured pin.

No image-building path was found in the guard.

**Executed test suite:**

```
test_image_guard.py
Ran 4 tests
OK
```

#### **Mutable-tag residual**

`runner/run_f18_container.sh:69–70, 143, 160` checks the image tag but launches containers using that mutable tag rather than exclusively using the immutable verified image ID.

A concurrent retagging operation could therefore invalidate the earlier guard result.

This limitation is already disclosed in `docs/ENV-CHANGE-2026-11-27.md:143`: the guard does not detect an image changing during a run.

No actual execution on a wrong image was established from the bundled evidence. I do not double-count the disclosed limitation as a new finding.

Using the verified immutable image ID for every subsequent launch would remove this particular dependency on tag stability.

### **L — DEV-005 authorship and provenance**

**Method: RAN inventory and record comparisons; READ exception paths and documentation.**

Control files inventoried

# **33/33**

No missing inventory files or hash mismatches

Bundled control records labelled

# **16/16**

All carry the exact DEV-005 authorship label

I independently enumerated the files under `design/fifo/controls/`, excluding `README.md` and `slots.json`, and compared them with `docs/DEV-005-inventory.json`.

| Inventory check    | Result |
| ------------------ | ------ |
| Required files     | 33     |
| Inventory entries  | 33     |
| Missing entries    | 0      |
| Unexpected entries | 0      |
| SHA-256 mismatches | 0      |

Every bundled control record contains:

```
AI-written (DEV-005)
```

The authorship label is constructed before procedure invocation at `runner/run_controls.py:1070–1086`, so it also propagates through the inspected:

| Status path             | DEV-005 label |
| ----------------------- | ------------- |
| PASS                    | Present       |
| FAIL                    | Present       |
| ERROR                   | Present       |
| ARTIFACT_REJECTED       | Present       |
| ROLE_NOT_SATISFIED      | Present       |
| NOT_OBSERVED            | Present       |
| BLOCKED_OWNER_ARTIFACTS | Present       |
| NOT_WIRED               | Present       |

The applicable successful mask-use records carry:

```
cleared under DEV-001 (non-independent review saved)
```

The exceptional-path issue for that separate disclosure is recorded in L-01.

**Local provenance tests:**

```
Ran 3 tests
OK (skipped=1)
```

The commit verification test could not be completed without git history.

The inspected documentation expressly distinguishes the AI-written control logic from independent human validation, including the distinction between the reference driver's interface shell and its implementation logic.

I found no new affirmative independence claim in the inspected current control descriptions. I did not complete an exhaustive semantic review of every historical document and quoted commit message.

## **8. Container-test evidence verification**

The bundle contains:

```
evidence/container-tests-20261129T113950Z/
```

**Method: RAN integrity verification; READ container logs.**

| Evidence property               | Result |
| ------------------------------- | ------ |
| SHA256SUMS entries checked      | 46     |
| Hash mismatches                 | 0      |
| Recorded source-hash mismatches | 0      |
| Reported passing tests          | 522    |
| Reported skipped tests          | 3      |

The supplied container logs are hash-consistent with their evidence manifest, and the recorded source hashes match the bundled sources.

This establishes integrity of the supplied evidence package, not independent execution of the reported tests.

The container results remain author-generated development evidence.

## **9. What was not checked — named limitations**

The following limitations account for the 19 LIMITATION entries in the summary. Historical overlaps are explicitly identified rather than presented as newly discovered defects.

| ID      | Area      | Limitation                                                                                                                       |
| ------- | --------- | -------------------------------------------------------------------------------------------------------------------------------- |
| L-S1-1  | S1        | Direct pinned execution of both complete adapter/F18 paths and exact comparison with the original audit #5 execution unavailable |
| L-S1-2  | S1        | Original proposal pack and omitted audit exports unavailable for independent byte-for-byte comparison with the adopted pack      |
| L-S3-1  | S3        | Live Docker memory enforcement, cgroups and EDA/artifact isolation not exercised                                                 |
| L-S4-1  | S4        | Real hung-driver and evaluator-induced IPC-hang attribution not independently reproduced                                         |
| L-S5-1  | S5        | Real image download, restoration, daemon identity and disclosed mutable-tag race not independently exercised                     |
| A1-1-L1 | S6        | Semantic correctness of adapter citation support is not independently enforced                                                   |
| L-02    | S6        | Complete pinned F18 execution unavailable                                                                                        |
| L-03    | S6        | Full parser/schema adversarial rerun not performed                                                                               |
| L-04    | S6        | Full simulator/checker runtime verification not performed                                                                        |
| L-05    | S6        | Complete assembler and lifecycle re-audit not performed                                                                          |
| L-06    | S6        | Full freeze and signed-record verification not performed                                                                         |
| L-07    | S6        | Full mask-to-specification audit and independent human review not completed                                                      |
| L-08    | S6        | Every historical reading not independently re-adjudicated                                                                        |
| L-09    | S6        | Hardware/native-instruction and wall-clock coverage limited                                                                      |
| L-10    | S6        | SELF_REPORTED runtime forgery outside PROVEN remains open                                                                        |
| L-11    | S6        | Exhaustive project claims and assistance-log audit not completed                                                                 |
| L-C-1   | Controls  | Scratch-artifact mutation campaigns could not be executed through the pinned Docker production path                              |
| L-L-1   | Labelling | Inventory commit references and clean-tree history cannot be independently checked                                               |
| L-L-2   | Labelling | Exhaustive review of every historical document and quoted commit message not completed                                           |

Other standing disclosures that remain applicable:

DEV-001's independent human mask-review requirement remains unmet. DEV-002's human implementation audit remains unmet. DEV-004's evidentiary gaps remain open. DEV-005's AI authorship and non-independence limitations remain applicable, including the identified L439 and L415 issues.

The audit brief was written by the implementation author, and the project records disclose previous ChatGPT involvement. This is an audit by a different model from the author, but not a substitute for independent human research review.

## **10. Required remediation before implementation re-audit #7**

The owners should require the implementation author to address the identified defects using the following acceptance criteria.

| Priority | Finding    | Required regression test                                                  |
| -------- | ---------- | ------------------------------------------------------------------------- |
| P0       | C-01 / F2  | Constant-output, non-reactive driver must not pass as an actual echo      |
| P0       | C-02 / F4  | Correct divergence index with invalid replay must fail                    |
| P0       | C-03 / F9  | Seeded driver terminating with an error must not pass                     |
| P0       | C-04 / F11 | Short complete-labelled trace must fail cap verification                  |
| P0       | C-05 / F12 | Driver error without X conversion must not pass                           |
| P0       | C-06 / F15 | Ledger with entirely incorrect mutant IDs must fail                       |
| P0       | C-07 / F17 | Deterministic crashing checker must not satisfy nondeterministic role     |
| P1       | S1-01      | Valid sampled X/Z values must reach the legal-input predicate             |
| P2       | S1-02      | Required DEV-004 label present in applicable machine-readable run records |
| P2       | S2-01      | Non-PASS required control statuses distinguishable at process level       |
| P2       | C-08       | Adversarial probe execution and results made observable                   |
| P2       | L-01       | DEV-001 disclosure retained after relevant exceptional execution          |

The next bundle should retain these negative regression cases alongside the ordinary positive controls. A new ordinary 16/16 PASS run alone would not demonstrate that these findings had been resolved.

Where evaluator code changes, rerun both fixture packs, recompute critical-field differences, rerun the controls and pinned-container tests, and preserve the existing deviation disclosures.

## **11. Overall statement**

# **NOT CLEARED**

Implementation re-audit #6 · Final disposition

# **7**

BLOCKER

# **1**

MAJOR

# **4**

MINOR

# **19**

LIMITATION

Audited bundle SHA-256

47389c92546cac85ef835642e7d9ef20a520cd87e51207b70132f71db5d710fd

The uploaded bundle passed its integrity checks. Both D-042 F18 comparisons independently reproduced zero critical-field changes. The D-041 EDA memory separation is supported by the inspected implementation and passing local tests. All 33 required DEV-005 inventory entries match the bundled bytes, and all 16 bundled control records carry the required AI-authorship label.

Nevertheless, seven control procedures contain false-PASS acceptance paths. Several were directly demonstrated by executing their production adjudication code with independently constructed negative inputs. F15, in particular, passes a ledger in which every mutant identifier is incorrect.

The v1.3.7 adapter also imposes an unsupported restriction on four-state sampled outputs.

Under the owners' pre-recorded D-044 stopping rule, the presence of these BLOCKER, MAJOR and MINOR findings prevents Phase 1 from being recorded as AI-audit cleared on the basis of this report.

This conclusion does not allege fabricated evidence, does not imply that every bundled PASS observation is wrong, and does not establish a sandbox escape. It establishes that the current implementation's acceptance mechanisms are insufficient to substantiate several mandatory control claims.

No F18 acceptance, L555(5) human independent audit completion, L271 independent mask-review completion or F16 authorisation is granted.

**Final disposition: NOT CLEARED — seven false-PASS control defects, one unsupported adapter input restriction and four additional record or validation deficiencies require correction.**