"""D-028: evidence entry points check the pinned image ID and never build an image."""
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))


def conf():
    text = (REPO / "tools" / "pinned-image.conf").read_text(encoding="utf-8")
    return dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", text, re.M))


class ImageGuard(unittest.TestCase):
    def test_pin_values_are_well_formed(self):
        c = conf()
        self.assertEqual(set(c), {"PINNED_IMAGE_TAG", "PINNED_IMAGE_ID", "PINNED_TARBALL",
                                  "PINNED_TARBALL_SHA256", "PINNED_TARBALL_BYTES",
                                  "PINNED_RELEASE_REPO", "PINNED_RELEASE_TAG"})
        self.assertRegex(c["PINNED_IMAGE_ID"], r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(c["PINNED_TARBALL_SHA256"], r"^[0-9a-f]{64}$")
        self.assertRegex(c["PINNED_TARBALL_BYTES"], r"^[1-9][0-9]*$")
        self.assertFalse(Path(c["PINNED_TARBALL"]).is_relative_to(REPO))  # kept outside the repository

    def test_pinned_tag_is_the_content_tag(self):
        from openvef import sandbox
        self.assertEqual(conf()["PINNED_IMAGE_TAG"], sandbox.image_tag())

    def test_entry_points_call_the_guard_and_never_build(self):
        shell = (REPO / "runner" / "run_f18_container.sh").read_text(encoding="utf-8")
        self.assertIn('IMAGE_GUARD=$("$REPO/tools/ensure_pinned_image.sh" "$TAG")', shell)
        self.assertIn('"$OUT/image-guard.txt"', shell)
        self.assertNotIn("docker build", shell)
        tests = (REPO / "tools" / "run_container_tests.py").read_text(encoding="utf-8")
        self.assertIn('"ensure_pinned_image.sh"', tests)
        self.assertIn('"image-guard.txt"', tests)
        guard = (REPO / "tools" / "ensure_pinned_image.sh").read_text(encoding="utf-8")
        self.assertNotIn("docker build", guard)
        self.assertIn("docker load", guard)

    def test_missing_tarball_is_fetched_from_the_release_and_checked_before_use(self):
        """D-043: the download goes to a .part file, its size and SHA-256 are checked, and only then is it moved."""
        c = conf()
        self.assertRegex(c["PINNED_RELEASE_REPO"], r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
        self.assertEqual(c["PINNED_RELEASE_TAG"], "pinned-image-" + c["PINNED_IMAGE_ID"][7:15])
        guard = (REPO / "tools" / "ensure_pinned_image.sh").read_text(encoding="utf-8")
        dl = guard.index("gh release download")
        size = guard.index('stat -c %s "$TARBALL.part"')
        sha = guard.index('sha256sum "$TARBALL.part"')
        move = guard.index('mv "$TARBALL.part" "$TARBALL"')
        self.assertLess(dl, size)
        self.assertLess(size, move)
        self.assertLess(sha, move)
        self.assertLess(move, guard.index("docker load"))


if __name__ == "__main__":
    unittest.main()
