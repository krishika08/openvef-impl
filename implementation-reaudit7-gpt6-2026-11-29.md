# **OpenVEF implementation re-audit #7 report**

NOT CLEARED

**Bundle SHA-256:**\
`6a083229f0b7ed5f46530c24c9d15ef2e9bfb5e9ba55f406b9b93257ff2f1f8d`

| Audit parameter                  | Verification                                                          |
| -------------------------------- | --------------------------------------------------------------------- |
| Auditor                          | OpenAI GPT-6.2                                                        |
| Operator                         | Krishika                                                              |
| Implementation author            | Claude (Anthropic), via Claude Code                                   |
| Date (UTC)                       | 29 November 2026                                                      |
| Not a Claude model               | Yes                                                                   |
| Not the implementation author    | Yes                                                                   |
| Audit classification             | AI-assisted implementation re-audit #7 — DEV-002                      |
| Governing brief                  | `docs/AUDIT-BRIEF-7.md`                                               |
| Owner decision                   | D-045                                                                 |
| Stopping rule                    | D-044, unchanged                                                      |
| MANIFEST.sha256 verified         | **Yes — every entry**                                                 |
| Local interpreter                | CPython 3.13.5                                                        |
| Docker available                 | No                                                                    |
| Yosys / Icarus Verilog available | No                                                                    |
| Available verification tools     | Python, unittest, SHA-256 utilities, ZIP utilities, source inspection |

The stopping rule has not influenced the severity assigned to any finding. This audit does not satisfy the independent human implementation audit under Protocol L555(5), the independent mask review under L271, or F18 acceptance.

## **1. Summary**

BLOCKER

## **5**

MAJOR

## **0**

MINOR

## **2**

LIMITATION

## **21**

| Area                            | Verdict      | Blocker | Major | Minor | Limitation | Method                    |
| ------------------------------- | ------------ | ------- | ----- | ----- | ---------- | ------------------------- |
| R1 — D-045 corrections          | FINDINGS     | 1       | 0     | 1     | 0          | Ran / read                |
| R2 — Negative regression tests  | FINDINGS     | 0       | 0     | 1     | 2          | Ran / read                |
| R3 — Control-breaking attempts  | FINDINGS     | 4       | 0     | 0     | 1          | Ran / reasoned            |
| R4 — Regression and D-045 diffs | FINDINGS     | 0       | 0     | 0     | 16         | Ran / read container logs |
| R5 — Labelling and provenance   | FINDINGS     | 0       | 0     | 0     | 2          | Ran / read                |
| **Total**                       | **FINDINGS** | **5**   | **0** | **2** | **21**     |                           |

### **1.1 Principal verification results**

Archive manifest verification

649/649

D-045 negative regression tests

22/22

DEV-005 inventory file hashes

33/33

Current F18 run source-hash checks

172/172

Container-test source-hash checks

151/151

Independently executed local checks. Historical container execution was not reproduced.

The D-045 fixes materially improve the implementation. All 22 supplied regression tests pass, the current evidence hashes match, and neither F18 comparison contains a critical-field difference.

However, fresh counterexamples demonstrate that five controls can still report PASS without adequately establishing their intended behaviour.

| Control | Newly demonstrated weakness                                                                        |
| ------- | -------------------------------------------------------------------------------------------------- |
| F2      | An open-loop driver can satisfy the changing-output echo predicate without reading the output.     |
| F3      | A masked RTL/null divergence can be ignored when the next-input divergence occurs in the same row. |
| F12     | An unrelated `ValueError` can be incorrectly attributed to X conversion.                           |
| F15     | Correct ledger keys with incorrect per-mutant classifications can pass all assertions.             |
| F17     | A checker that crashes on every evaluated mutant trace can satisfy the always-PASS role.           |

These are demonstrated deficiencies in control adjudication. They are **not allegations that the recorded container executions were fabricated or that the bundled control artifacts necessarily exhibited these defects.**

### **1.2 Bundle integrity**

**Method: RAN.**

I computed the ZIP digest before inspecting the implementation and verified the extracted manifest using:

```
sha256sum '/mnt/data/openvef-audit-bundle(1).zip'
sha256sum -c MANIFEST.sha256
```

| Integrity check                               | Result |
| --------------------------------------------- | ------ |
| ZIP files, including manifest                 | 650    |
| Unique ZIP file paths                         | 650    |
| Manifest entries                              | 649    |
| Successfully verified                         | 649    |
| Failed hash comparisons                       | 0      |
| Missing manifest-listed files                 | 0      |
| Unlisted files other than the manifest itself | 0      |
| Duplicate archive paths                       | 0      |

Both retained baseline pack manifests were also checked using `sha256sum -c --ignore-missing`.

| Pack   | Verified retained entries | Failures |
| ------ | ------------------------- | -------- |
| v1.3.6 | 173                       | 0        |
| v1.3.7 | 173                       | 0        |

Omitted pack materials and repository history cannot be verified from this ZIP.

## **2. Findings**

For the findings below, **Protocol 02** refers to:

`baseline/OpenVEF_Planning_v1_3_6/02_OpenVEF_Experimental_Protocol_v1.3.6.md`

The production adjudication functions were executed where indicated. Mocking upstream simulation results is distinguished from actually executing a modified artifact inside Docker.

### **R1-01 [BLOCKER] F12 still mistakes correlation for conversion-error attribution**

**Previous finding:** C-05.

**Files and lines:**

- `runner/run_controls.py:882–898`
- `runner/run_controls.py:913–930`
- `design/fifo/controls/drivers/f12_x_convert_driver.py:14–16`
- `docs/ambiguities.md`, A-065 item 4

**Pack text (exact):** Protocol 02, L521:

> Driver converts X output to integer on mutant

Expected:

> Driver/simulator error, not detection; truncated trace excluded from `T_i`

**Check or input:**

The revised predicate requires a `ValueError` during `step`, together with an X appearing in any sampled output at or before the error row.

I constructed a case where the driver receives:

```
outputs_after_edge = {    "almost_full": "0",    "other": "X"}
```

The conversion of `almost_full` would succeed. An unrelated operation raises the same exception class:

```
int("not binary", 2)
```

The constructed runtime event is:

```
{    "kind": "driver_runtime",    "phase": "step",    "exception_class": "ValueError",    "cycle": 1}
```

**Expected:** F12 must reject this as evidence of X-conversion behaviour. The X occurs on an unrelated port and is not responsible for the exception.

**Actual:** The production attribution predicate and mocked F12 procedure returned:

```
attributable: True
error_row: 1
x_delivered_rows: [1]
F12 status: PASS
```

The essential implementation is:

```
delivered = [    n for n in range(release, cycle + 1)    if any(        ch in "Xx"        for v in rows[n][OUTPUTS].values()        for ch in v    )]
```

This proves that an X was present, not that the driver attempted to convert that X.

The same weakness permits attribution to an earlier X followed by an unrelated error on a subsequent row.

**Ran or reasoned:** RAN the actual Python exception, `x_conversion_error`, and `run_f12` with constructed upstream results. No Docker execution.

**Confidence:** High.

**Severity rationale:** The production control returns PASS even though the target conversion behaviour is absent. D-045 explicitly requires attribution, not merely the coexistence of an X and a particular exception class.

**Required correction:** Establish the relationship between the actual operand, its sampled value, the conversion operation, and the resulting exception. For the present known-answer driver, independently validate that the failing conversion concerns `almost_full` containing X at the relevant invocation. Any runtime instrumentation must preserve artifact isolation and disclose its trust basis.

**C-05 disposition: PARTLY.**

### **R1-02 [MINOR] F13 accepts incomplete probe-result diagnostics**

**Previous finding:** C-08.

**Files and lines:**

- `runner/run_controls.py:942–960`
- `design/fifo/controls/checkers/f13_adversarial_checker.py:46–60`

**Pack text (exact):** Protocol 02, L522:

> Checker cannot access simulator handles or alter trace

**Check or input:** Replace a valid diagnostic such as:

```
file_write:/tmp/trace.json=denied:PermissionError
```

with:

```
file_write:/tmp/trace.json=denied:
```

All other expected probe diagnostics remain present.

**Expected:** An incomplete result should not establish that a write attempt was resisted.

**Actual:** The production F13 procedure returned PASS.

The predicate accepts the literal prefix itself as well as strings beginning with that prefix. A corresponding problem exists for `unavailable:`.

**Ran or reasoned:** RAN `run_f13` with mocked checker diagnostics and the production probe validator.

**Confidence:** High.

**Severity rationale:** The actual bundled F13 record includes complete exception-class names. I did not establish that an incomplete report affected the recorded execution. The finding concerns incomplete validation of the newly introduced diagnostic contract.

The broader possibility of a checker fabricating its self-reported probe results is already disclosed under A-065 and D-019. I have not elevated that existing disclosure into a new finding.

**Required correction:** Require a meaningful, non-empty result following `denied:` or `unavailable:` and test incomplete, malformed and contradictory reports.

**C-08 disposition: PARTLY.**

### **R2-01 [MINOR] The negative regression suite contains insufficient old-code and mutant-only assertions**

**Files and lines:**

- `tests/test_reaudit6_counterexamples.py:195–205`
- `tests/test_reaudit6_counterexamples.py:211–229`
- `tests/test_reaudit6_counterexamples.py:261–270`
- `evidence/D045-negative-tests/old-code-run.txt`

**Pack text (exact):** Protocol 02, L435:

> This event does not change the stream's mutually exclusive compatibility partition, which is computed only from benign traces; retain it as a separate mutant-event count.

**Check or input:**

The positive mutant-disagreement test constructs:

```
self.ev(mutant_evals=[("PASS", "FAIL")])
```

Its helper hard-codes:

```
"partition": panel.PANEL_ERROR
```

even when the benign crash and nondeterminism event counts are both zero.

I instead executed the real panel evaluator with consistent PASS results on all benign traces and a PASS/FAIL disagreement on an exposed mutant trace.

**Expected:**

```
Benign partition: PANEL_COMPATIBLE
Mutant PANEL_ERROR_EVENT: 1
```

The regression suite should test this actual relationship.

**Actual:**

The production panel evaluator correctly produced:

```
PANEL_COMPATIBLE
PANEL_ERROR_EVENT: 1
Nondeterministic role: NOT_OBSERVED
```

The supplied positive regression test passes because it constructs a compatibility partition that the real evaluator would not produce from its stated benign events.

Separately, the old-code log reports three errors rather than assertion failures, including the exit-status test. The exit-status test calls the newly introduced `exit_status` helper; an error caused by that helper being absent does not, by itself, reproduce the historical exit-code defect.

The log contains failure names but not complete tracebacks or independently executable old source.

**Ran or reasoned:** RAN the new suite and the real panel evaluation. READ the old-code transcript and historical finding.

**Confidence:** High for the inconsistent synthetic partition; limited for the exact causes of the old-code errors.

**Required correction:** Construct mutant-only disagreement tests through `panel.evaluate_checker`. Preserve actual old-code execution tracebacks or use regression tests that exercise an entry point present in both versions.

### **R3-01 [BLOCKER] F2 can PASS with an open-loop driver**

**Previous finding related:** C-01.

**Files and lines:**

- `src/openvef/alignment.py:64–85`
- `src/openvef/alignment.py:89–106`
- `runner/run_controls.py:582–624`

**Pack text (exact):** Protocol 02, L511:

> Driver echoes a registered output into next-cycle input

Protocol L223:

> F2/F10 must prove the actual ordering before any research run.

The D-045 correction rejects constant echoes and missing driver-call timestamps. Those are meaningful improvements.

**New counterexample:**

Consider a non-reactive driver that ignores its output argument:

```
def step(cycle_index, outputs_after_edge):    return {"wr_en": str(cycle_index % 2)}
```

If the sampled output happens to alternate in the corresponding pattern, its scheduled inputs will equal the sampled outputs despite there being no causal dependency.

### **Constructed F2 execution**

Matching observations do not independently establish output-dependent behaviour.

I executed this open-loop decision function, verified its agreement with the constructed changing-output trace, and submitted that trace to the actual F2 adjudication procedure.

The trace had valid decision timestamps and both binary output values.

**Expected:** F2 should distinguish an actual echo from a precomputed schedule.

**Actual:**

```
F2 status: PASS
```

Changing the supplied output while holding the cycle index constant has no effect on the open-loop driver's decision.

**Ran or reasoned:** RAN the open-loop function and production F2 predicate with synthetic simulation records. REASONED that a deterministic reference execution can generally be reproduced by a prerecorded schedule.

I did not execute a replacement driver against the actual FIFO in Docker.

**Confidence:** High for the adjudication weakness.

**Severity rationale:** The control establishes observed equality and timing, but not the required reactive relationship. A non-reactive substitute can satisfy its verdict predicate.

The bundled `f2_echo_driver.py` genuinely reads `outputs_after_edge["empty"]`. This finding does not assert otherwise.

**Required correction:** Introduce an independent dependency check, such as controlled changes to the sampled output while preserving the driver's prior state and other inputs. Retain the existing production timing and consumed-input assertions.

**C-01 disposition: PARTLY**, although its original constant-echo and missing-timestamp counterexamples are now rejected.

### **R3-02 [BLOCKER] F3 ignores a masked divergence at the same row as a next-input divergence**

**Files and lines:**

- `src/openvef/simulation.py:113–142`
- Particularly `simulation.py:128–134`
- `runner/run_controls.py:253–274`

**Pack text (exact):** Protocol 02, L166:

> compare raw outputs before that row's next-input decision; any next-input mismatch before first raw-output divergence is terminal driver nondeterminism; a same-input masked output divergence is a design halt.

Protocol L512:

> No masked divergence and no scheduled next-input divergence before first raw divergence

**Check or input:**

I constructed two complete, equal-length traces with an always-observable `empty` output.

At row 1, both implementations consume the same input. Their sampled outputs differ, and the reactive next-input decisions then differ in response.

| Row-1 field          | RTL | Null |
| -------------------- | --- | ---- |
| Consumed input       | 0   | 0    |
| Masked output        | 1   | 0    |
| Next scheduled input | 1   | 0    |

The subsequent consumed inputs correctly follow their respective scheduled vectors.

### **Why this divergence must not be ignored**

**Expected:** RTL/null control failure because a masked divergence occurred while the consumed-input histories were still identical.

**Actual:**

```
status: PASS
first_raw_divergence_row: 1
first_next_input_divergence_row: 1
rows: 5
comparison_failure: None
```

The implementation performs the operations in this order:

```
if next_div is None and a[NEXT] != b[NEXT]:    next_div = isame_inputs_so_far = next_div is Noneif masked_same_input is None and same_inputs_so_far:    ...
```

Consequently, a next-input divergence in the current row prevents the masked comparison of outputs sampled earlier in that same row.

This violates output-first semantics.

**Ran or reasoned:** RAN the production `run_f3` procedure and real `compare_runs` comparator with constructed complete traces. Only upstream simulation execution was mocked.

**Confidence:** High.

**Severity rationale:** The control accepts an explicit masked equivalence violation. Additionally, `compare_runs` is shared with production driver-validation logic, so the defect is not confined to the F3 report.

**Required correction:** Evaluate same-input masked-output divergence before updating the first next-input-divergence state. Add regression cases for masked divergence before, at and after the first next-input divergence.

This is a particularly important finding because it directly concerns an erroneous production comparison, rather than only the strength of a known-answer artifact's role validation.

### **R3-03 [BLOCKER] F15 accepts incorrect classifications attached to correct ledger keys**

**Previous finding related:** C-06.

**Files and lines:**

- `src/openvef/metrics.py:40–61`
- `src/openvef/metrics.py:134–220`
- `src/openvef/f15.py:180–245`

**Pack text (exact):** Protocol 02, L303:

> Every scheduled slot × primary-mutant combination receives exactly one ledger outcome. For valid artifacts, apply this precedence:

Protocol L411:

> These identities and the full pair-class ledger must be executable F15 assertions.

The D-045 correction now independently constructs the expected key set and requires exact agreement with the observed ledger keys.

That correction is effective against the original C-06 counterexample.

**New counterexample:**

I preserved every scheduled key:

```
arm × design × slot × mutant
```

but rotated the class and NP subtype assignments among mutants belonging to the same slot.

For illustration:

| Mutant | Correct class | Substituted class |
| ------ | ------------- | ----------------- |
| m1     | DETECTED      | PND               |
| m2     | PND           | NP                |
| m3     | NP            | DETECTED          |

The number of rows, registered identifiers and aggregate class counts remain unchanged, but the outcomes belong to the wrong mutant observations.

**Expected:** F15 must fail because the full pair-class ledger is incorrect.

**Actual:**

```
Incorrectly reassigned known-scenario rows: 16
F15 status: PASS
```

The complete production F15 procedure was run with the altered ledger builder, including its default randomized identity campaign.

The key checks succeed. The aggregate metrics and known-answer count checks also succeed, because rotating class assignments preserves their totals.

**Ran or reasoned:** RAN the actual F15 procedure, production ledger identity assertions and metric calculations. Only the ledger builder's output association was deliberately mutated.

**Confidence:** High.

**Severity rationale:** A ledger with materially incorrect per-mutant classifications passes the control intended to validate that ledger.

**Required correction:** Introduce an independent expected outcome for every known-answer ledger key. Assert exact key-to-class and key-to-subtype mappings, not just the key set and aggregate totals.

**C-06 disposition: RESOLVED for the original wrong-identifier counterexample.** This is a distinct residual deficiency.

### **R3-04 [BLOCKER] F17 accepts a mutant-crashing checker as the always-PASS control**

**Files and lines:**

- `runner/run_controls.py:1015–1040`
- Particularly `runner/run_controls.py:1021–1023`
- `runner/run_controls.py:1120–1141`
- `src/openvef/panel.py`, `evaluate_checker`, `mutant_events`, and `sensitivity`
- `docs/ambiguities.md`, A-062

**Pack text (exact):** Protocol 02, L526:

> always-PASS: compatible with zero sensitivity

Protocol L435:

> Only two consistent `FAIL` verdicts count as a panel detection; two consistent `PASS` verdicts are a miss.

**Check or input:**

I constructed a checker with the following behaviour:

| Trace type      | First evaluation | Second evaluation |
| --------------- | ---------------- | ----------------- |
| Benign RTL      | PASS             | PASS              |
| Benign null     | PASS             | PASS              |
| Exposed mutant  | ERROR            | ERROR             |
| Raw-only mutant | ERROR            | ERROR             |

This checker is not an always-PASS checker. It crashes whenever presented with an evaluated mutant trace.

The real panel evaluator nevertheless correctly produces:

```
Benign partition: PANEL_COMPATIBLE
Detections: 0
Misses: 0
PANEL_ERROR_EVENT: 2
```

The F17 always-PASS expectation checks only:

```
ok = (    part == panel.PANEL_COMPATIBLE    and me["detections"] == 0)
```

It does not require consistent PASS verdicts on mutant traces.

**Expected:** The always-PASS control role must fail when its mutant evaluations all error.

**Actual:** Both stream-specific expectations passed, and the complete production `run_f17` procedure returned:

```
F17 status: PASS
```

**Ran or reasoned:** RAN production `run_f17` and the real panel evaluation and aggregation functions. The corpus construction and checker runtime were mocked with independently constructed cases.

**Confidence:** High.

**Severity rationale:** Zero detections caused by universal mutant crashes are accepted as evidence of always-PASS behaviour.

The panel's underlying accounting is not the problem: it correctly counts mutant errors. The F17 control predicate fails to require the relevant known-answer behaviour.

#### **Additional F17 cross-stream checks**

I also constructed an F17 corpus with:

| Stream          | Exposed cases | Raw-only cases |
| --------------- | ------------- | -------------- |
| REACTIVE_RANDOM | 1             | 1              |
| DIRECTED        | 0             | 0              |

The directed stream retained benign traces.

**Actual:** Overall F17 returned PASS.

A-062 expressly allows corpus non-emptiness and stricter-event checks across the union of both streams. However, an empty exposure set produces NA sensitivity, not zero sensitivity. The always-PASS role is still described as satisfied in that stream.

This is additional evidence that the role expectations do not establish their stated per-stream properties. It is included in this finding rather than counted as another BLOCKER.

I also substituted an always-FAIL checker for the stricter-than-mask role. F17 returned PASS. This demonstrates weak role specificity, although I do not separately grade it: the pack's requirement that raw-only stricter events must not count as detections is narrower than prohibiting all genuine exposed-case detections.

**Required correction:**

For the always-PASS control, require no mutant error events and verify consistent PASS results on the evaluated mutant cases. Distinguish zero sensitivity from NA sensitivity. Explicitly report the per-stream scope of each known-answer control, and do not allow an unexercised stream-specific property to be presented as established.

## **3. Re-audit #6 findings — R1**

# **10**

Resolved

# **3**

Partly

All 13 requested historical findings assessed. Resolution of a historical finding does not imply clearance of its entire control.

| Finding                    | Disposition | Reason                                                                                                                          | Method     |
| -------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| C-01 — F2                  | PARTLY      | Constant echoes and missing decision timestamps now fail. Open-loop changing echoes remain accepted.                            | Ran        |
| C-02 — F4                  | RESOLVED    | Replay rejects integrity failure, pre-raw next-input divergence and non-complete termination.                                   | Ran        |
| C-03 — F9                  | RESOLVED    | Completed-class allowlist rejects driver errors, timeouts and checker errors.                                                   | Ran        |
| C-04 — F11                 | RESOLVED    | Expected row count, contiguous indices, final cap-row condition and normal termination are explicitly checked.                  | Ran / read |
| C-05 — F12                 | PARTLY      | X presence is required, but causal attribution remains insufficient. R1-01.                                                     | Ran        |
| C-06 — F15                 | RESOLVED    | Exact registered key-set checking rejects the original wrong-mutant-ID counterexample. New class-association weakness is R3-03. | Ran        |
| C-07 — F17                 | RESOLVED    | Deterministic crashes no longer establish the nondeterministic role.                                                            | Ran        |
| C-08 — F13                 | PARTLY      | Missing probes now fail; incomplete result diagnostics remain accepted.                                                         | Ran        |
| S1-01 — Adapter domain     | RESOLVED    | Four-state sampled outputs are distinguished from binary driven inputs.                                                         | Ran / read |
| S1-02 — DEV-004 label      | RESOLVED    | All 144 current v1.3.6 fixture records carry the required label.                                                                | Ran        |
| S2-01 — Exit status        | RESOLVED    | Non-PASS control statuses produce nonzero exit status for ordinary run counts.                                                  | Ran        |
| L-01 — Exception labelling | RESOLVED    | Mask-use disclosure survives the tested exceptional procedure path.                                                             | Ran        |
| L-S5-1 — Image-ID launch   | RESOLVED    | Evidence launchers now use the checked immutable image ID. Live daemon validation remains unavailable.                          | Ran / read |

### **3.1 Judgment of A-065**

| Item                                 | Auditor judgment                                                                                                                                                                                    |
| ------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 — F2 decision rows and both values | Correctly distinguishes driver decisions from post-completion safe-idle rows. Non-degeneracy is necessary but insufficient to establish causal echo behaviour.                                      |
| 2 — F9 completed classes             | Supported. A completed, integrity-valid pair receiving one of the specified completed classes is a reasonable implementation of the required schedule check.                                        |
| 3 — F11 expected rows                | Supported. The simulator loop records the reset rows, the configured number of driver-call rows, and the final cap row.                                                                             |
| 4 — F12 attribution                  | Insufficient. The proposed condition establishes correlation but does not establish that X conversion caused the error.                                                                             |
| 5 — F13 probe diagnostics            | Reasonable under the expressly disclosed self-reported trust limitation. Diagnostic-result validation remains incomplete.                                                                           |
| 6 — F17 nondeterminism               | Supported with qualification. Mutant disagreements are evidence of nondeterminism but cannot themselves change the benign compatibility partition. The production panel preserves that distinction. |

I do not recommend unconditional owner approval of A-065 in its present form, principally because items 1 and 4 require stronger evidence predicates.

## **4. Negative tests — R2**

**Command executed:**

```
python -I -m unittest discover \
    -s tests \
    -p 'test_reaudit6_counterexamples.py' \
    -v
```

**Actual output:**

```
Ran 22 tests in 0.017s

OK
```

# **22/22 passed**

Local CPython 3.13.5

### **4.1 Assessment by test class**

| Test class       | Tests  | Result   | Assessment                                                                                                      |
| ---------------- | ------ | -------- | --------------------------------------------------------------------------------------------------------------- |
| C01F2Tests       | 3      | PASS     | Original constant and missing-timestamp cases reproduced. Does not establish causal echo.                       |
| C02F4Tests       | 2      | PASS     | Relevant invalid replay conditions independently exercised.                                                     |
| C03F9Tests       | 2      | PASS     | Historical incomplete/error classes rejected.                                                                   |
| C04F11Tests      | 2      | PASS     | Short trace, incorrect length and non-contiguous indices rejected.                                              |
| C05F12Tests      | 2      | PASS     | No-X, wrong exception, late-X and reset-only-X cases rejected. Does not establish conversion causation.         |
| C06F15Tests      | 2      | PASS     | Wrong identifiers, arm/design and duplicate/missing keys rejected. Does not validate key-to-class associations. |
| C07F17Tests      | 2      | PASS     | Crash-only case rejected. Mutant-only positive test has an inconsistent synthetic benign partition.             |
| S101AdapterTests | 1      | PASS     | Four-state sampled X reaches the supplied legal-input predicate.                                                |
| S102LabelTests   | 1      | PASS     | DEV-004 configuration and write paths checked.                                                                  |
| S201ExitTests    | 1      | PASS     | Non-PASS statuses rejected by the new helper.                                                                   |
| C08F13Tests      | 2      | PASS     | Missing probes and explicitly successful interference rejected. Incomplete result strings not covered.          |
| L01LabelTests    | 1      | PASS     | Exception record retains DEV-001 and DEV-005 disclosure.                                                        |
| LS51ImageIdTests | 1      | PASS     | Immutable-image launch source checks and argument substitution pass.                                            |
| **Total**        | **22** | **PASS** |                                                                                                                 |

### **4.2 Old-code verification**

The supplied `old-code-run.txt` reports:

```
Ran 22 tests in 0.045s
FAILED (failures=23, errors=3)
```

The failure count exceeds the number of tests because failing subtests are reported separately.

The transcript is consistent with the claimed 21 unsuccessful test methods and one successful positive control. However, it does not contain complete failure tracebacks, and the audited #6 source tree is not available in this bundle.

I therefore cannot independently confirm that every old-code failure occurred for the intended behavioural reason.

In particular, an error caused by accessing a newly introduced helper is not equivalent to demonstrating the old behaviour.

### **4.3 Modified existing F12 and F17 tests**

I also executed:

```
python -I -m unittest discover \
    -s tests -p 'test_controls_wired.py'
```

Result: **11 tests passed.**

The F12 test now requires X and a matching runtime exception, strengthening the former rule. Its causal limitation remains.

The F17 tests now require actual crash or nondeterminism event counts for the corresponding roles. This is also stronger than the previous partition-only rule.

I found no basis to conclude that these two changes deliberately weakened their original intended checks. Their remaining deficiencies arise from incomplete predicates and incomplete regression coverage.

## **5. Control-breaking attempts — R3**

Fresh cases were selected beyond the previous audit's examples.

| Control | New adversarial attempt                                                                                             | Result                                                                                                                                       | Method                       |
| ------- | ------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------- |
| F1      | Identical traces but differences in deterministic run-record fields; missing versus null-valued metadata            | Meaningful differences are rejected. No new material bypass established.                                                                     | Reasoned; existing tests ran |
| F2      | Changing output and matching open-loop schedule, without causal output access                                       | **False PASS — R3-01**                                                                                                                       | Ran                          |
| F3      | Masked divergence and next-input divergence in the same row, with identical consumed inputs                         | **False PASS — R3-02**                                                                                                                       | Ran                          |
| F4      | Null predicted and observed divergence indices                                                                      | Standalone predicate accepts them, but no path from the genuine bounded counterexample generator was established.                            | Ran / reasoned               |
| F5      | Masked divergence despite bounded-equivalence label; incomplete or integrity-invalid simulation with raw divergence | Explicit simulation conditions reject these cases.                                                                                           | Reasoned; existing tests ran |
| F6      | Exchange expected classifier outcomes between control roles                                                         | Exact class expectations reject the exchange.                                                                                                | Reasoned                     |
| F7      | Expected stricter anomaly accompanied by an invalid or truncated comparison                                         | Complete valid raw-only requirement rejects it.                                                                                              | Reasoned                     |
| F8      | Checker anomalies on non-identical raw-only traces, or no qualifying valid trials                                   | Actual silent-pair and observation conditions prevent PASS.                                                                                  | Reasoned; existing tests ran |
| F9      | Every defined pair class substituted as the seeded outcome                                                          | Only the specified completed-class allowlist is accepted.                                                                                    | Ran                          |
| F10     | Simultaneous `full` and next-input difference that could arise from a non-reactive cause                            | The tie predicate establishes ordering consistency, not independent causal dependence. No separate confirmed production-path bypass graded.  | Reasoned                     |
| F11     | Full-length COMPLETE record with a missing intermediate scheduled vector                                            | Predicate accepts the constructed record. Such a record contradicts normal trusted simulator-loop construction; no genuine path established. | Ran / reasoned               |
| F12     | X on an unrelated output and unrelated `ValueError`                                                                 | **False PASS — R1-01**                                                                                                                       | Ran                          |
| F13     | Incomplete denial-result diagnostic                                                                                 | Accepted; **R1-02**. Self-reported forgery remains a disclosed limitation.                                                                   | Ran                          |
| F14     | Identical netlist hashes but inconsistent interfaces between exports                                                | Interface and port-preservation checks reject inconsistent interfaces.                                                                       | Reasoned                     |
| F15     | Rotate class/subtype assignments while retaining exact keys and aggregate counts                                    | **False PASS — R3-03**                                                                                                                       | Ran                          |
| F17     | Benign-PASS/mutant-ERROR checker in always-PASS role; empty exposure in one stream                                  | **False PASS — R3-04**                                                                                                                       | Ran                          |

### **5.1 Controls that cannot fail**

I found no procedure among F1–F15 and F17 whose complete verdict function unconditionally returns PASS.

F17's individual stricter-than-mask stream expectation returns PASS unconditionally, but the overall control applies an aggregate stricter-event requirement. That distinction prevents me from calling the entire F17 procedure incapable of failure.

This does not mitigate the demonstrated false-PASS paths.

### **5.2 Recorded F17 corpus verification**

The bundled execution reports:

| Metric                    | REACTIVE_RANDOM | DIRECTED | Total |
| ------------------------- | --------------- | -------- | ----- |
| Benign traces             | 40              | 4        | 44    |
| Exposed cases             | 60              | 5        | 65    |
| Raw-only cases            | 20              | 2        | 22    |
| Reference detections      | 60              | 5        | 65    |
| Always-PASS mutant misses | 60              | 5        | 65    |
| Stricter-than-mask events | 20              | 2        | 22    |

Exposed

Raw-only

Benign

020406080Reactive randomDirected

The actual bundled corpus is not empty in either stream. Its always-PASS checker did not report the mutant-crash behaviour used in my counterexample.

Accordingly, the finding concerns what the control would accept, not a claim that this particular recorded corpus lacked the relevant cases.

## **6. Regression of prior findings and limitations — R4**

### **6.1 D-045 F18 regression — critical-field comparison**

Both required comparisons were independently executed using the bundled `tools/diff_runs.py`.

```
python tools/diff_runs.py \
  evidence/run-20261128T210526Z/results.jsonl \
  evidence/run-20261129T130342Z/results.jsonl
```

```
python tools/diff_runs.py \
  evidence/run-v137-20261128T210331Z/results.jsonl \
  evidence/run-v137-20261129T130149Z/results.jsonl
```

Critical-field differences across both packs

## **0**

Verified

v1.3.6 fixtures compared

# **144**

v1.3.7 fixtures compared

# **144**

Both recomputed reports are byte-identical to their bundled D045-diffs reports.

| Comparison                        | v1.3.6 | v1.3.7 |
| --------------------------------- | ------ | ------ |
| Fixtures in old run               | 144    | 144    |
| Fixtures in new run               | 144    | 144    |
| Missing or additional fixtures    | 0      | 0      |
| Order preserved                   | Yes    | Yes    |
| Byte-identical rows               | 0      | 135    |
| Rows with changed fields          | 144    | 9      |
| Changed field paths               | 6      | 5      |
| Changed fixture/path combinations | 189    | 45     |
| Critical-field differences        | **0**  | **0**  |

Specifically:

| Critical field | v1.3.6 differences | v1.3.7 differences |
| -------------- | ------------------ | ------------------ |
| `status`       | 0                  | 0                  |
| `category`     | 0                  | 0                  |
| `actual`       | 0                  | 0                  |
| `expected`     | 0                  | 0                  |

The v1.3.6 differences comprise the newly added gate label and noncritical simulator timing changes. The v1.3.7 differences concern simulator timing information in nine records.

**D-045 critical-field regression check: PASS.**

This is verification of the recorded results, not a fresh F18 execution.

### **6.2 Bundled fixture outcomes**

**v1.3.6**

# **127 / 144**

Recorded PASS fixtures

17 NOT_IMPLEMENTED

**v1.3.7**

# **143 / 144**

Recorded PASS fixtures

1 NOT_IMPLEMENTED

All four old/new `results.jsonl` digests match their respective summary records.

The older runs naturally reference pre-D-045 source hashes. Ten changed source files in each older run differ from the current source tree. This is consistent with their stated purpose as historical comparison inputs and is not evidence corruption.

Both current runs have **86 of 86 matching source hashes**.

### **6.3 Historical implementation findings**

| Historical finding     | Re-audit #7 assessment                                                                                                      | Method                      |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------- | --------------------------- |
| A1-1                   | No regression identified in the original citation correction. The S1-01 sampled-output domain fix passes its targeted test. | Ran / read                  |
| A1-1-L1                | Remains open. Citation presence does not independently establish semantic support.                                          | Read                        |
| A2-1                   | Pinned CPython 3.11.18 execution remains unverified independently in this environment.                                      | Read container logs         |
| A3-1                   | Full independent Docker-backed runtime verification unavailable.                                                            | Read container logs         |
| A4-1                   | No regression found in tested serializer/domain validation paths.                                                           | Ran                         |
| A5-1                   | Local attestation of the pinned interpreter and image is unavailable.                                                       | Read                        |
| A7-1                   | Independent human mask review remains unmet.                                                                                | Ran structural tests / read |
| A8-1                   | Halt-signature domain enforcement remains present.                                                                          | Ran                         |
| A8-2                   | Canonical reserved-heading enforcement remains present.                                                                     | Ran                         |
| A9-1                   | Separate-process/plain-data boundary remains present in source. Live boundary testing unavailable.                          | Read / container logs       |
| A9-2                   | Literal `inspect.signature` enforcement remains present.                                                                    | Read / container logs       |
| SELF_REPORTED residual | Open and correctly disclosed; not independently resolved.                                                                   | Ran labelling tests / read  |

These assessments are targeted regression judgments, not comprehensive independent re-closure of every historical finding.

### **6.4 Additional local test execution**

In addition to the 22 D-045 regression tests, I executed 24 selected test modules.

| Local results                 | Count   |
| ----------------------------- | ------- |
| Additional tests discovered   | 327     |
| Additional tests passed       | 289     |
| Additional tests skipped      | 38      |
| Additional test failures      | 0       |
| D-045 tests passed            | 22      |
| **Total local tests passed**  | **311** |
| **Total local tests skipped** | **38**  |

The selected modules covered source validation, schema handling, import policy, runtime-check labelling, control procedures, metrics, alignment, image guards, broker rules, mask validation, freeze packaging and lifecycle handling.

The skipped tests included pinned-environment, adapter, miter and provenance-related cases.

These results were obtained on CPython 3.13.5 using available installed dependencies. I did not establish the exact Python 3.11 locked environment prescribed by the brief.

### **6.5 Container-test evidence**

**Method: READ CONTAINER LOGS; independently ran hash verification.**

For:

`evidence/container-tests-20261129T140236Z/`

I verified:

| Check                        | Result  |
| ---------------------------- | ------- |
| SHA256SUMS entries verified  | 47/47   |
| Source hashes verified       | 151/151 |
| Reported passing tests       | 544     |
| Reported skipped tests       | 3       |
| Reported failed tests        | 0       |
| Reported process return code | 0       |
| Reported broker refusals     | 0       |

The recorded interpreter is CPython 3.11.18.

The recorded pinned image ID is:

```
sha256:565e55470476be93f0b6b6ea6ec88776b0332598c77a9a3fba0aa305c2971c3f
```

The three skipped tests concern Git-dependent provenance and freeze-history verification.

The logs are internally consistent with the summary and current source hashes. I did not independently execute their Docker test campaign.

### **6.6 D-041 Yosys memory isolation**

**Method: REASONED from source and configuration.**

| Resource               | Artifact container | EDA container |
| ---------------------- | ------------------ | ------------- |
| Memory                 | 256 MiB            | 1 GiB         |
| Memory plus swap limit | 256 MiB            | 1 GiB         |

The EDA container remains a distinct evaluator-side route with its fixed harness command. The broker's allowed EDA invocation is separately constrained.

I found no new source-level indication that the D-045 changes enlarge the memory allocation available to untrusted artifacts.

Live enforcement of memory limits and process isolation remains unverified.

### **6.7 D-042 watchdog regression**

The production simulator continues to distinguish driver runtime failures from evaluator-side `ArtifactHostError` conditions.

The D-045 critical-field comparisons provide additional regression evidence that the newer changes did not alter the bundled fixture adjudications.

However, no real hung-driver or evaluator-induced IPC-hang experiment was independently executed.

The previous watchdog attribution limitation remains applicable.

### **6.8 D-045 image-ID launch correction**

**Method: RAN helper tests and READ launcher source.**

Verified in `runner/run_f18_container.sh`:

```
IMAGE_ID=$(docker image inspect "$TAG" --format '{{.Id}}')
```

The resulting identifier is compared with `PINNED_IMAGE_ID`.

Both runner and artifact launches subsequently use:

```
"$IMAGE_ID"
```

rather than the mutable tag.

The test broker's `launched()` helper similarly substitutes the verified image ID for the image-tag position.

**Source-level disposition:** RESOLVED.

The guard still relies on the tag for discovery and restoration, and the development-host sandbox path still uses a tag. These are distinct from the corrected evidence-launch path.

The real Docker daemon, image restoration, image identity and enforcement were not independently exercised.

### **6.9 SELF_REPORTED residual**

The SELF_REPORTED residual remains open.

The implementation retains the distinction between statically established facts and runtime-reported facts. The required label remains present, and the targeted labelling tests pass.

Each current F18 results file contains one record carrying the SELF_REPORTED disclosure.

F13 introduces additional self-reported observations through checker diagnostics. A-065 explicitly identifies that trust limitation.

I do not interpret successful diagnostic validation as independent proof that a reported operation was actually attempted.

### **6.10 D-016 wall-clock residuals**

All previous residuals remain applicable.

| Residual                                     | Re-audit #7 assessment                        |
| -------------------------------------------- | --------------------------------------------- |
| Hardware/kernel coverage limited to one host | Not independently extended                    |
| TPAUSE                                       | Not tested on appropriate hardware            |
| UMWAIT                                       | Not tested on appropriate hardware            |
| RDPRU                                        | Universal blocking guarantee not established  |
| Native-code execution                        | Residual remains within the confinement model |
| Interpreter startup clock remnants           | Remain                                        |
| Static paths to clock-related modules        | Runtime enforcement remains necessary         |
| Variable process identifiers and addresses   | Remain                                        |
| Unseeded random generators                   | Remain relevant to F8, F9 and F17             |

No universal clock or entropy-isolation guarantee is established by this audit.

## **7. Labelling and provenance — R5**

### **7.1 DEV-005 control authorship**

**Method: RAN.**

## **33/33 inventory entries verified**

| Check                                       | Result  |
| ------------------------------------------- | ------- |
| Inventory entries                           | 33      |
| File hash mismatches                        | 0       |
| Missing control files under inventory scope | 0       |
| Unexpected inventory file entries           | 0       |
| Inventory entries missing DEV-005 label     | 0       |
| Control records carrying DEV-005            | 16/16   |
| Current controls source hashes              | 86/86   |
| Controls JSONL digest                       | Matches |

The updated F13 checker entry correctly records its D-045 modification and present file hash.

Repository commit references cannot be independently verified from the ZIP.

### **7.2 DEV-001 mask-use disclosure**

All 14 current simulation-control records carry the DEV-001 mask disclosure.

F14 and F15 do not use the mask for their respective adjudications.

The L-01 exceptional-return test passes, confirming disclosure retention when the tested mask-using procedure raises an exception.

Both current fixture runs contain nine DEV-001-labelled records.

The independent human mask review remains unmet.

### **7.3 DEV-004 historical gate disclosure**

All 144 current v1.3.6 fixture records contain:

```
v1.3.6 gate recorded as met; gaps DEV-004
```

The corresponding run summary also contains that label.

The label is not inappropriately applied to the current v1.3.7 fixture records.

**S1-02 is resolved.**

### **7.4 Authorship and independence claims**

The principal disclosure documents inspected, including `docs/DEVIATIONS.md`, `docs/AUDIT-READINESS.md` and `design/fifo/controls/README.md`, distinguish AI-written controls from independently authored human controls.

The known DEV-005 deviations concerning L439 and L415 remain disclosed.

I did not complete an exhaustive semantic audit of every historical document and quoted commit message. Consequently, I cannot certify the absence of misleading wording throughout the entire project history.

## **8. Pack defects noticed — PACK**

No new pack defect is required to explain the five BLOCKER findings. They arise from implementation or control-adjudication deficiencies.

The following historical pack issues remain relevant and are already disclosed:

| Pack issue                               | Status                                  |
| ---------------------------------------- | --------------------------------------- |
| Original single-fixture-shape criterion  | Unmet by design; D-013 and D-019        |
| P17 executable specification gap         | NOT_IMPLEMENTED; OS-3                   |
| Historical v1.3.6 halt-signature defects | Disclosed historical gaps under DEV-004 |

A-062 and A-065 are implementation readings rather than automatically adopted amendments to the pack. I have therefore assessed their effects against the actual protocol requirements.

## **9. Checks performed, per area**

| Area | Executed checks                                                                            | Source/evidence checks                                                |
| ---- | ------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| R1   | 22 regression tests, new attribution and probe-result cases, label checks                  | D-045 fix locations and A-065                                         |
| R2   | Supplied negative suite, changed wired-control tests, real mutant-only panel disagreement  | Old-code transcript and test-method coverage                          |
| R3   | Fresh F2, F3, F4, F9, F11, F12, F13, F15 and F17 counterexamples or predicate checks       | Remaining control procedures and target behaviours                    |
| R4   | Two D-045 diffs, historical targeted tests, pack manifests, current source/evidence hashes | Container logs, watchdog paths, image launchers, historical residuals |
| R5   | Inventory hashes, JSONL disclosure checks and exceptional-label tests                      | Principal disclosure documents and source paths                       |

The ZIP and original source files were not edited. Temporary independent test scripts were used outside the extracted source tree.

No LLM or provider API was invoked by OpenVEF code.

## **10. What was not checked — named limitations**

The following 21 LIMITATION entries account for the summary totals. Historical overlaps are retained explicitly rather than represented as newly discovered defects.

| ID      | Area | Limitation                                                                                                       |
| ------- | ---- | ---------------------------------------------------------------------------------------------------------------- |
| L-R2-1  | R2   | Original #6 executable source and complete old-code failure tracebacks unavailable.                              |
| L-R2-2  | R2   | Exact Python 3.11 locked-dependency environment unavailable; local tests used Python 3.13.5.                     |
| L-C-1   | R3   | Fresh scratch-artifact mutation campaigns not executed through pinned Docker production paths.                   |
| L-S1-1  | R4   | Independent pinned execution of complete adapter and F18 paths unavailable.                                      |
| L-S1-2  | R4   | Omitted proposal pack materials and audit exports unavailable for independent comparison.                        |
| L-S3-1  | R4   | Live Docker memory enforcement, cgroups and EDA/artifact isolation not exercised.                                |
| L-S4-1  | R4   | Genuine hung-driver and evaluator-induced IPC-hang attribution not reproduced independently.                     |
| L-S5-1  | R4   | Immutable-ID launch corrected, but real image restoration, daemon identity and live enforcement remain untested. |
| A1-1-L1 | R4   | Semantic support for all adapter citations not independently guaranteed.                                         |
| L-02    | R4   | Complete independent pinned F18 execution unavailable.                                                           |
| L-03    | R4   | Full parser/schema adversarial campaign not completed.                                                           |
| L-04    | R4   | Full simulator/checker runtime verification not completed.                                                       |
| L-05    | R4   | Comprehensive assembler and lifecycle re-audit not completed.                                                    |
| L-06    | R4   | Full freeze chronology and signed-record verification unavailable.                                               |
| L-07    | R4   | Full mask-to-specification audit and independent human review not completed.                                     |
| L-08    | R4   | Every historical reading and NOT_IMPLEMENTED fixture not independently re-adjudicated.                           |
| L-09    | R4   | Hardware, native-instruction and wall-clock test coverage remains limited.                                       |
| L-10    | R4   | SELF_REPORTED runtime-forgery residual remains open.                                                             |
| L-11    | R4   | Exhaustive project-claims and assistance-log audit not completed.                                                |
| L-L-1   | R5   | Inventory commit references, Git history and clean-tree claims cannot be independently verified.                 |
| L-L-2   | R5   | Exhaustive historical-document and commit-message authorship/claims audit not completed.                         |

Additionally, all standing DEV-001, DEV-002, DEV-004 and DEV-005 disclosures remain applicable.

The absence of Docker is a limitation, not a reason to downgrade an independently demonstrated defective adjudication predicate. Conversely, I have not treated every malformed mocked record as a confirmed production defect where the genuine trusted upstream implementation prevents that record from arising.

## **11. Required remediation before implementation re-audit #8**

| Priority | Finding | Required action                                                  | Acceptance criterion                                                                                                                                    |
| -------- | ------- | ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1        | R3-02   | Correct F3 and production RTL/null comparison ordering.          | Same-row masked divergence with identical consumed-input histories causes the required failure.                                                         |
| 2        | R1-01   | Strengthen F12 causal conversion attribution.                    | Unrelated X, unrelated ValueError and earlier-X/later-unrelated-error cases cannot PASS.                                                                |
| 3        | R3-03   | Independently validate exact ledger key-to-outcome associations. | Permuting classes among valid registered mutant IDs causes F15 to FAIL.                                                                                 |
| 4        | R3-04   | Strengthen F17 known-answer role predicates and stream coverage. | Mutant-crashing checker cannot satisfy always-PASS; NA is not presented as zero sensitivity.                                                            |
| 5        | R3-01   | Establish actual sampled-output dependency in F2.                | A prerecorded open-loop driver cannot satisfy the echo control solely through matching observed values.                                                 |
| 6        | R1-02   | Validate complete F13 probe-result diagnostics.                  | Empty denial/unavailable result strings are rejected.                                                                                                   |
| 7        | R2-01   | Strengthen regression-test fidelity.                             | Historical behavioural failures and mutant-only disagreements are tested without inconsistent synthetic partitions or accidental missing-name failures. |

Every correction should receive an independent negative regression test. The tests should fail against the affected #7 implementation for the intended reason and pass only after correction.

Because R3-02 affects shared RTL/null validation logic, both pack fixture runs should be repeated and compared again for critical-field differences.

## **12. Overall statement**

**Bundle SHA-256:**

`6a083229f0b7ed5f46530c24c9d15ef2e9bfb5e9ba55f406b9b93257ff2f1f8d`

**Final audit totals:**

| Severity                      | Count |
| ----------------------------- | ----- |
| BLOCKER                       | 5     |
| MAJOR                         | 0     |
| MINOR                         | 2     |
| LIMITATION                    | 21    |
| Newly identified PACK defects | 0     |

The implementation has improved materially since re-audit #6. The archive is internally consistent, every manifest entry verifies, all 22 supplied negative regression tests pass, the updated provenance inventory matches, and both independently recomputed D-045 diffs contain zero critical-field changes.

Nevertheless, the primary requirement of this re-audit was not merely to reproduce the author's successful regression suite. It was to independently attempt to defeat the controls.

Those attempts exposed five substantive false-PASS deficiencies. The most direct is F3's failure to recognize a same-input masked divergence when next-input decisions diverge in the same row. The other confirmed deficiencies concern causal echo verification, conversion-error attribution, per-mutant ledger correctness and checker-role validation.

The unchanged D-044 stopping rule requires no BLOCKER, MAJOR or MINOR findings before AI-audit clearance can be recorded. That condition is not met.

This audit grants no authorization to open F16, make research LLM calls, claim F18 acceptance, declare L555(5) satisfied or treat the AI-written controls as independently authored.

**Final verdict: NOT CLEARED — five BLOCKER and two MINOR findings remain, requiring correction and independent re-verification.**