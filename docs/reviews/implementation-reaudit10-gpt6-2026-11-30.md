## **1. Archive integrity**

SHA-256 verified

**Uploaded ZIP:** `openvef-audit-bundle (2).zip`

**SHA-256:**

```
591ccb3e793f9e5f1072617a8f633158b9404313b8b5678d5458e94775cb4eec
```

### **MANIFEST.sha256 verification**

**677 of 677 manifest entries matched.**

| Integrity check                   | Result |
| --------------------------------- | ------ |
| Files in ZIP                      | 678    |
| Entries in MANIFEST.sha256        | 677    |
| Hash mismatches                   | 0      |
| Manifest entries missing from ZIP | 0      |
| Unmanifested files                | 0      |
| Manifest parsing errors           | 0      |

The 678th file is `MANIFEST.sha256` itself, which is not listed in its own manifest. No integrity discrepancy was found.

This establishes archive integrity, **not implementation correctness**.

## **2. Audit standing and method**

The audit was conducted independently of the implementation author. I did not use Claude to author, execute or validate this audit.

**Operator named in the bundle:** Krishika.\
**Audit target:** OpenVEF re-audit #10.\
**Development version:** v1.3.7, with v1.3.6 comparison evidence.

I treated the following as separate evidence categories:

- **RAN:** I executed the code or test.
- **REASONED:** I inspected the implementation, source, test logic, output or existing execution record without claiming to have executed that particular check.

The developer-authored D-051 red-team suite was not treated as independent proof. Its execution is useful evidence, but its test design and coverage claims still required inspection.

## **3. Area-by-area results**

| Audit area                                     | Result   | Method         | Findings     |
| ---------------------------------------------- | -------- | -------------- | ------------ |
| R1 — B1, B2, B3 corrections                    | PASS     | RAN + REASONED | 0            |
| R2 — F1–F15 and F17 obligations                | PASS     | RAN + REASONED | 0            |
| R3 — D-051 red-team matrix                     | PASS     | RAN + REASONED | 0            |
| R4 — Historical regressions and D-051 diffs    | FINDINGS | RAN + REASONED | 1 limitation |
| R5 — Evidence, authorship and deviation labels | PASS     | RAN + REASONED | 0            |

### **R1 — B1, B2 and B3**

PASS

**B1 — Production vector validation**

- **REASONED:** `runner/run_controls.py:605–701`.
- **REASONED:** `sandbox/vectors.py:33`, `sandbox/sim_cocotb.py:25–26,166`, and `sandbox/harness.py:128–188`.
- **RAN:** D-051 red-team tests and the relevant historical regression tests.

F2 now checks replay decisions against the production `vector_reason` validator. The baseline replay checks whole decision vectors, and the counterfactual checks that earlier decisions remain consistent before the intended decision changes.

I found no replacement validation path that merely accepts a replay because its expected output was hard-coded.

**B2 — F12 exception attribution**

- **REASONED:** `runner/run_controls.py:1058–1125`.
- **RAN:** D-051 red-team tests and historical #7/#8 regression tests.

The evaluator calculates the expected conversion error using `int(v, 2)`. The control checks the runtime event's class, message, phase, cycle and `almost_full` value.

It also tests counterfactuals in which `almost_full` is changed to `0` and `1`, and a third case in which other X/Z outputs are made valid while the original conversion condition remains.

The near-miss cases are included in the test suite. I found no reproduced version of the #8 unrelated-conversion attribution failure.

**B3 — F17 reference-checker raw-only cases**

- **REASONED:** `runner/run_controls.py:1264–1314,1391–1447`.
- **RAN:** D-051 red-team tests and historical #7/#8 regression tests.

The reference-checker role requires raw-only don't-care cases to pass. Missing raw-only coverage is not treated as a successful check, and a `FAIL` result takes precedence over a non-exercised obligation.

I found no reproduced case where `NOT_EXERCISED` masks a real failure.

**R1 conclusion:** All three corrections are present in the inspected implementation, and the corresponding test suites pass in the diagnostic runtime described below.

### **R2 — CONTROL-OBLIGATIONS**

PASS

I checked the obligations in `docs/CONTROL-OBLIGATIONS.md` against their corresponding implementation paths. The following table records the method and the principal source location for each control.

| Control | Implementation reviewed                                                                                | Method         | Result |
| ------- | ------------------------------------------------------------------------------------------------------ | -------------- | ------ |
| F1      | `runner/run_controls.py:227–258`                                                                       | REASONED + RAN | PASS   |
| F2      | `runner/run_controls.py:605–701`                                                                       | REASONED + RAN | PASS   |
| F3      | `runner/run_controls.py:268–291`                                                                       | REASONED + RAN | PASS   |
| F4      | `runner/run_controls.py:415–444`                                                                       | REASONED + RAN | PASS   |
| F5      | `runner/run_controls.py:447–482`                                                                       | REASONED + RAN | PASS   |
| F6      | `runner/run_controls.py:761–781`                                                                       | REASONED + RAN | PASS   |
| F7      | `runner/run_controls.py:795–815`                                                                       | REASONED + RAN | PASS   |
| F8      | `runner/run_controls.py:824–876`                                                                       | REASONED + RAN | PASS   |
| F9      | `runner/run_controls.py:889–914`                                                                       | REASONED + RAN | PASS   |
| F10     | `runner/run_controls.py:922–996`                                                                       | REASONED + RAN | PASS   |
| F11     | `runner/run_controls.py:1005–1044`                                                                     | REASONED + RAN | PASS   |
| F12     | `runner/run_controls.py:1058–1158`                                                                     | REASONED + RAN | PASS   |
| F13     | `runner/run_controls.py:1161–1237`                                                                     | REASONED + RAN | PASS   |
| F14     | `runner/run_controls.py:120–134`; `src/openvef/f14.py:27–58`                                           | REASONED + RAN | PASS   |
| F15     | `runner/run_controls.py:137–150`; `src/openvef/f15.py:180–252`; `src/openvef/f15_ledger_keys.py:18–43` | REASONED + RAN | PASS   |
| F17     | `runner/run_controls.py:1240–1447`                                                                     | REASONED + RAN | PASS   |

Additional observations:

- F1 checks repeated runs, frozen trace equality and separate checker invocations.
- F2 and F10 both apply replay-vector validation, rather than accepting an incomplete replay.
- F3 checks masked divergence and next-input divergence at the relevant stage.
- F4 and F5 enforce the exposed-counterexample and raw-only don't-care requirements.
- F8 requires all 16 trials; I found no early-success shortcut that treats an incomplete trial set as a pass.
- F11 checks the exact cap-row accounting and distinguishes a timeout from a completed run.
- F13 requires two calls using fresh copies and validates the probe results rather than simply accepting `PASS`.
- F14 checks repeated export hashes and interface information.
- F15 checks expected classifications and ledger identities, including the NP subtype.
- F17 checks obligations by checker role and stream; an empty or unexercised corpus cannot silently pass.

**Important distinction:** The bundle's controls execution records contain 16/16 PASS under Python 3.11.18. I inspected those records and their hashes. I did **not** independently rerun the 16 controls in that pinned container.

That evidence supports the implementation review, but it is not independent pinned-runtime execution evidence.

### **R3 — D-051 red-team matrix**

PASS

**RAN — executed tests:**

| Test suite                               | Result              |
| ---------------------------------------- | ------------------- |
| `tests/test_redteam_d051.py`             | 75 passed           |
| `tests/test_reaudit6_counterexamples.py` | 22 passed           |
| `tests/test_reaudit7_counterexamples.py` | 29 total; 2 skipped |
| `tests/test_reaudit8_counterexamples.py` | 15 total; 1 skipped |

**REASONED — matrix inspection:**

The matrix contains 96 unique cells: 16 controls multiplied by six tricks.

- 78 cells reference executable tests.
- 18 cells provide reasons why a trick cannot be applied.
- I checked that the referenced tests exist and inspected the reasoning for the 18 non-test cells.

The matrix covers the relevant failure modes, including:

- Selectively reactive and open-loop drivers.
- Invalid or incomplete replay vectors.
- Vacuous or zero-row passes.
- Masked divergence and incorrect tie classification.
- Missing trial execution.
- Incorrect exception attribution.
- Missing probe execution.
- Wrong ledger classifications.
- Incorrect `NOT_EXERCISED` handling.
- Reference-checker false positives and crashes.

The developer's `pre-fix-run.txt` records 14 failures and three errors; `post-fix-run.txt` records 75 tests passing. I read both records. They are supporting evidence of the developer's correction process, **not independent proof**.

The red-team tests themselves also remain developer-authored. My independent contribution was inspecting the requirements, implementation paths, test references and failure scenarios, and executing the available suites.

**R3 conclusion:** No new D-051 matrix defect or false-pass path was identified.

### **R4 — Historical regressions and D-051 output differences**

Implementation regressions not reproduced

**RAN — historical regression tests**

The #6, #7 and #8 counterexample suites executed as listed above. The Docker-dependent tests were skipped, not counted as successful executions.

The historical issues checked included:

| Earlier audit | Important findings checked                                                                                                                                               |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| #6            | F2 replay, F4 counterexamples, F9 pair classification, F11 timeout accounting, F12 error attribution, F15 classifications, F17 checker behavior and F13 probe attempts   |
| #7            | F2 selective-reactivity/open-loop behavior, F3 same-row masked divergence, F12 attribution, F13 probe diagnostics, F15 classifications and F17 crashing-checker behavior |
| #8            | F12 unrelated-conversion attribution, F2 selectively reactive driver, and F17 `NOT_EXERCISED` masking failures                                                           |

**REASONED:** I also inspected the historical #1–#8 reports and their recorded dispositions. I found no reason to reopen a previously resolved implementation finding based on the current code and available regressions.

#### **D-051 diffs**

**RAN:** `python -I tools/diff_runs.py` on the two old/new result pairs.

| Comparison | Rows | Changed rows | Nature of differences             |
| ---------- | ---- | ------------ | --------------------------------- |
| v1.3.6     | 144  | 9            | L334 simulator timing fields only |
| v1.3.7     | 144  | 9            | L334 simulator timing fields only |

Both comparisons preserved row order. In each case:

- 135 rows were unchanged.
- All nine differences were confined to `simulator.l334` timing fields (`median_s`, `t_timeout_s`, and `wall_times_s`).
- No critical outcome, category, actual-value or expected-value field changed.

The D-051 differences therefore show the expected timing-only changes, not a change in fixture outcomes.

#### **Existing container evidence**

**REASONED — inspected, not rerun:** `evidence/container-tests-20261130T163006Z`.

- All 51 entries in `SHA256SUMS` matched.
- All 157 source hashes listed in the summary matched the bundled source.
- The summary reports 664 passed and three skipped tests.
- It identifies Python 3.11.18 and the pinned image guard.

**REASONED — inspected, not rerun:** `evidence/controls-20261130T152831Z`.

- 16 control records report PASS.
- The interpreter metadata records Python 3.11.18 and `PINNED`.
- All 16 records identify the controls as AI-written under DEV-005.
- Mask-using records carry their DEV-001 label.
- The recorded source hashes and control-log hashes match.

These are consistent and internally verifiable developer execution records. They do not establish that I independently executed the controls in the pinned environment.

#### **R4-01 — environment verification limitation**

LIMITATION

**Finding ID:** R4-01\
**Classification:** LIMITATION\
**Status:** REPEAT — the same pinned-environment limitation was documented in the earlier re-audits #6–#8.\
**Method:** RAN locally; REASONED from existing pinned-container records.\
**Confidence:** High.

**File and line:**

- `docs/AUDIT-BRIEF-10.md:144–153`
- The brief also quotes the pack requirement at `docs/AUDIT-BRIEF-10.md:55`, referring to `[02] L555(5)`.

**Relevant pack requirement:**

> “Independently re-audit the implementation, parser/assembler, Python 3.11 behavior and all mandatory fixture results.”

The brief also instructs that Docker-backed controls and container tests require the pinned image and that an unavailable execution must be reported as a limitation.

**Concrete failure scenario:**

A Python 3.13 execution can pass while the same code behaves differently under Python 3.11.18, or while a Docker-dependent simulation path fails inside the pinned container. Since I could not execute those paths in that environment, this audit cannot independently exclude those possibilities.

**What I actually did:**

- **RAN:** Available local tests using Python 3.13.5.
- **RAN:** D-051 and historical counterexample suites where Docker was not required.
- **REASONED:** Inspected the existing Python 3.11.18 pinned execution records and their hashes.
- **NOT RAN:** A fresh Python 3.11.18 pinned-container controls execution, Docker-backed simulation, or an F18 rerun.

Docker was unavailable in the audit runtime, and Python 3.11.18 was not installed there. Several tests consequently skipped their Docker-dependent cases.

This is an environment-verification limitation, not evidence of a newly discovered implementation defect.

### **R5 — Authorship, provenance and deviation labels**

PASS

**RAN:** I checked the inventory and evidence hashes.\
**REASONED:** I inspected the authorship and deviation statements in the documentation and evidence records.

Results:

| Requirement                                                       | Result |
| ----------------------------------------------------------------- | ------ |
| DEV-005 label on all control records                              | PASS   |
| DEV-005 file inventory complete                                   | PASS   |
| DEV-001 labels on mask-using records                              | PASS   |
| DEV-004 label on every v1.3.6 result record                       | PASS   |
| No current claim that controls are independently or human-written | PASS   |
| No claim that development records constitute F18 evidence         | PASS   |
| D-051 derived from operator summary disclosed                     | PASS   |

The DEV-005 inventory contains 33 files, matching the 33 inventoried control artifacts. Their hashes match.

The v1.3.6 results contain the required DEV-004 gate label on every record. The v1.3.7 records explicitly identify the development-run and acceptance context. The evidence does not misrepresent these development executions as F18 acceptance.

One historical wording issue deserves mention: `docs/owner-records/owner-signoff-pack-rev95.md` contains older human-written wording for controls. However, D-039 in `docs/ambiguities.md:2334–2347` supersedes the relevant rows for control artifacts, and DEV-005 expressly discloses the AI-written status. I therefore do not classify that superseded wording as a new current PACK defect.

The pending owner-review status for A-065, A-066 and A-067 is also disclosed in the ambiguity records.

## **4. Standing limitations — not newly raised findings**

The brief expressly identifies several existing constraints that should not be silently presented as satisfied. I have not reclassified these as new defects because their status is already documented:

- **L271:** remains unmet.
- **L555(5):** the human independent re-audit requirement remains unsatisfied.
- **DEV-004:** the v1.3.6 gate has documented evidentiary gaps.
- **SELF_REPORTED / D019:** relevant claims remain self-reported rather than independently established.
- **D016:** wall-clock timing residuals remain.
- **P17 / OS-3:** remains `NOT_IMPLEMENTED`.
- The original single-fixture-shape criterion remains unmet by design under D013/D019.
- The re-audit #9 report was not preserved; B1–B3 were supplied through the operator summary.
- D-053's 140-minute idle-timeout issue remains a documented constraint.

These are not new discoveries from audit #10. In particular, neither the local tests nor the developer's pinned execution records satisfy the outstanding human-audit or F18 requirements.

## **5. Substitute-artifact disclosure**

**No auditor-constructed substitute artifact was used for any finding.**

I did not create a substitute implementation, fixture, simulator, execution log or control result and then use it to establish a finding.

The executed tests use the fixtures and mocks contained in the bundle's own test suites. Those are developer-authored test artifacts, not independent substitute artifacts constructed by me.

## **6. Findings summary**

| Classification | Count |
| -------------- | ----- |
| BLOCKER        | 0     |
| MAJOR          | 0     |
| MINOR          | 0     |
| LIMITATION     | 1     |
| PACK           | 0     |

R1, R2, R3 and R5 passed the inspected requirements. R4 has one repeated environment-verification limitation. No new implementation blocker, major defect, minor defect or pack defect was identified.

Under the D-052 stopping rule in the brief, an audit with no BLOCKER, MAJOR or MINOR finding meets the AI-audit clearance condition. That clearance must not be confused with completion of the outstanding human audit, L555(5), L271 or F18 acceptance requirements.

**VERDICT: CLEARED**