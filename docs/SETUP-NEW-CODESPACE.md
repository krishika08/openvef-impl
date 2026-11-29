# Setting up a new Codespace (D-043)

Owner decision D-043 (Krishika, 29 Nov 2026): move to a new Codespace created with a 240-minute
idle timeout, so that long detached runs (the controls run, F17 in particular) are not stopped by
the 30-minute idle stop. The default idle timeout (github.com/settings/codespaces) is applied when a
codespace is **created**; restarting an existing codespace keeps its old value.

What this sets up, and what it does not:

- The pinned evidence image `565e5547` (D-028, `tools/pinned-image.conf`) is **loaded from the saved
  tarball, never rebuilt**: a rebuild gives a different image ID (docs/ENV-CHANGE-2026-11-27.md). The
  tarball is the asset of release `pinned-image-565e5547`.
- The host `.venv` (CPython 3.11.18 built by pyenv) is for development only. Evidence runs still run
  only through `runner/run_f18_container.sh` in the pinned image (D-002a); host results are not
  evidence.
- The two packs (`baseline/`, `baseline-v1.3.7/`) and `dist/` are tracked in git and come with the
  clone. Nothing outside the repository except the image tarball is needed.

Run every block from the repository root (`/workspaces/openvef-impl`) unless it says otherwise.

## 1. Check the new codespace

```bash
gh api /user/codespaces/$CODESPACE_NAME --jq '{idle_timeout_minutes, state}'
```

Expected: `"idle_timeout_minutes":240`. If it says 30, the setting was not applied to this
codespace; fix it before starting a long run.

```bash
git status -sb          # expect: ## main...origin/main, nothing else
git log --oneline -1
docker version --format '{{.Server.Version}}'
nproc; free -g          # the old codespace: 2 cores, 7 GB, basicLinux32gb
```

## 2. Pinned image

Download the tarball and its `.sha256` from the release, and verify the hash:

```bash
mkdir -p /workspaces/image-cache
gh release download pinned-image-565e5547 -R krishika08/openvef-impl -D /workspaces/image-cache
cd /workspaces/image-cache && sha256sum -c openvef-sandbox-565e5547.tar.sha256 && cd -
stat -c %s /workspaces/image-cache/openvef-sandbox-565e5547.tar
```

Expected: `openvef-sandbox-565e5547.tar: OK` and `98156544`. The hash must also equal
`PINNED_TARBALL_SHA256` in `tools/pinned-image.conf`:
`3c10efa8fe197a94d483d994cc397cb74be96292e93e3118303c2389645cf813`.

Load it and run the guard until it prints `IMAGE_GUARD OK`:

```bash
docker load -i /workspaces/image-cache/openvef-sandbox-565e5547.tar
tools/ensure_pinned_image.sh openvef-sandbox:693f422c7a112dcd
```

Expected: `Loaded image: openvef-sandbox:693f422c7a112dcd`, then
`IMAGE_GUARD OK sha256:565e55470476be93f0b6b6ea6ec88776b0332598c77a9a3fba0aa305c2971c3f`.

Shortcut: `tools/ensure_pinned_image.sh openvef-sandbox:693f422c7a112dcd` alone does all of
this. If the tarball is missing it downloads it from the release (D-043) to a `.part` file, checks its
size and SHA-256 against `tools/pinned-image.conf`, moves it into place, then loads it and prints
`IMAGE_GUARD RESTORED_FROM_TARBALL <absent> -> sha256:565e5547… (3c10efa8…)`. Run it again and
it prints `IMAGE_GUARD OK …`. If any check fails it exits 3 and loads nothing. Never `docker build`
the sandbox image instead.

## 3. Host Python 3.11.18 and `.venv` (development only)

The same way as the first codespace (evidence/environment-codespaces.txt): pyenv at commit
`fc6046ccd0721c0ea258e11c9320515cee13f4d7` builds CPython 3.11.18 from
`https://www.python.org/ftp/python/3.11.18/Python-3.11.18.tar.xz`.

```bash
git clone https://github.com/pyenv/pyenv.git ~/.pyenv
git -C ~/.pyenv checkout fc6046ccd0721c0ea258e11c9320515cee13f4d7
~/.pyenv/bin/pyenv install 3.11.18
PY=~/.pyenv/versions/3.11.18/bin/python3.11
$PY -VV                 # expect: Python 3.11.18 ...
```

Create `.venv` with the same six distributions as before, taken with their hashes from
`requirements.lock` (no new or changed dependency, hard rule 3):

```bash
$PY -m venv .venv
awk '/^[a-z]/{split($1,a,"=="); keep=(a[1] ~ /^(attrs|jsonschema|jsonschema-specifications|referencing|rpds-py|typing-extensions)$/)} keep && !/^ *#/' \
  requirements.lock > /tmp/host-requirements.txt
.venv/bin/pip install --require-hashes --no-deps -r /tmp/host-requirements.txt
.venv/bin/pip list --format=freeze
```

Expected `pip list` (the first codespace's `.venv`, checked on 29 Nov 2026):

```
attrs==26.1.0
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
pip==24.0
referencing==0.37.0
rpds-py==2026.9.1
setuptools==79.0.1
typing_extensions==4.16.0
```

Record the host interpreter in a new file (do not overwrite the old record). Its SHA-256 can differ
from the first build's `518f54d1…`; that does not matter, because the host interpreter is not evidence:

```bash
{ echo "recorded_utc: $(date -u +%FT%TZ)"; $PY -VV; uname -a; sha256sum "$(readlink -f $PY)"; \
  echo "pyenv_commit: $(git -C ~/.pyenv rev-parse HEAD)"; \
  echo "source: https://www.python.org/ftp/python/3.11.18/Python-3.11.18.tar.xz (built by pyenv)"; } \
  > evidence/environment-codespaces-$(date -u +%Y%m%d).txt
```

## 4. Host tests (development run)

A fresh codespace clone is world-writable (`drwxrwxrwx`). The harness permission guard
(`check_harness_permissions` in `src/openvef/sandbox.py`, and the same check in
`runner/run_f18_container.sh`) refuses a group- or other-writable `sandbox/`, so remove group and
other write first. Found in the second codespace on 29 Nov 2026: without it, 126 host tests errored
with `SandboxUnavailable: .../sandbox is group- or other-writable`. The guard is unchanged.

```bash
chmod -R go-w /workspaces/openvef-impl
find /workspaces/openvef-impl/sandbox -perm /022   # expect no output
```

```bash
.venv/bin/python -I -m unittest discover -s tests -p 'test_*.py'
```

`tests/` is not a package, so discovery is started in `tests/` itself. Tests that need Docker run
real containers with the artifact flags and are reported as skipped, never as passed, if Docker is
unavailable (docs/sandbox.md). These are development results, not evidence.

## 5. Before the first evidence run

```bash
git status --short      # must be empty: runs are made from a clean tree
tools/ensure_pinned_image.sh openvef-sandbox:693f422c7a112dcd
```

Then the evidence entry points are unchanged: `runner/run_f18_container.sh <run_class> [f18|controls]`
and `tools/run_container_tests.py`. Both call the image guard themselves and save its line as
`image-guard.txt` in the run directory. Start long runs (controls) detached, for example
`setsid nohup runner/run_f18_container.sh development controls > /workspaces/controls-nohup.log 2>&1 < /dev/null &`.
