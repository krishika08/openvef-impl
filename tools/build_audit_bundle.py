"""Build dist/openvef-audit-bundle.zip for the external AI audit (brief: BRIEF below; D-051: docs/AUDIT-BRIEF-10.md).

Only files tracked by git are bundled, and the bundled paths must have no uncommitted
changes. The build fails if a file that an evidence run (each of RUNS, and CONTROLS) hashed
has changed since the run, if a run's results file does not match its summary, if the
container-test evidence (D-017) is not clean, not intact or not from these sources, or if
the zip reaches 20 MB. Entries are sorted with fixed timestamps and modes, so the
same commit gives the same bytes (for the same Python/zlib). Usage:
    python3 tools/build_audit_bundle.py
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# D-051: the F18 runs after the D-051 fixes on both packs, then the runs the D-051 diffs compare against
# (evidence/D051-diffs), so tools/diff_runs.py can be rerun on the bundle.
RUNS = ("evidence/run-20261130T074120Z", "evidence/run-v137-20261130T073916Z",
        "evidence/run-20261129T192043Z", "evidence/run-v137-20261129T191846Z")
CONTROLS = "evidence/controls-20261130T152831Z"
EVIDENCE_EXTRA = ("evidence/D051-diffs", "evidence/D051-redteam", "evidence/D047-diffs", "evidence/D047-negative-tests",
                  "evidence/D046-negative-tests", "evidence/D045-negative-tests")
BRIEF = "docs/AUDIT-BRIEF-10.md"
PACK = "baseline/OpenVEF_Planning_v1_3_6"
PACK_V137 = "baseline-v1.3.7"  # the adopted pack (D-035) and its label file outside the pack directory
PROPOSALS = "proposals/v1.3.7"  # the correction records; the candidate pack copy (pack/) is left out
# Pack files the code, tests, documents or the brief rely on (audit exports omitted).
PACK_TAGS = ("01", "02", "03", "10", "11", "12", "16", "19", "20", "21", "22", "23", "24", "25", "27", "30", "31",
             "32", "33", "34", "36", "38", "50", "54", "56", "57", "58")
TESTS = max((p.parent for p in (REPO / "evidence").glob("container-tests-*/summary.json")), default=REPO / "missing").relative_to(REPO).as_posix()
PATHS = ["src", "runner", "sandbox", "tests", "tools", "docs", "design", *RUNS, CONTROLS, *EVIDENCE_EXTRA, TESTS,
         "requirements.in", "requirements.lock", "CLAUDE.md"]
OUT = REPO / "dist" / "openvef-audit-bundle.zip"
LIMIT = 20_000_000


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True).stdout


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    def pack_files(root: str) -> list[str]:  # audit exports omitted; unnumbered labels, sums and changelogs kept
        return [p for p in git("ls-files", "-z", root).split("\0") if p
                and ("/41_F18_Fixture_Inputs/" in p or Path(p).name[:3] in {t + "_" for t in PACK_TAGS}
                     or not Path(p).name[:2].isdigit())]
    proposals = [p for p in git("ls-files", "-z", PROPOSALS).split("\0") if p and not p.startswith(f"{PROPOSALS}/pack/")]
    pack = [*pack_files(PACK), *pack_files(PACK_V137), *proposals]
    names = sorted({p for p in git("ls-files", "-z", "--", *PATHS).split("\0") if p} | set(pack))
    if git("status", "--porcelain", "--", *PATHS, PACK, PACK_V137, PROPOSALS):
        sys.exit("uncommitted changes in the bundled paths")
    if git("status", "--porcelain"):  # D-020: refuse to build on a dirty tree (any path)
        sys.exit("working tree is not clean (D-020: refuse to build on a dirty tree)")
    files = {n: (REPO / n).read_bytes() for n in names}
    if BRIEF not in files:
        sys.exit(f"the brief {BRIEF} is not committed")
    runs = {}
    for run in RUNS[:2]:  # the current runs: their sources must be the bundled sources
        summary = json.loads(files[f"{run}/summary.json"])
        changed = [n for n, h in {**summary["source_sha256"], **summary["design_materials"]["file_sha256"]}.items()
                   if n not in files or sha(files[n]) != h]
        if changed:
            sys.exit(f"changed since the evidence run {run}: {changed}")
        runs[run] = summary["git_commit"]
    for run in RUNS:  # every bundled run, current or earlier, must be intact
        summary = json.loads(files[f"{run}/summary.json"])
        if sha(files[f"{run}/results.jsonl"]) != summary["results_sha256"]:
            sys.exit(f"{run}/results.jsonl does not match the run summary")
    controls = json.loads(files[f"{CONTROLS}/summary.json"])
    changed = [n for n, h in controls["source_sha256"].items() if n not in files or sha(files[n]) != h]
    if changed or sha(files[f"{CONTROLS}/controls.jsonl"]) != controls["controls_sha256"]:
        sys.exit(f"controls evidence not usable: changed since the run {changed}, or controls.jsonl does not match")
    tests = json.loads(files[f"{TESTS}/summary.json"])
    stale = [n for n, h in tests["source_sha256"].items() if n not in files or sha(files[n]) != h]
    sums = dict(reversed(l.split("  ", 1)) for l in files[f"{TESTS}/SHA256SUMS"].decode().splitlines())
    have = {n[len(TESTS) + 1:]: sha(d) for n, d in files.items() if n.startswith(TESTS + "/") and not n.endswith("/SHA256SUMS")}
    if stale or sums != have or "+" in tests["git_commit"] or tests["returncode"] != 0:
        sys.exit(f"container-test evidence not usable: stale {stale}, intact {sums == have}, {tests['git_commit']}, {tests['returncode']}")
    info = {"container_tests": TESTS, "container_tests_commit": tests["git_commit"], "container_tests_totals": tests["totals"],
            "brief": BRIEF, "evidence_runs": runs, "earlier_runs": list(RUNS[2:]),
            "controls_run": CONTROLS, "controls_commit": controls["git_commit"], "controls_counts": controls["counts"],
            "dev005_inventory": "docs/DEV-005-inventory.json",
            "source_commit": git("log", "-1", "--format=%H", "--", *PATHS, PACK, PACK_V137, PROPOSALS).strip(),
            "build_commit": git("rev-parse", "HEAD").strip(),  # D-020: git HEAD at build time (clean tree)
            "files": len(files),
            "disclosure": "AI-assisted audit. The auditor must not be the implementation author (Claude, Anthropic)."}
    files["BUNDLE-INFO.json"] = (json.dumps(info, indent=2) + "\n").encode()
    files["MANIFEST.sha256"] = "".join(f"{sha(d)}  {n}\n" for n, d in sorted(files.items())).encode()
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for n in sorted(files):
            entry = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0))
            entry.compress_type, entry.external_attr = zipfile.ZIP_DEFLATED, 0o100644 << 16
            z.writestr(entry, files[n])
    data = OUT.read_bytes()
    if len(data) >= LIMIT:
        OUT.unlink()
        sys.exit(f"bundle is {len(data)} bytes; the limit is {LIMIT}")
    (OUT.parent / "openvef-audit-bundle.zip.sha256").write_text(f"{sha(data)}  {OUT.name}\n")
    print(json.dumps({"zip": str(OUT.relative_to(REPO)), "bytes": len(data), "sha256": sha(data), **info}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
