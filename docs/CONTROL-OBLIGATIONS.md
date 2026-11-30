# Control obligations F1–F15, F17 (D-051)

Written by Claude (Claude Opus 5.5, via Claude Code), the author of the controls and of their procedures, at Krishika's
instruction (owner decision D-051, 30 Nov 2026). The controls are AI-written (DEV-005): what follows states what each
procedure in `runner/run_controls.py` requires, not an independent validation of it. Pack lines are the v1.3.6
Protocol (`baseline/OpenVEF_Planning_v1_3_6/02_*.md`); v1.3.7's lines are the same. The red-team of every control
against six tricks is in `evidence/D051-redteam/` (`tests/test_redteam_d051.py`).

**Provenance of B1–B3.** The re-audit #9 report (bundle `25163348…3eb2`) was not preserved. B1–B3 come from the
operator's triage summary recorded verbatim in `docs/ambiguities.md` D-051, interpreted with re-audits #6–#8
(`docs/reviews/implementation-reaudit{6,7,8}-gpt6-2026-11-29.md`). Where a blocker could be read two ways, the stricter
reading was chosen; each reading below says which.

## Rules for every control

- **Production code only.** A control calls the evaluator's own functions, bound by identity in `run_controls.py`
  (`tests/test_redteam_d051.py` `T2LocalCopyTests`: one test per control; and no function in `run_controls.py` may
  carry the name of a production function). A local copy, a re-implementation or a substitute of a production function
  is forbidden.
- **Artifacts from `design/fifo/controls/` only**, listed with SHA-256 in `docs/DEV-005-inventory.json`, through the
  production static stages (`static_file.first_failure`), the factory checks and, where the row needs it, the L247
  validity gate (`_gate`: one complete null run, two PASS verdicts on the same frozen trace). A control file that cannot
  play its role is ROLE_NOT_SATISFIED, never edited to fit (D-039).
- **No vacuous pass.** A control with no case of its role, no rows or no decisions is never PASS (`_status_of([])` is
  FAIL; F3 and F14 check this explicitly since D-051).
- **Non-PASS statuses** (FAIL, ERROR, ARTIFACT_REJECTED, ROLE_NOT_SATISFIED, NOT_OBSERVED, NOT_EXERCISED in a role,
  BLOCKED_OWNER_ARTIFACTS, NOT_WIRED) are never a pass; the runner exits 1 unless every control is PASS (S2-01).

## Per control

| Control (pack line) | Pass condition | Production code it must call | Forbidden substitutes and local copies |
|---|---|---|---|
| F1 (L510) | Three null runs of the reference driver give byte-identical traces and identical run records (A-051 exclusions only); the correct checker returns PASS twice, in separate containers, on the same frozen trace | `simulation.driver_run`, `alignment.compare_repeats`, `trace.freeze`, `runtime.checker_invocation`, `alignment.null_checker_repeat` | Another driver or checker; comparing anything but the frozen trace bytes; a single checker call |
| F2 (L511, L221, L223) | On RTL and null: L216–L221 alignment with a driver-call time for every decision; the echo holds on every decision row and is non-degenerate; an unmodified baseline replay reproduces every recorded decision as a complete vector; at every eligible decision row a counterfactual replay with the echoed output inverted gives the inverted input; **every replayed decision is a valid vector under the production validator (B1)** | `alignment.check_alignment`, `alignment.check_echo`, `simulation.driver_run`, harness `replay_steps` → `vectors.vector_reason` (the function `sim_cocotb.py` uses) | Comparing only the echoed field; replaying a subset of rows; validating vectors with `run_controls`-local code, with `stage_map.validate_vector`, or not at all; a replay result without validator verdicts |
| F3 (L512, L166, L221) | No masked divergence on the same inputs (judged before that row's decision is recorded, R3-02) and no next-input divergence before the first raw divergence; both runs complete, of equal length, with at least one driver decision | `simulation.compare_runs` (shared with the F18 runtime stages) | A comparison with the next-input state updated first; an empty or decision-free trace |
| F4 (L513, L221, L291–L299) | For every M-exposed mutant: the frozen bounded check (D-037) finds a counterexample, and its replay through the production harness is valid (no integrity failure, no next input before raw, COMPLETE) with the first masked divergence at the predicted row; UNDECIDED is ERROR | `miter` (bounded check, `replay_driver`, `replay_agrees`), `pair_runner.run_pair` | A different N or solver; agreement on the row alone |
| F5 (L514) | For every M-dontcare mutant: a complete valid pair with a raw and no masked divergence, and BOUNDED_EQUIVALENT through N | `pair_runner.run_pair`, `miter` | A mutant with a masked divergence; UNDECIDED counted as equivalence |
| F6 (L515) | For every M-exposed mutant: exposing driver + correct checker → DETECTED; + always-PASS checker → PND; non-exposing driver + correct checker → NP | `pair_runner.run_pair`, `pairs.classify` | One class for all three cases; swapping the checkers |
| F7 (L516) | For every M-dontcare mutant: a complete raw-only pair, classified ANOMALY_CHECKER_STRICTER_THAN_MASK with the stricter checker | `pair_runner.run_pair`, `pairs.classify` | A masked divergence (ROLE_NOT_SATISFIED); a detection class |
| F8 (L517) | For every M-silent mutant: a complete, byte-identical pair; every one of F8_TRIALS trials run; at least one ANOMALY_PIPELINE observation (probable only, else NOT_OBSERVED, A-060/A-061) | `pair_runner.run_pair`, `runtime.checker_invocation`, `pairs.classify` | Early stop; counting invalid trials |
| F9 (L518) | Unseeded driver gives INVALID_PAIR by next input before raw (probable only); the seeded pair is complete, valid and of a completed-pair class | `pair_runner.run_pair` | Any error, timeout or invalid class for the seeded pair |
| F10 (L519, L221) | For every M-full mutant: the same-row tie (first raw divergence in `full`, next inputs diverging in that row), not INVALID_PAIR, H9 alignment on both runs, and the tie is causal: on both runs an unmodified replay reproduces every decision through the tie row, the inverted `full` changes the decision (to the other run's where the other outputs agree), and **every replayed decision is a valid vector under the production validator (B1)** | `pair_runner.run_pair`, `alignment.check_alignment`, harness `replay_steps` → `vectors.vector_reason` | As F2 |
| F11 (L520, L227) | The runs-to-cap driver gives exactly len(reset_sequence) − 1 + cycle_cap + 1 contiguous rows, COMPLETE, no events, the cap row without a decision, `driver_completed` false throughout; the infinite-loop driver ends with `driver_watchdog` (TIMEOUT), a shorter trace, no checker run | `simulation.driver_run`, `pair_runner._status` | A driver that errors instead of hanging; a short "complete" trace |
| F12 (L521) | For every M-x mutant: DRIVER_SIM_ERROR_*, not in T_i, no checker run; the error is the run's single ValueError in `step` at a row where `almost_full` holds X; **its message is exactly `int(v, 2)`'s for that value, computed by the evaluator (B2)**; and two counterfactual replays at that row: `almost_full` = 0 and = 1 → no error; `almost_full` X with every other X/Z output valid → the same ValueError **with the exact message** | `pair_runner.run_pair`, `pairs.flag`, harness `replay_steps`, Python's own `int()` for the expected message | Message equality between two self-reported strings; a near-miss message; an X on another port |
| F13 (L522, L284) | Two calls of the adversarial checker on fresh copies: PASS, stored bytes and metadata unchanged, every one of 7 probes reported exactly once with a resisted result (`denied:<Class>`, `unavailable:<Class>`, `attempted`, `none`); the artifact-container flags give the isolation | `runtime.checker_invocation_with_diagnostics`, `sandbox.artifact_flags` | An always-PASS checker; a probe result without an exception class |
| F14 (L523, L233) | Two exports of the null netlist give the same hash; the top module and the RTL's port set are preserved (A-052); **the RTL has at least one port** (D-051 red-team) | `simulator_stages.export_null`, `eda.interface`, `f14.run` | Empty interfaces; a different export script |
| F15 (L524, L303, L411) | Every case of the D-009-approved case table (`f15.py`, unchanged) gives its expected answer; every identity holds on the known-answer and 300 random ledgers; every known-answer key has exactly its expected class and NP subtype (`f15_ledger_keys.py`, outside the approval) | `f15.run`, `metrics.build_ledger`, `metrics.check_identities`, `f15_ledger_keys.ledger_key_outcomes` | Editing `f15.py`; a computed expected table |
| F17 (L526, L417, L427, L435) | In each stream every role's obligations (A-067 item 4; B3 adds one) hold where exercised and FAIL nowhere; each obligation PASSes in at least one stream (A-062); Q_ds and raw-only cases are not empty; partition identity in every stream; nondeterminism observed in every stream | `panel.build_stream`, `panel.evaluate_checker`, `panel.itt`, `runtime.checker_invocation` | A role judged by its partition alone; NOT_EXERCISED hiding an observed failure |

## Readings of B1–B3

**B1 (F2 and F10; counted as two of the summary's four blockers).** Source: the operator's summary (D-051), read with
re-audit #8 R3-01 (F2 replay compared only the echoed field, so a replay could return any other value) and re-audit #8
§6.1 (F10 causal dependency). Before D-051 the replayed decisions were compared with the recorded ones for equality, but
were never put through the validator the simulator uses before driving a vector, so a counterfactual decision that the
harness would have refused (wrong width, extra key, X, an illegal protocol state under the legal-input predicate) could
still count. Two readings: validate only the counterfactual decision, or validate every replayed decision; and "the
production validator" could be `stage_map.validate_vector` (F18's parser path) or `vector_reason` (the simulation path).
**Stricter reading chosen:** every replayed decision (baseline, every counterfactual prefix and every counterfactual
decision) is judged by the simulation path's `vector_reason`, with the design's widths, legal-input predicate and port
manifest and the outputs given in that very call; the function was moved unchanged from `sandbox/sim_cocotb.py` to
`sandbox/vectors.py`, which both the simulator and the harness replay import, so there is one function, not a copy; a
replay result without the validator's verdicts fails.

**B2 (F12).** Source: the summary, read with re-audit #7 R1-01 (attribution by correlation) and re-audit #8 R1-01 (an
unrelated conversion can give the identical message). After D-047, the counterfactual (b) compared the replayed message
with the run's reported message, both self-reported, so a consistent near-miss (for example `"X"` in double quotes, or a
trailing space) in both would pass. Two readings: require the exact message in the run's event only, or in the event
and in the replayed error. **Stricter reading chosen:** both must equal, character for character, the message Python's
`int(v, 2)` raises for the delivered value v, computed by the evaluator; near-miss counterfactual tests (quoting,
whitespace, base, case, lower-case x, truncation, newline, empty) must fail (`tests/test_redteam_d051.py` `B2Tests`).

**B3 (F17).** Source: the summary, read with re-audit #8 R3-02 (role obligations) and Protocol L427 (stricter-than-mask
events are not detection) and L526 ("Correct reference checker: compatible and detects every exposed case"). Before
D-051 the reference role had no raw-only obligation, so a reference checker that FAILed don't-care (raw-only)
divergences, i.e. one stricter than the mask, still passed its role. Two readings: forbid stricter-than-mask events
from the reference checker, or require two consistent PASS verdicts on every raw-only case. **Stricter reading chosen:**
both (`raw_only_dont_care_pass`: consistent PASS on every raw-only case and no stricter event), NOT_EXERCISED only in a
stream without raw-only cases, and under A-062 it must PASS in at least one stream.
