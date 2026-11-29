# Note on implementation re-audit #8 (D-046, DEV-002)

**Not part of the report.** Written by Claude (Claude Opus 5.5, via Claude Code), the implementation author, at
Krishika's instruction.

**Copy and hash**
- [implementation-reaudit8-gpt6-2026-11-29.md](implementation-reaudit8-gpt6-2026-11-29.md): 48,659 bytes, SHA-256
  `fc2f0eaf2e4a38bf8246f279692975f6019efe1a186ae44102ca43794c391550`.
- Committed by Krishika via GitHub web at the repository root (`d8f5abd`, "Add files via upload"), with that hash and
  size stated. Claude checked both before and after moving the file here (renamed only; not edited). The hash shows the
  file equals what Krishika uploaded, not that it equals the model's original output. It reads as rendered text (some
  code blocks joined onto one line, table pipes replaced by tabs).
- **Order:** the report and this note are committed alone, before any D-047 change.
- **Numbering:** the eighth implementation audit (audit #1 and re-audits #2–#8), all by OpenAI GPT-6 models, operated by
  Krishika. The report names the auditor "OpenAI GPT-6.2".

**Bundle hash.** The report gives `da344d31ad555aeb93f9c343669b107c7f375e9d6598227b8ef0989184748e47`, equal to
`dist/openvef-audit-bundle.zip` at `7d48122` (the D-046 bundle commit) and the asset of release `audit8-da344d31`; its
657 manifest entries (656 bundled files plus `BUNDLE-INFO.json`) agree with the build.

**What the report says**
- **NOT CLEARED**: 3 BLOCKER, 0 MAJOR, 1 MINOR, 22 LIMITATIONs.
  - BLOCKERs: R1-01 (F12: an unrelated conversion of another X-valued output gives the identical message, so message
    equality does not show which port was converted), R3-01 (F2: a driver that echoes only at the three replayed rows
    passes; earlier-decision reproduction compares only the echoed field), R3-02 (F17: a role's early NOT_EXERCISED
    return hides an observed benign incompatibility or mutant error in a stream without exposed or raw-only cases).
  - MINOR: R2-01 (the harness-side message test exercises `replay_steps`, not the simulator runtime-event path its name
    claims).
  - Qualification (not counted): F10's same-row tie is not shown to be causal.
- Of the 7 re-audit #7 findings: 4 RESOLVED (R1-02, R2-01, R3-02 compare_runs, R3-03 F15), 3 PARTLY (R1-01, R3-01,
  R3-04). Both D-046 diffs recomputed (0 critical-field differences). F15's `f15.py` matches its D-009 hash; the key
  table is correctly outside that approval.
- Under the D-044 stopping rule the implementation is **not** recorded as AI-audit cleared. The report says F18 is not
  passed, L555 (5) and L271 are not satisfied, and F16 is not authorised.
- Not done by the auditor: no Docker; local CPython 3.13.5; container logs read, not rerun.

**Owner response.** D-047 (Krishika, on a Claude (claude.ai) triage): all findings accepted; recorded in
`docs/ambiguities.md` with the fixes.
