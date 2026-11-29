OpenVEF implementation re-audit #8 report
Auditor model and version: OpenAI GPT-6.2
Operator: Krishika
Implementation author: Claude (Anthropic), via Claude Code
Date (UTC): 2026-11-29
Not a Claude model, not the implementation author: Yes
Audit classification: Independent-of-author, AI-assisted implementation re-audit (DEV-002)
1. Bundle identity and integrity
Bundle SHA-256 — independently computedda344d31ad555aeb93f9c343669b107c7f375e9d6598227b8ef0989184748e47
  Copy SHA-256
Manifest entries verified657/657

Manifest verification failures0


MANIFEST.sha256 verified: Yes


The archive was extracted and every manifest entry was checked using sha256sum -c MANIFEST.sha256. The command exited successfully.

docs/AUDIT-BRIEF-8.md was read, including the unchanged D-044 stopping rule, D-046 remediation scope and required severity definitions. The stopping rule will not influence the grading of individual findings.
Audit environment
Component	Availability
Python 3.13.5	Available
Required Python 3.11	Not available in the inspected runtime
Docker	Not available
Git executable	Available
Original repository history	Not included in bundle
SHA-256 and ZIP utilities	Available and executed
Python unittest	Available and executed
Pinned Docker image	Not executed
LLM/provider API calls	None

The local tests are independent off-image checks, not formal F18 evidence. Historical negative-test logs and container evidence must be distinguished from tests executed during this audit.
2. Summary
NOT CLEARED

Implementation re-audit #8
BLOCKER3

MAJOR0

MINOR1

LIMITATION22



Principal blockers: F2 counterfactual coverage, F12 conversion attribution and F17 cross-stream adjudication.

Area	Verdict	Blocker	Major	Minor	Limitation	Method
R1 — Previous findings	FINDINGS	1	0	0	1	Ran / read
R2 — Negative tests	FINDINGS	0	0	1	2	Ran / read container logs
R3 — Control-breaking attempts	FINDINGS	2	0	0	1	Ran / read
R4 — Regression	FINDINGS	0	0	0	16	Ran / read container logs
R5 — Labelling	FINDINGS	0	0	0	2	Ran / read
Total	FINDINGS	3	0	1	22	

Cross-references to the same defect are not counted as additional findings.
2.1 Principal verification results
Verification	Result
ZIP integrity	657/657 manifest entries verified
Manifest completeness	Every archive file except the manifest itself listed
Re-audit #7 regression suite	27 passed, 2 skipped
Re-audit #6 regression suite	22 passed
Complete local test discovery	435 passed, 141 skipped
Local test failures	0
D-046 v1.3.6 critical-field differences	0
D-046 v1.3.7 critical-field differences	0
Container-test source hashes	153/153 verified
Latest fixture-run source hashes	87/87 per pack verified
Controls-run source hashes	87/87 verified
DEV-005 inventory	33/33 verified
New control-breaking counterexamples	3 established at predicate level
Independent Docker execution	Not performed

Local test execution
435 passed

576 discovered




 75.52% passed
141 skipped

D-046 contains meaningful corrections. In particular, the shared comparison fix and the F15 exact ledger-key assertions withstand the new checks performed here.

However, passing the supplied regression suite does not establish that the controls reject all relevant counterexamples. Three independently constructed cases expose remaining weaknesses.

These findings concern what the adjudication procedures can accept. They do not assert that the current bundled drivers or checkers were substituted, that their recorded executions were fabricated, or that a sandbox escape occurred.

3. Findings
R1-01 [BLOCKER] F12 accepts an unrelated conversion error with an identical exception message
File and line:
- runner/run_controls.py:944–975 — expected_conversion_message, x_conversion_error
- runner/run_controls.py:977–1011 — run_f12
- docs/ambiguities.md:2808–2818 — rewritten A-065 item 4
Pack text (exact):

02_OpenVEF_Experimental_Protocol_v1.3.6.md, L521:
Driver converts X output to integer on mutant

Expected:
Driver/simulator error, not detection; truncated trace excluded from T_i

Check or input:

D-046 now checks the exception phase, class, error row, sampled port value and exact exception message. This eliminates the previous broad correlation-based counterexamples.

However, two different conversion operations can produce identical exception messages.

Consider an error row containing:
outputs_after_edge = {    "almost_full": "X",    "other": "X"}



The intended operation is:
int(outputs_after_edge["almost_full"], 2)



An unrelated operation is:
int(outputs_after_edge["other"], 2)



Both produce:
ValueError:
invalid literal for int() with base 2: 'X'


For the independent test, I generated the genuine Python exception message using int("X", 2), constructed the corresponding runtime event and passed it through the actual F12 adjudication procedure with simulated pair records.

The event contained:
{    "kind": "driver_runtime",    "phase": "step",    "exception_class": "ValueError",    "cycle": 1,    "exception_message":        "invalid literal for int() with base 2: 'X'"}



Expected: A control claiming that the conversion error is attributable to almost_full must distinguish conversion of that sampled value from an unrelated operation yielding the same exception.

Actual:
F12 unrelated identical conversion message PASS


The genuine x_conversion_error() predicate marked the error attributable. The actual run_f12() procedure returned PASS.

Ran or reasoned: Ran the Python exception generation and control adjudication against constructed records. Reasoned about the corresponding alternative driver operation. No Docker-backed alternative-driver execution was performed.

Confidence: High in the predicate-level finding.
Why this is not merely the previously disclosed SELF_REPORTED residual
A-065 explicitly acknowledges that an artifact could deliberately raise the expected message.

The new case does not require manipulating the worker protocol, replacing the runtime reporter, fabricating exception arguments or forging an exception message. Ordinary Python operations can naturally generate indistinguishable exceptions.

The evaluator verifies the message's content, but not its causal origin.

The following propositions are different:
Proposition	Established by D-046?
The specified port contains X at the error row	Yes
A ValueError was reported during step	Yes, subject to the worker trust boundary
Its message matches conversion of that value	Yes
The conversion actually used the specified port	No

The existing disclosure addresses deliberate self-report forgery. The counterexample additionally shows that a genuine message is insufficient to establish the claimed port attribution.

Required remediation: Validate the F12 stimulus and attribution separately. Use an evaluator-defined counterfactual or independently justified source-level restriction to establish dependency on the designated output. Do not elevate message equivalence alone into proof of the originating operation.

R2-01 [MINOR] The F12 runtime-event regression test does not exercise the simulator runtime-event path it claims to test
File and line:
- tests/test_reaudit7_counterexamples.py:366–375
- sandbox/harness.py:128–147
- sandbox/sim_cocotb.py:201–205
Pack text (exact):

Protocol L521:
Driver/simulator error, not detection; truncated trace excluded from T_i

Audit brief §2, R2 additionally requires checking whether each negative test checks enough.

Check or input:

Inspect:
test_exception_message_reaches_the_runtime_event_path



The test invokes:
sandbox.run_harness({    "task": "replay_steps",    ...})



It checks:
r.result["raised"]r.result["message"]r.result["values"]



Those values are returned directly by task_replay_steps().

The test never invokes the simulator task and never inspects the driver_runtime event constructed by sim_cocotb.py.

Expected: A regression test claiming coverage of the simulator runtime-event path should establish that the exception message survives that path and is present in the event consumed by F12.

Actual: The test covers worker-to-replay-harness message propagation, not the separate worker-to-simulator-event propagation.

Deleting the new exception_message assignment in sim_cocotb.py would not, by itself, cause this particular test to fail.

Ran or reasoned: Read the test and both implementation paths. The test was skipped locally because Docker was unavailable; the bundled container-test record reports it passed.

Confidence: High.

Required remediation: Retain the replay test, but rename it accurately and add a simulation-backed regression that asserts the actual driver_runtime.exception_message, error row, classification and exclusion from T_i.

R3-01 [BLOCKER] F2 accepts a selectively reactive driver that follows an open-loop schedule at untested rows
File and line:
- runner/run_controls.py:598–632 — f2_counterfactual
- runner/run_controls.py:639–689 — run_f2
- src/openvef/alignment.py:89–110 — check_echo
- docs/ambiguities.md:2791–2802 — A-065 item 1
- A-066 item 4
Pack text (exact):

Protocol L511:
Driver echoes a registered output into next-cycle input

Protocol L223:
F2/F10 must prove the actual ordering before any research run.

Check or input:

D-046 replays the first, middle and last qualifying decision rows.

The selection is deterministic:
picks = sorted({    checked[0],    checked[len(checked) // 2],    checked[-1]})[:F2_COUNTERFACTUAL_ROWS]



Using the eight-row synthetic trace construction from the bundled regression suite, I supplied a new driver that reads the output only at the selected replay indices.
class Driver:    def step(self, cycle_index, outputs_after_edge):        if cycle_index in (0, 3, 5):            return {                "wr_en": outputs_after_edge["empty"]            }        return {            "wr_en": str((cycle_index + 1) % 2)        }



The six decision rows have alternating sampled outputs. The open-loop schedule matches the original trace at the three unselected decisions.

The driver responds correctly to the counterfactual only at the selected indices.
Constructed F2 counterexample
Six driver decisions; only three receive a counterfactual challenge.Cycle0
Echo


Cycle1
Fixed


Cycle2
Fixed


Cycle3
Echo


Cycle4
Fixed


Cycle5
Echo



 Tested dependency Open-loop, untested

Actual control result

False PASS


Expected: F2 should reject a driver that does not echo the registered output throughout the decision sequence it claims to validate.

Actual:
F2 selective echo PASS


The actual run_f2() procedure returned PASS, with the replay harness replaced by a test-local executor of the supplied driver source.

The new source differs from re-audit #7's entirely open-loop driver: it is selectively output-dependent precisely where the counterfactual is applied.

Ran or reasoned: Ran the actual control and counterfactual predicates using a synthetic simulator trace and executable test-local driver. Did not execute the replacement driver in the pinned Docker simulator.

Confidence: High.
Implication for the bundled F2 evidence
The recorded F2 result contains:
Target	Echo decisions checked for equality	Counterfactual decisions
RTL	32	3
Null	32	3

The counterfactual rows were 1, 17 and 32 in both runs.

Equality was checked over all 32 decisions, but causal dependency was challenged at only three. The remaining 29 decisions per target were not individually challenged.
Additional weakness in the determinism assumption
A-065 states that a nondeterministic driver fails reproduction of earlier decisions.

That is not universally true. A nondeterministic driver can reproduce the finite observed sequence by coincidence. Moreover, the reproduction check compares the echoed input field rather than all returned input fields.

The existing implementation therefore establishes sampled dependency under an assumed reproducible execution, not complete decision-sequence determinism.

Required remediation:
- Challenge every eligible F2 decision row, not just three predictable rows.
- Include an unmodified baseline replay.
- Compare the complete earlier decision vectors.
- Treat reproducibility failure as a non-PASS outcome.
- Record precisely the scope of any remaining determinism assumption.
The fixed F2 control is small enough that exhaustive checking of its recorded binary echo decisions is practical.

R3-02 [BLOCKER] F17 converts actual checker failures into NOT_EXERCISED and permits an overall PASS
File and line:
- runner/run_controls.py:1107–1154 — _stream_expectation
- runner/run_controls.py:1243–1267 — cross-stream role aggregation
- src/openvef/panel.py:180–201 — evaluate_checker
- docs/ambiguities.md — A-066 item 2 and A-062
Pack text (exact):

Protocol L526:
always-PASS: compatible with zero sensitivity

Also:
Mutant-trace errors/disagreements count as PANEL_ERROR_EVENT, not detection, but do not change the benign-trace compatibility partition.

Protocol L526 additionally requires:
PANEL_ERROR, PANEL_FALSE_ALARM and PANEL_COMPATIBLE partition proportions sum to V_cd within each stream/design/arm.

Check or input:

The new F17 implementation correctly distinguishes unavailable sensitivity from zero sensitivity. However, it combines separate assertions into one eligibility condition:
if name == "always_pass":    if b == 0 or not exposed:        return NOT_EXERCISED, ...



This returns before checking benign compatibility or mutant error events.

I constructed two streams and used the genuine panel.evaluate_checker() implementation to evaluate the checker outcomes.
Property	REACTIVE_RANDOM	DIRECTED
Benign traces	2	2
Exposed mutant cases	0	1
Raw-only cases	1	1
Always-PASS benign verdicts	ERROR, ERROR	PASS, PASS
Always-PASS mutant verdicts	ERROR, ERROR	PASS, PASS
Benign partition	PANEL_ERROR	PANEL_COMPATIBLE
Sensitivity	NA	0

The other six checker roles were provided with outcomes satisfying their respective predicates.

I then executed the actual run_f17() procedure, supplying synthetic admitted corpora and the real evaluator calculations.

Expected: The random stream cannot establish zero sensitivity because it lacks exposed cases. Nevertheless, its benign compatibility has been exercised and has failed. The actual mutant crashes have also been observed.

The overall control should not pass.

Actual:
F17 entire control PASS


The always-PASS role was classified as:
{    "REACTIVE_RANDOM": "NOT_EXERCISED",    "DIRECTED": "PASS"}



The random-stream record nevertheless contained:
{    "partition": "PANEL_ERROR",    "benign_events": {        "crash_or_schema_error": 2,        "nondeterminism": 0,        "false_alarm": 0    },    "mutant_events": {        "PANEL_ERROR_EVENT": 1    },    "sensitivity": None}



F17 false-PASS path
REACTIVE_RANDOM
No exposed cases
2 benign trace errors

1 mutant error event

Compatibility: PANEL_ERROR
Sensitivity: NANOT_EXERCISED


DIRECTED
Exposed cases available
Benign traces PASS

Mutant traces PASS

Compatibility: PANEL_COMPATIBLE
Sensitivity: 0PASS



A-062 / A-066 aggregation
Overall F17: 
False PASS



Ran or reasoned: Ran the genuine panel evaluator and actual F17 aggregation using constructed corpus data and checker outcomes. No Docker simulation was performed.

Confidence: High.
Related affected roles
I repeated the eligibility check independently for three roles with actual benign errors.
Role	Actual partition	Returned role outcome
Reference	PANEL_ERROR	NOT_EXERCISED
Always-PASS	PANEL_ERROR	NOT_EXERCISED
Stricter-than-mask	PANEL_ERROR	NOT_EXERCISED

The reference and stricter-than-mask predicates contain analogous early-return conditions.

This is not simply a disagreement about the A-062 union interpretation. Even if a union across streams is permitted, observed failures cannot correctly be transformed into unexercised properties.

Required remediation: Separate each role into independently adjudicated obligations:
- Benign compatibility.
- Availability and performance on exposed cases.
- Availability and performance on raw-only cases.
- Consistency of evaluated mutant verdicts.
- Absence or presence of the required error and anomaly events.
Use NOT_EXERCISED only for the particular obligation that genuinely lacked a qualifying observation. A demonstrated failure must take precedence over unavailable evidence.

4. Re-audit #7 findings — R1
The following rulings distinguish successful rejection of the original counterexample from complete resolution of its underlying defect.
Re-audit #7 finding	Ruling	Reason
R1-01 — F12 attribution	PARTLY	Wrong-message and wrong-row cases now fail, but an unrelated operation with an identical genuine message can pass.
R1-02 — F13 probe syntax	RESOLVED	Empty and malformed exception-name suffixes are rejected. The disclosed self-report limitation remains.
R2-01 — Insufficient regression assertions	RESOLVED	The exit-status check now drives main() and the mutant-only disagreement check uses the real panel evaluator.
R3-01 — F2 open-loop driver	PARTLY	The original entirely open-loop case fails. A selectively reactive driver passes.
R3-02 — F3 comparison ordering	RESOLVED	Masked divergence on the same row as the first next-input divergence now causes the required design halt.
R3-03 — F15 incorrect ledger classes	RESOLVED	Exact key, classification and NP-subtype assertions reject the previous permutations and new cardinality mutations.
R3-04 — F17 incorrect role acceptance	PARTLY	Original crashing-checker cases fail, but actual failures can be hidden by cross-stream NOT_EXERCISED eligibility.

Resolved4 / 7

Partly resolved3 / 7

Entirely open0 / 7


4.1 Shared compare_runs correction
This is one of the strongest D-046 fixes.

I constructed additional traces using the actual mask-based comparison path, rather than merely the observed_outputs convenience argument.

The first next-input divergence occurred at row 1.
Test	Masked divergence	Expected	Actual
C8-CMP-01	Row 0, before input divergence	Design halt	Design halt
C8-CMP-02	Row 1, at input divergence	Design halt	Design halt
C8-CMP-03	Row 2, after input divergence	No same-input halt	No failure

Output-first comparison boundary
 Same-input masked divergence Subsequent divergence
The output at row 1 is correctly judged before recording row 1's different next-input decision.
The relevant implementation at src/openvef/simulation.py:113–145 now evaluates same_inputs_so_far before updating next_div.

The subsequent call to paired_run_failure() preserves the earlier-next-input-divergence nondeterminism classification.

Method: Ran all three fresh boundary cases; also ran the bundled comparison regression tests.

Verdict: Correct for the tested boundary cases. No new finding against this correction.
4.2 Judgment of A-065 — rewritten
Item	Judgment
1 — F2 echo dependency	Insufficient. Predictable three-row sampling admits the new counterexample.
2 — F9 completed classifications	Supported for the tested completed-pair adjudication cases.
3 — F11 expected trace length	Supported by the cap and reset-row accounting.
4 — F12 attribution	Insufficient as causal attribution. Exact message equality is not proof of the originating conversion.
5 — F13 probes	Acceptable only within the expressly disclosed self-report trust model.
6 — F17 nondeterminism	The distinction between verdict disagreement and crash/schema error remains appropriate.

A-065's rewritten items 1 and 4 improve the original predicates but do not fully establish their claimed behaviours.
4.3 Judgment of A-066
Item	Judgment
1 — Separate F15 expected-key table	ACCEPTABLE
2 — F17 per-stream role eligibility	NOT ACCEPTABLE AS IMPLEMENTED
3 — F13 exception-class-name syntax	ACCEPTABLE
4 — Three deterministic F2 replay rows	NOT ACCEPTABLE AS SUFFICIENT COVERAGE

Separating f15_ledger_keys.py from the previously approved F15 case table is appropriate. It preserves the existing approval boundary without presenting Claude's new expected-key table as owner-approved.

A-066 remains owner-review pending. This audit does not constitute owner approval.
4.4 Artifact isolation of replay_steps
I reviewed the new task and its relevant execution boundary.
Boundary	Assessment	Method
Fresh artifact process per request	Present	Read
Driver factory and signature checks	Existing construct() path reused	Read
Simulator handle exposure	No simulator started by replay task	Read
Driver inputs	Seed, cycle index and supplied output dictionaries	Read
Returned values	Decoded plain data	Read
EDA container access	Replay excluded by Yosys-only EDA allow-list	Read
Artifact container limits	Existing launcher path retained	Read
Live seccomp and resource enforcement	Not independently verified	Read container logs only

The new task at sandbox/harness.py:128–147 uses ArtifactProcess() and calls the existing worker step operation. It does not execute artifact source directly in the evaluator's interpreter.

The launcher at src/openvef/sandbox.py:280–289 restricts EDA execution to the Yosys task. Replay remains on the artifact execution path.

I found no source-level widening of the artifact's authority attributable to replay_steps.

The replay task does deliver evaluator-selected output sequences that need not correspond to a physically executed simulator trajectory. That is necessary for its counterfactual purpose and does not by itself expose private evaluator state.

Limitation: I could not independently establish live isolation under the pinned image.
4.5 Exception-message extraction safety
The new extraction in sandbox/artifact_worker.py:267–281 uses the base exception argument descriptor, exact tuple/string checks and string slicing.

It does not ordinarily invoke:
- An artifact-defined exception __str__.
- An overridden exception args property.
- An arbitrary string-conversion method on an exception argument.
The receiving message_token() in sandbox/artifact_proc.py:54–58 accepts only printable ASCII strings of at most 200 characters.

This is a reasonable ordinary-execution design.

It does not eliminate the established D-019 residual: artifact code can deliberately tamper with its own interpreter and reporting state. That residual remains disclosed.

Method: Source review. No independent Docker-backed malicious-exception campaign was executed.

5. Negative tests — R2
5.1 Local execution
Commands executed:
python -I -m unittest discover \
  -s tests \
  -p 'test_reaudit7_counterexamples.py' -v


Result:
Ran 29 tests

OK (skipped=2)


python -I -m unittest discover \
  -s tests \
  -p 'test_reaudit6_counterexamples.py' -v


Result:
Ran 22 tests

OK


Complete test discovery:
python -I -m unittest discover -s tests


Result:
Ran 576 tests in 19.733s

OK (skipped=141)


These commands used Python 3.13.5, not the prescribed pinned CPython 3.11 environment.
5.2 Old-code failure verification
I inspected both files under evidence/D046-negative-tests/, including the assertion failure listings and the old-code exit-status tracebacks.
Historical execution	Bundled result
Regression suite against #7 code	29 tests; 19 assertion failures; 2 skipped
R201 class against #6 code	2 test methods; 3 failing subtest assertions
Missing-name errors	None identified
Docker-backed old-code tests	Skipped

The 19 failure count includes individual subtest failures. It does not represent 19 independently failing test methods.
5.3 Assessment by test class
Test class	Old-code behavioural result	Current local result	Assessment
R302CompareRunsTests	Same-row divergence incorrectly accepted	PASS	Valid regression
R101F12Tests	Wrong port, row or message accepted	PASS	Valid original regressions; identical-message ambiguity remains
R303F15Tests	Incorrect key-class/subtype assignments accepted	PASS	Valid regression
R304F17Tests	Incorrect checker roles accepted	PASS	Valid original regressions; cross-stream failure masking untested
R301F2Tests	Open-loop matching schedule accepted	PASS	Valid original regression; selective dependency untested
R102F13Tests	Malformed probe suffixes accepted	PASS	Valid regression
R201ExitStatusThroughMain	#6 returned exit 0 for non-PASS controls	PASS	Valid integration-level correction
HarnessSideTests	Not executable on the old implementation	SKIPPED	Container logs report PASS; actual simulator-event coverage remains insufficient

The inspected old-code logs support the intended behavioural reasons for the original failures.

Important qualification: I did not independently run the historical executable #6 or #7 source. Those original source trees are not supplied. The historical results are author-generated records, not fresh independent execution.
5.4 Four modified existing tests
Modification	Assessment
F12 test supplies matching exception message	Necessary for the changed interface
F17 test supplies exercised stream contents	Necessary for the new eligibility distinction
C01 F2 counterfactual held satisfied	Acceptable for isolation of the older alignment assertions
C05 F12 test supplies exception message	Necessary for the updated attribution predicate

I found no unjustified weakening of the particular historical assertions in these modifications.

However, holding the F2 counterfactual satisfied in the older tests makes the completeness of the new R301 tests especially important. The selective-dependency counterexample demonstrates a remaining gap in that newer suite.

6. Control-breaking attempts — R3
I assessed all 16 mandatory feasibility controls. The attempts below are in addition to execution of the existing regression suites.

Where the simulator, solver or checker execution was replaced by constructed observations, the result establishes a property of the control predicate, not an independent production simulation.
Control	Fresh attempt	Actual result	Method
F1	Identical traces with a changed non-exempt run-record field	FAIL	Ran
F2	Driver echoes only at the three replayed indices	False PASS	Ran
F3	Masked divergence before, at and after first input divergence	Correct outcomes	Ran
F4	Empty set of applicable replay outcomes	FAIL	Ran predicate
F5	Bounded equivalence with invalid paired-input scheduling	FAIL	Ran
F6	Intended correct checker misses an exposed case	FAIL	Ran classifier and control
F7	Masked rather than raw-only divergence	ROLE_NOT_SATISFIED	Ran
F8	FAIL occurs only in an invalid null-checker trial	NOT_OBSERVED	Ran
F9	Seeded pair has valid timing but checker error	FAIL	Ran
F10	Same-row coincident output and schedule difference	PASS	Ran comparison and control
F11	Final cap row contains a scheduled next vector	FAIL	Ran
F12	Genuine unrelated conversion produces identical message	False PASS	Ran
F13	Well-formed fabricated exception class name	PASS	Ran; disclosed residual
F14	Stable export digest but changed interface width	FAIL	Ran
F15	Duplicate, missing and unexpected ledger keys	All rejected	Ran
F17	Always-PASS crashes in stream without exposure	False PASS	Ran

6.1 F10 causal-dependency qualification
The fresh F10 construction produced:
first_raw_row:        2
first_masked_row:     2
first_next_input_row: 2
next_input_before_raw: False
integrity_failure: False


The control returned PASS.

This is consistent with the required output-first rule. However, the predicate does not independently establish that the different next-input decision was caused by the sampled full value rather than an unrelated coincident decision.

A same-row coincidence is sufficient for the pair-classification rule, but not necessarily sufficient for stronger causal claims about the driver.

I did not independently demonstrate a legal production FIFO execution with the F10 stimulus dependency absent. Therefore, I do not count this constructed trace alone as a fourth BLOCKER. It remains a specific target for the independent Docker-backed mutation campaign.
6.2 F13 residual qualification
The diagnostic:
file_write:trace.json=denied:MadeUp


is accepted by the exception-name syntax predicate.

This confirms that A-066 item 3 validates lexical form, not whether the reported exception genuinely occurred.

The author expressly discloses that the probe report is self-reported. I do not count this already disclosed effect as a new implementation finding.

The actual resistance claim continues to depend on the evaluator-side checks and real isolation boundary.
6.3 F15 exact ledger validation
The new src/openvef/f15_ledger_keys.py table covers the scheduled ledger's exact key-to-class and key-to-NP-subtype associations.

In addition to the historical rotation and subtype-swap tests, I constructed:
Ledger mutation	Expected	Actual
Duplicate an existing key	Reject	Rejected
Remove an expected key	Reject	Rejected
Insert an unknown mutant key	Reject	Rejected

The new table is not derived from metrics.build_ledger() at runtime. It therefore supplies an independent known-answer comparison within the AI-authored control.

The recorded current F15 case-table digest is:
055dc60e3584bbd8ff1a11611c6b3b49b89ce089fcb1eaecaf3015d6404bdff1


I independently hashed src/openvef/f15.py and confirmed that it matches the current reference in the D-009 reading-approval record.

The new expected-key module is expressly outside that approval.
6.4 Recorded F17 corpus
The recorded feasibility corpus itself is not the degenerate corpus constructed for the new counterexample.
Recorded stream	Benign traces	Exposed	Raw-only	Not divergent	Excluded
REACTIVE_RANDOM	40	60	20	20	0
DIRECTED	4	5	2	2	1

Both recorded streams contain exposed and raw-only cases. Thus, the specific empty-exposure eligibility defect is not evidence that the bundled corpus actually followed the failing branch.

It is nevertheless a BLOCKER because the same control procedure permits an overall PASS when a required behaviour demonstrably fails in another admissible corpus.
6.5 Can every control fail?
The tests and source inspection establish non-PASS paths for all mandatory controls at predicate level. I found no wholly unconditional PASS procedure.

That is insufficient for clearance: F2, F12 and F17 still admit relevant false-PASS paths.

The remaining controls should not be described as exhaustively mutation-tested. Their fresh checks were bounded by the available runtime.

7. Regression of prior findings and limitations — R4
7.1 Independent D-046 fixture-diff recomputation
Executed:
python tools/diff_runs.py \
  evidence/run-20261129T130342Z/results.jsonl \
  evidence/run-20261129T145215Z/results.jsonl


python tools/diff_runs.py \
  evidence/run-v137-20261129T130149Z/results.jsonl \
  evidence/run-v137-20261129T145020Z/results.jsonl


v1.3.6 critical differences0
144 fixtures compared


v1.3.7 critical differences0
144 fixtures compared



Comparison	v1.3.6	v1.3.7
Fixtures in old run	144	144
Fixtures in new run	144	144
Missing/new fixture IDs	0	0
Fixture order unchanged	Yes	Yes
Byte-identical rows	135	135
Rows with differences	9	9
Changed field paths	5	5
Changed fixture/field pairs	45	45
Critical differences	0	0

The only differences are:
simulator.l334.median_s
simulator.l334.t_timeout_s
simulator.l334.wall_times_s[0]
simulator.l334.wall_times_s[1]
simulator.l334.wall_times_s[2]


No status, category, actual or expected field changed.

Method: Independently ran both comparisons.
7.2 Shared comparison path and F18 runtime fixtures
The production response path at src/openvef/simulator_stages.py:122 calls:
simulate_pair(    driver_source,    rtl,    null,    SEED,    lambda a, b: compare_runs(a, b, mask=ctx["mask"]),    timeout_s=timeout["t_timeout_s"])



This confirms that the F3 correction is not confined to the control implementation; the runtime response path uses the shared function.

The bundled results identify nine simulator-backed fixtures per pack:
Fixture IDs
M07, M31, M32, M33, M57
P01, P14, P21, P42

All nine retain their previous critical outcomes and null-trace record fields.

The evidence supports no observed regression in these fixture records. It does not establish that every possible runtime comparison input remains correct, nor does it substitute for independent execution of the fixtures.
7.3 Bundled fixture outcomes
Post-D-046 fixture records
v1.3.6

127/144 PASS




127 PASS · 17 NOT_IMPLEMENTED · 0 FAIL · 0 ERROR
v1.3.7

143/144 PASS




143 PASS · 1 NOT_IMPLEMENTED · 0 FAIL · 0 ERROR

These are bundled development records, not a declaration that F18 has passed.
7.4 Evidence integrity checks
Evidence	Verification result
Latest v1.3.6 results digest	Match
Latest v1.3.7 results digest	Match
Earlier v1.3.6 results digest	Match
Earlier v1.3.7 results digest	Match
Latest v1.3.6 source digests	87/87
Latest v1.3.7 source digests	87/87
Controls source digests	87/87
Controls results digest	Match
Container-test source digests	153/153
Container-test SHA256SUMS	Verified
v1.3.6 baseline manifest, available files	Verified
v1.3.7 baseline manifest, available files	Verified

The earlier two fixture runs each reference six source files whose bytes differ from the current bundle. Those differences concern the D-046-modified source files.

This is consistent with the brief's description of the earlier runs as historical comparison inputs. Their results integrity is verified; their original executable source trees are not present.

I do not classify these expected historical source differences as an evidence-integrity failure.
7.5 Container-test evidence
The bundled container-test summary reports:
Recorded passed573

Recorded skipped3

Docker commands235


The pinned image reported is:
sha256:565e55470476be93f0b6b6ea6ec88776b0332598c77a9a3fba0aa305c2971c3f


Both new HarnessSideTests are recorded as passed.

I verified the evidence hashes and inspected the summary, command configuration and relevant test-result records.

Method: Read container logs.

The tests remain the implementation author's tests, executed on the author's development host. Digest verification establishes byte integrity, not independent test authorship or independent reproduction.
7.6 Regression of re-audit #6 findings
All 22 tests in test_reaudit6_counterexamples.py passed locally.
Historical finding	Re-audit #8 assessment
C-01 — F2 degenerate echo/alignment	Original cases remain rejected; stronger selective-dependency defect remains
C-02 — Invalid F4 replay	No regression in tested validity assertions
C-03 — F9 incomplete/error classification	No regression identified
C-04 — F11 insufficient cap trace	No regression identified
C-05 — F12 unrelated driver error	Original cases remain rejected; identical-message attribution defect remains
C-06 — F15 ledger keys	Additional exact-class and subtype validation works
C-07 — F17 incorrect nondeterminism attribution	Original cases remain rejected; cross-stream role eligibility remains defective
C-08 — F13 no-op checker	Missing probe reports remain rejected
S1-01 — Sampled X/Z adapter domain	Targeted regression passed
S1-02 — DEV-004 label	Verified
S2-01 — Exit status	Targeted tests and main() integration passed
L-01 — Exception-path DEV-001 label	Targeted test passed
L-S5-1 — Immutable image ID	Static launcher test passed

7.7 Historical implementation findings
Finding	Current assessment	Method
A1-1	No new citation-related regression established	Read / ran targeted tests
A1-1-L1	Semantic citation-support limitation remains	Read
A2-1	Independent pinned CPython verification remains unavailable	Read container logs
A3-1	Full independent Docker-backed runtime verification remains unavailable	Read container logs
A4-1	No regression identified in locally exercised serializer/domain checks	Ran
A5-1	Independent pinned-image/interpreter attestation unavailable	Read
A7-1	Independent human mask review remains unmet	Read / structural tests
A8-1	Halt-signature domain tests passed where executable	Ran
A8-2	Reserved-heading tests passed where executable	Ran
A9-1	Process/plain-data isolation boundary remains present in source	Read
A9-2	Literal runtime signature checking remains present	Read / tests

These are targeted regression assessments. They are not a comprehensive independent re-closure of every finding from audits #1–#7.
7.8 D-041 memory isolation
The new replay task does not request EDA execution.

The EDA-only path continues to restrict execution to the Yosys task, retaining the distinction between evaluator-side EDA resources and artifact-container resources.

I found no new source-level regression attributable to D-046.

Live memory limits, cgroups, process isolation and daemon enforcement were not independently exercised.
7.9 D-042 watchdog correction
The independently recomputed D-046 diffs establish no new critical-field changes.

The local test discovery included the available watchdog-related regression checks. However, the genuinely hung-driver and evaluator-side IPC-hang cases requiring the pinned environment were not independently reproduced.

No additional watchdog finding is established.
7.10 SELF_REPORTED residual
Status: OPEN — disclosed standing limitation.

The new worker message propagation and replay task do not resolve the established runtime-state reporting limitation.

The bundled documentation continues to distinguish:
- PROVEN source-level runtime properties.
- SELF_REPORTED properties not established by static proof.
- Confirmatory sensitivity analysis treating SELF_REPORTED artifacts as invalid.
- The need to report SELF_REPORTED counts per arm/design.
I found no basis for declaring the original A9-2 residual closed.
7.11 D-016 wall-clock residuals
All previous residuals remain applicable.
Residual	Re-audit #8 assessment
Hardware/kernel coverage limited to the development host	Not independently extended
TPAUSE	Not tested on appropriate hardware
UMWAIT	Not tested on appropriate hardware
RDPRU	Universal blocking not established
Native-code execution	Existing confinement residual remains
Interpreter startup clock remnants	Remain
Static paths to clock-related functionality	Runtime enforcement remains necessary
Variable process identifiers and addresses	Remain
Unseeded random generators	Remain relevant to probabilistic controls

No universal hardware-level clock or entropy-isolation guarantee is established.

8. Labelling and provenance — R5
8.1 DEV-005 authorship inventory
Inventory files verified33/33

Missing inventory files0


I compared the actual control-directory file set against docs/DEV-005-inventory.json, excluding the explicitly excluded README and slots files, and independently verified the listed digests.

All 16 recorded control outcomes contain:
AI-written (DEV-005)


The inventory and implementation documentation preserve the distinction between AI-written controls and independent human-authored controls.
8.2 DEV-001 mask-use labelling
Evidence	Labelled records
Mask-using feasibility controls	14/14
Latest v1.3.6 simulator-backed records	9/9
Latest v1.3.7 simulator-backed records	9/9
Earlier v1.3.6 simulator-backed records	9/9
Earlier v1.3.7 simulator-backed records	9/9

F14 and F15 correctly do not carry the mask-use clearance as though those procedures had consumed the mask.

The run_control() exception path retains the DEV-001 label through mask_labels(), and its targeted regression test passed.
8.3 DEV-004 historical gate disclosure
Run	DEV-004 labels
Earlier v1.3.6	144/144
Latest v1.3.6	144/144

The historical v1.3.6 gate qualification remains present.
8.4 Approval boundary of the F15 case table
The source and documentation explicitly identify f15_ledger_keys.py as outside the D-009 case-table approval.

I found no incorrect extension of that approval in the inspected materials.
8.5 Independence and gate claims
No new false independence or gate claim was identified in the inspected brief, decision records, control results and relevant implementation documentation.

This is a scoped finding, not an exhaustive audit of all historical prose and omitted commit messages.

The following remain expressly unmet or qualified:
Requirement	Status
L271 independent human mask review	Unmet
L555(5) human independent implementation audit	Unmet by this audit
DEV-001	Applicable
DEV-002	Applicable
DEV-004	Applicable
DEV-005	Applicable
F16 authorisation	Closed
F18 formal clearance	Not established


9. Pack defects noticed — PACK
New PACK findings: 0.

The three BLOCKER findings arise from control implementation and adjudication logic, not from a newly identified defect in the adopted pack.

Previously disclosed pack issues remain relevant.
Historical pack issue	Status
Original single-fixture-shape criterion	Unmet by design under D-013/D-019
P17 executable specification gap	NOT_IMPLEMENTED under OS-3
Historical v1.3.6 halt-signature defects	Disclosed under DEV-004

The original F18 criterion at Protocol L527 includes:
Every parser/repair fixture in file 36 returns its declared single outcome

The retained P17 catalog entry specifies:
Driver returns an incomplete input vector at runtime.

Its expected diagnostic remains:
DRIVER_VECTOR_INVALID|reason=MISSING_KEYS


The existing owner decisions and disclosures govern these historical issues. This audit does not modify the pack or grant new exceptions.

10. Checks performed, per area
Area	Checks completed
R1	All seven previous findings adjudicated; shared comparison boundary tested; A-065/A-066 reviewed; replay isolation and exception extraction inspected
R2	Both counterexample suites executed locally; historical failure logs inspected; four modified tests reviewed; container-backed records inspected
R3	All 16 controls challenged at available predicate level; three new false-PASS cases demonstrated
R4	Both D-046 diffs independently recomputed; full local discovery run; current evidence digests checked; historical residuals reviewed
R5	Complete control inventory checked; control authorship labels checked; recorded mask and historical gate labels checked; approval boundary verified

Reproduction summary
The critical fresh test outputs were:
F2 selective echo PASS

F12 unrelated identical conversion message PASS

F17 entire control PASS
{
    'REACTIVE_RANDOM': 'NOT_EXERCISED',
    'DIRECTED': 'PASS'
}


For the shared comparison correction:
F3 masked divergence before boundary: DESIGN_HALT
F3 masked divergence at boundary:     DESIGN_HALT
F3 masked divergence after boundary:  None


For the F15 expected-key correction:
F15 duplicate key accepted: False
F15 omitted key accepted:   False
F15 unknown key accepted:   False


The first three results are the basis of the new BLOCKER findings. The latter results support closure of the corresponding previous findings.

11. What was not checked — named limitations
The following 22 limitations account for the summary totals. Historical limitations are retained rather than silently treated as resolved.
ID	Area	LIMITATION
L-R1-1	R1	Independent execution of the new replay task and simulator exception-message path in the pinned environment was unavailable.
L-R2-1	R2	Original executable #6 and #7 source trees were unavailable; historical failures were assessed through author-generated logs.
L-R2-2	R2	Exact locked Python 3.11 dependency environment unavailable; local tests used Python 3.13.5.
L-C-1	R3	Fresh replacement-artifact mutation campaigns were not executed through pinned Docker production paths; live replay isolation and the stronger F10 causal test remain unverified.
L-S1-1	R4	Independent pinned execution of complete adapter and F18 paths unavailable.
L-S1-2	R4	Omitted proposal-pack materials and audit exports unavailable for independent comparison.
L-S3-1	R4	Live Docker memory enforcement, cgroups and EDA/artifact isolation not exercised.
L-S4-1	R4	Genuine hung-driver and evaluator-induced IPC-hang attribution not independently reproduced.
L-S5-1	R4	Real pinned-image restoration, daemon identity and live immutable-image enforcement untested.
A1-1-L1	R4	Semantic support for every adapter citation not independently guaranteed.
L-02	R4	Complete independent pinned F18 execution unavailable.
L-03	R4	Full parser/schema adversarial campaign not completed.
L-04	R4	Full simulator/checker runtime verification not completed.
L-05	R4	Comprehensive assembler and lifecycle re-audit not completed.
L-06	R4	Full freeze chronology and signed-record verification unavailable.
L-07	R4	Full mask-to-specification audit and independent human review not completed.
L-08	R4	Every historical reading and NOT_IMPLEMENTED fixture not independently re-adjudicated.
L-09	R4	Hardware, native-instruction and wall-clock test coverage remains limited.
L-10	R4	SELF_REPORTED runtime-forgery residual remains open.
L-11	R4	Exhaustive project-claims and assistance-log audit not completed.
L-L-1	R5	Inventory commit references, Git history and clean-tree claims cannot be independently verified.
L-L-2	R5	Exhaustive historical-document and commit-message authorship/claims audit not completed.

The 141 locally skipped tests are covered by the applicable execution and environment limitations above; they are not counted as 141 separate defects.

The absence of Docker does not justify downgrading a demonstrated control-predicate defect. Conversely, a synthetic trace alone does not establish an actual production sandbox failure.

12. Required remediation before implementation re-audit #9
The following remediation addresses the established findings without requiring wholesale redesign of D-046.
Priority	Required correction	Acceptance criterion
P0	F2 exhaustive recorded-row dependency checks	Selectively reactive driver fails; genuine echo driver passes
P0	F12 causal conversion attribution	Unrelated genuine identical-message error cannot establish conversion of the designated port
P0	F17 independent role-obligation checks	Actual incompatibility or checker errors cannot become NOT_EXERCISED
P1	F12 simulator-event regression	Test fails when simulator exception-message propagation is removed
P1	Determinism assumption clarification	Finite replay evidence is not represented as universal deterministic proof
P1	F10 stronger stimulus-dependency test	Causal qualification of the tested full-reactive stimulus is established or precisely bounded
P1	Regression evidence	Both D-046-equivalent pack diffs retain zero critical changes

Recommended additional negative tests
Proposed test	Required outcome
F2 echoes only first/middle/last selected rows	FAIL
F2 changes other earlier input fields during replay	Non-PASS
F12 converts another X-valued output with identical message	FAIL
F12 simulator event omits exception message	FAIL
F17 always-PASS crashes in a zero-exposure stream	FAIL
F17 reference false-alarms in a zero-exposure stream	FAIL
F17 stricter-than-mask crashes in a stream without raw-only cases	FAIL
F17 zero exposure but otherwise compatible behaviour	Sensitivity NA, not false failure or zero sensitivity

The F17 correction should specifically distinguish unavailable evidence from contradictory evidence. The F2 correction should distinguish observed equality from demonstrated dependency. The F12 correction should distinguish matching diagnostic text from causal attribution.

13. Overall statement
OpenVEF Phase 1 implementation — re-audit #8NOT CLEARED

Bundle integrity

VERIFIED

D-046 critical-field regression

0 changes

Local executable tests

435 passed

Previous findings resolved

4/7

Remaining BLOCKER findings

3

Remaining MINOR findings

1

Named limitations

22


Audited bundle SHA-256:
da344d31ad555aeb93f9c343669b107c7f375e9d6598227b8ef0989184748e47


D-046 produces substantial improvements over re-audit #7. The shared compare_runs correction is effective against the tested boundary cases. The F15 ledger correction is sound against the tested permutations and cardinality changes. Both fixture diffs retain zero critical-field differences.

Nevertheless, the following defects prevent clearance under the unchanged D-044 stopping rule:
1. F2: A driver can pass despite using an open-loop schedule at unchallenged decision rows.
2. F12: A genuine unrelated conversion error can satisfy the designated-port attribution predicate.
3. F17: Observed checker crashes can be classified as NOT_EXERCISED and hidden by cross-stream aggregation.
4. Negative-test coverage: The new exception-message test does not exercise the simulator runtime-event path its name claims to cover.
Severity was assigned according to the brief's definitions, without adjustment to accommodate the owners' stopping rule.

This AI-assisted audit does not satisfy L555(5), does not satisfy L271, does not establish that F18 has passed, does not make the controls independent, and authorises no LLM or provider calls.

FINAL VERDICT: NOT CLEARED — three BLOCKER findings, one MINOR finding and 22 disclosed LIMITATION entries remain.