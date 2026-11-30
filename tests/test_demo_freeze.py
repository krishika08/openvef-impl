"""D-049 (Krishika): demo freeze for the 2 Dec 2026 faculty demo. Until 3 Dec 2026, docs/DEMO-2DEC.md and every file
under docs/demo/ must keep the bytes they have at tag demo-2dec-2026 (commit d20e26d), and no file may be added there.
After 3 Dec 2026 the freeze ends and this test passes without checking."""
from __future__ import annotations

import datetime as dt
import hashlib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FREEZE_ENDS = dt.date(2026, 12, 3)
FROZEN = {  # SHA-256 at demo-2dec-2026 (git show demo-2dec-2026:<path> | sha256sum)
    "docs/DEMO-2DEC.md": "03f18eb8738c438fea0a93f5190f5e6d473793573a6e38046888b1daa5a382cb",
    "docs/demo/1-pack-verify.txt": "3d4fe2193ffdcaceddab0bfaf14ac7f20027cc688878efa048d26e1c7b1e4b1d",
    "docs/demo/2-f18-summary.txt": "374f91531e0a1bee2988b43d5ae1e43b3e531f2e4c81480ace54cc3860ff7b88",
    "docs/demo/3-m06-rejection.txt": "2c5880fa8d36621ef2cd3bb783bcfc9c7847f2e7aac0d2825f476709f5668242",
    "docs/demo/4-isolation-attack.txt": "eaa721069e2a3f4e1ecc73c49a7c48ccd09b2d195ec91a0fe4c801618e60c473",
    "docs/demo/README.md": "f65fe67b11d6c034d23b49b19b02b23857f2f4206aa960a809913cd281edba66",
}


class DemoFreezeTests(unittest.TestCase):
    @unittest.skipIf(dt.datetime.now(dt.timezone.utc).date() >= FREEZE_ENDS, "D-049 freeze ended on 3 Dec 2026")
    def test_demo_files_keep_their_tagged_bytes(self):
        present = {p.relative_to(REPO).as_posix() for p in (REPO / "docs" / "demo").rglob("*") if p.is_file()}
        self.assertEqual(present | {"docs/DEMO-2DEC.md"}, set(FROZEN))
        for rel, sha in FROZEN.items():
            with self.subTest(rel):
                self.assertEqual(hashlib.sha256((REPO / rel).read_bytes()).hexdigest(), sha)


if __name__ == "__main__":
    unittest.main()
