# Note on implementation re-audit #7 (D-045, DEV-002)

**Not part of the report.** Written by Claude (Claude Opus 5.5, via Claude Code), the implementation author, at
Krishika's instruction.

**Copy and hash**
- [implementation-reaudit7-gpt6-2026-11-29.md](implementation-reaudit7-gpt6-2026-11-29.md): 65,590 bytes, SHA-256
  `c0a81d4de48b20a6c548e59a92eec5bee04919d82d1182fdabff39aad31292d3`.
- Committed by Krishika via GitHub web at the repository root (`f27e87a`, "Add files via upload"), with that hash and
  size stated. Claude checked both before and after moving the file here (renamed only; not edited). The hash shows the
  file equals what Krishika uploaded, not that it equals the model's original output.
- **Order:** the report and this note are committed alone, before any D-046 change.
- **Numbering:** the seventh implementation audit (audit #1 and re-audits #2–#7), all by OpenAI GPT-6 models, operated by
  Krishika. The report names the auditor "OpenAI GPT-6.2".

**Bundle hash.** The report gives `6a083229f0b7ed5f46530c24c9d15ef2e9bfb5e9ba55f406b9b93257ff2f1f8d`, equal to
`dist/openvef-audit-bundle.zip` at `49bfd76` and the asset of release `audit7-6a083229`. Its 649 manifest entries
(648 bundled files plus `BUNDLE-INFO.json`) and 650 zip entries (with `MANIFEST.sha256`) agree with the build.

**What the report says**
- **NOT CLEARED**: 5 BLOCKER, 0 MAJOR, 2 MINOR, 21 LIMITATIONs.
  - BLOCKERs: R1-01 (F12 attribution is correlation, not causation), R3-01 (F2 accepts an open-loop driver whose
    schedule matches a changing output), R3-02 (F3, and the shared production comparison `simulation.compare_runs`,
    misses a same-input masked divergence in the row where the next inputs first diverge), R3-03 (F15 accepts correct
    keys with rotated classes), R3-04 (F17 always-PASS role accepts a checker that errors on every mutant trace; NA vs
    zero sensitivity per stream).
  - MINORs: R1-02 (F13 accepts an empty result after `denied:`/`unavailable:`), R2-01 (the mutant-only disagreement test
    uses an inconsistent synthetic partition; old-code record lacks tracebacks and one test used a new helper).
- Of the 13 re-audit #6 items: 10 RESOLVED, 3 PARTLY (C-01, C-05, C-08). Both D-045 diffs recomputed byte-identically
  (0 critical-field differences). DEV-005 inventory 33/33, labels 16/16, DEV-001 on all 14 mask-using records, DEV-004 on
  all 144 v1.3.6 records.
- R3-02 is a defect in shared production comparison code, not only in a control predicate.
- Under the D-044 stopping rule the implementation is **not** recorded as AI-audit cleared. The report says F18 is not
  passed, L555 (5) and L271 are not satisfied, and F16 is not authorised.
- Not done by the auditor: no Docker, Yosys or Icarus; local CPython 3.13.5; container logs read, not rerun.

**Owner response.** D-046 (Krishika, on a Claude (claude.ai) triage): all findings accepted; recorded in
`docs/ambiguities.md` with the fixes.
