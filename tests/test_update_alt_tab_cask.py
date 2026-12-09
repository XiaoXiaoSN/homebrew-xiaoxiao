"""Offline checks for the AltTab release updater."""

import io
import hashlib
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import update_alt_tab_cask as updater

VERSION = "11.10.3"
DIGEST = "a" * 64
TAG = f"v{VERSION}-unlocked"
FILENAME = f"AltTab-{VERSION}-unlocked.zip"
URL = f"https://github.com/{updater.REPO}/releases/download/{TAG}/{FILENAME}"
CASK = f'cask "alt-tab-macos-free" do\n  version "11.10.2"\n  sha256 "{"b" * 64}"\nend\n'


def release(version=VERSION, digest=DIGEST, **overrides):
    tag = f"v{version}-unlocked"
    filename = f"AltTab-{version}-unlocked.zip"
    url = f"https://github.com/{updater.REPO}/releases/download/{tag}/{filename}"
    data = {
        "tag_name": tag,
        "draft": False,
        "prerelease": False,
        "assets": [{"name": filename, "browser_download_url": url,
                    "digest": f"sha256:{digest}", "size": 4096}],
    }
    data.update(overrides)
    return data


class UpdaterTests(unittest.TestCase):
    def test_valid_release_and_cask_update(self):
        self.assertEqual(updater.release_details(release()), (VERSION, DIGEST, URL, 4096))
        updated = updater.update_cask(CASK, VERSION, DIGEST)
        self.assertIn('version "11.10.3"', updated)
        self.assertIn(f'sha256 "{DIGEST}"', updated)
        self.assertEqual(updater.pinned_values(updated), (VERSION, DIGEST))

    def test_reject_unexpected_release_tag(self):
        with self.assertRaisesRegex(ValueError, "Unexpected release tag"):
            updater.release_details(release(tag_name="v11.10.3"))

    def test_reject_unexpected_download_url(self):
        data = release()
        data["assets"][0]["browser_download_url"] = "https://attacker.invalid/alt-tab.zip"
        with self.assertRaisesRegex(ValueError, "asset URL"):
            updater.release_details(data)

    def test_reject_missing_digest(self):
        data = release()
        data["assets"][0]["digest"] = None
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            updater.release_details(data)

    def test_reject_prerelease(self):
        with self.assertRaisesRegex(ValueError, "prerelease"):
            updater.release_details(release(prerelease=True))

    def test_download_checksum_verification(self):
        data = b"real archive contents"
        digest = hashlib.sha256(data).hexdigest()
        with patch.object(updater, "urlopen", return_value=io.BytesIO(data)):
            updater.verify_download(URL, digest, len(data))
        with patch.object(updater, "urlopen", return_value=io.BytesIO(data)):
            with self.assertRaisesRegex(ValueError, "does not match"):
                updater.verify_download(URL, "0" * 64, len(data))

    def test_reject_bad_cask_structure(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            updater.update_cask('version "11.10.2"\n', VERSION, DIGEST)


class MainPolicyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cask = Path(directory.name) / "alt-tab-macos-free.rb"
        self.cask.write_text(CASK, encoding="utf-8")
        cask_patch = patch.object(updater, "CASK", self.cask)
        cask_patch.start()
        self.addCleanup(cask_patch.stop)
        output_patch = patch("sys.stdout", new_callable=io.StringIO)
        output_patch.start()
        self.addCleanup(output_patch.stop)

    def test_current_release_does_not_download_or_write(self):
        with patch.object(updater, "github_release", return_value=release("11.10.2", "b" * 64)), \
                patch.object(updater, "verify_download") as download, \
                patch.object(Path, "write_text") as write:
            updater.main()
        download.assert_not_called()
        write.assert_not_called()
        self.assertEqual(self.cask.read_text(encoding="utf-8"), CASK)

    def test_changed_digest_for_current_version_is_rejected(self):
        with patch.object(updater, "github_release", return_value=release("11.10.2")), \
                patch.object(updater, "verify_download") as download, \
                patch.object(Path, "write_text") as write:
            with self.assertRaisesRegex(ValueError, "without a version bump"):
                updater.main()
        download.assert_not_called()
        write.assert_not_called()
        self.assertEqual(self.cask.read_text(encoding="utf-8"), CASK)

    def test_older_release_does_not_downgrade_download_or_write(self):
        with patch.object(updater, "github_release", return_value=release("11.9.9")), \
                patch.object(updater, "verify_download") as download, \
                patch.object(Path, "write_text") as write:
            updater.main()
        download.assert_not_called()
        write.assert_not_called()
        self.assertEqual(self.cask.read_text(encoding="utf-8"), CASK)

    def test_failed_download_preserves_pinned_cask(self):
        for error in (OSError("Download unavailable"), ValueError("Checksum mismatch")):
            with self.subTest(error=error), \
                    patch.object(updater, "github_release", return_value=release()), \
                    patch.object(updater, "verify_download", side_effect=error), \
                    patch.object(Path, "write_text") as write:
                with self.assertRaises(type(error)):
                    updater.main()
                write.assert_not_called()
                self.assertEqual(self.cask.read_text(encoding="utf-8"), CASK)

    def test_new_release_is_written_only_after_verification(self):
        def verify_before_write(url, digest, size):
            self.assertEqual((url, digest, size), (URL, DIGEST, 4096))
            self.assertEqual(self.cask.read_text(encoding="utf-8"), CASK)

        with patch.object(updater, "github_release", return_value=release()), \
                patch.object(updater, "verify_download", side_effect=verify_before_write) as download:
            updater.main()
        download.assert_called_once()
        self.assertEqual(
            updater.pinned_values(self.cask.read_text(encoding="utf-8")),
            (VERSION, DIGEST),
        )


if __name__ == "__main__":
    unittest.main()
