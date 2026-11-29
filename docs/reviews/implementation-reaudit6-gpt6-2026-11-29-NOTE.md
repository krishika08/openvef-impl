# Note on implementation re-audit #6 (D-044, DEV-002)

**Not part of the report.** Written by Claude (Claude Opus 5.5, via Claude Code), the implementation author, at
Krishika's instruction.

**Copy and hash**
- [implementation-reaudit6-gpt6-2026-11-29.md](implementation-reaudit6-gpt6-2026-11-29.md): 62,738 bytes, SHA-256
  `20684a58082ea044cc494fe1d84dd1596378d17cea1bd89e6b7f603635a566f3`.
- Committed by Krishika via GitHub web at the repository root (`ab4023a`, "Add files via upload"), with that hash and
  size stated. Claude checked both before and after moving the file here (renamed only; not edited). The hash shows the
  file equals what Krishika uploaded, not that it equals the model's original output.
- **Order:** the report and this note are committed alone, before any D-045 change.
- **Numbering:** the sixth implementation audit (audit #1 and re-audits #2–#6), all by OpenAI GPT-6 models, operated by
  Krishika. The report names the auditor "OpenAI GPT-6.2".

**Bundle hash.** The report gives `47389c92546cac85ef835642e7d9ef20a520cd87e51207b70132f71db5d710fd` and build commit
`249646573c32471295bc9f4de072f82f77253238`, equal to `dist/openvef-audit-bundle.zip` at `1a9b01f` and the asset of release
`audit6-47389c92`. It reports 643 manifest entries checked, which is correct: `MANIFEST.sha256` lists the 642
bundled files plus `BUNDLE-INFO.json` (corrected in the D-045 commit; the first version of this note said the count was
not reconciled).

**What the report says**
- **NOT CLEARED**: 7 BLOCKER (C-01 F2, C-02 F4, C-03 F9, C-04 F11, C-05 F12, C-06 F15, C-07 F17), 1 MAJOR (S1-01,
  four-state sampled outputs rejected by the v1.3.7 legal-input adapter), 4 MINOR (S1-02 DEV-004 label missing from
  v1.3.6 run records, S2-01 process exit status, C-08 F13 probes not observable, L-01 DEV-001 label lost on exception
  records), 19 LIMITATIONs (L-S1-1, L-S1-2, L-S3-1, L-S4-1, L-S5-1, A1-1-L1, L-02 to L-11, L-C-1, L-L-1, L-L-2).
- The BLOCKERs are false-PASS paths in control acceptance predicates, shown by running the production adjudication
  code on constructed inputs; the report does not say any bundled PASS observation is wrong, and finds no sandbox escape.
- Confirmed: bundle and manifest integrity; both D-042 diffs recomputed with 0 critical-field changes; D-041 separation
  at source level; DEV-005 inventory 33/33 and labels 16/16.
- Under the D-044 stopping rule the implementation is **not** recorded as AI-audit cleared. The report says F18 is not
  passed, L555 (5) and L271 are not satisfied, and F16 is not authorised.
- Not done by the auditor: no Docker, no pinned CPython 3.11.18 (local CPython 3.13.5); container logs read, not rerun.

**Owner response.** D-045 (Krishika, on a Claude (claude.ai) triage): all findings accepted; to be recorded in
`docs/ambiguities.md` with the fixes.
