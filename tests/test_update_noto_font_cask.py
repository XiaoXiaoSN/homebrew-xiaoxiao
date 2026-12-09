"""Offline checks for the selected Noto font release updater."""

import hashlib
import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import update_noto_font_cask as updater

VERSION = "3.6.0"
FONTS = [f"NotoSansMNerdFontMono-{weight}.ttf" for weight in (
    "Black", "Bold", "ExtraBold", "ExtraLight", "Light", "Medium",
    "Regular", "SemiBold", "Thin",
)]
CASK = (
    'cask "font-noto-nerd" do\n  version "3.5.1"\n'
    f'  sha256 "{"b" * 64}"\n\n'
    '  url "https://github.com/ryanoasis/nerd-fonts/releases/download/v#{version}/Noto.tar.xz"\n'
    '  name "Noto Nerd Font (Monospaced)"\n\n'
    + "".join(f'  font "{font}"\n' for font in FONTS)
    + "end\n"
)


def archive_bytes(fonts=FONTS):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:xz") as archive:
        for font in fonts:
            contents = b"fixture font contents"
            member = tarfile.TarInfo(font)
            member.size = len(contents)
            archive.addfile(member, io.BytesIO(contents))
    return buffer.getvalue()


ARCHIVE = archive_bytes()
DIGEST = hashlib.sha256(ARCHIVE).hexdigest()
URL = f"https://github.com/ryanoasis/nerd-fonts/releases/download/v{VERSION}/Noto.tar.xz"


def release(version=VERSION, digest=DIGEST, **overrides):
    data = {
        "tag_name": f"v{version}", "draft": False, "prerelease": False,
        "assets": [{
            "name": "Noto.tar.xz",
            "browser_download_url": (
                f"https://github.com/ryanoasis/nerd-fonts/releases/download/v{version}/Noto.tar.xz"
            ),
            "digest": f"sha256:{digest}", "size": len(ARCHIVE),
        }],
    }
    data.update(overrides)
    return data


class ReleaseTests(unittest.TestCase):
    def test_valid_release_and_only_metadata_changes(self):
        self.assertEqual(updater.release_details(release()), (VERSION, DIGEST, URL, len(ARCHIVE)))
        updated = updater.update_cask(CASK, VERSION, DIGEST)
        self.assertEqual(
            updated, CASK.replace('version "3.5.1"', f'version "{VERSION}"').replace("b" * 64, DIGEST),
        )
        self.assertEqual(updater.FONT_PATTERN.findall(updated), FONTS)

    def test_reject_nonstable_release_or_unexpected_tag(self):
        for overrides in ({"draft": True}, {"prerelease": True},
                          {"tag_name": "3.6.0"}, {"tag_name": "v3.6.0-rc1"}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                updater.release_details(release(**overrides))

    def test_reject_missing_or_duplicate_asset(self):
        asset = release()["assets"][0]
        for assets in ([], [asset, asset]):
            with self.subTest(assets=assets), self.assertRaisesRegex(ValueError, "exactly one"):
                updater.release_details(release(assets=assets))

    def test_reject_unexpected_url_digest_and_size(self):
        for key, value in (
            ("browser_download_url", URL.replace("Noto.tar.xz", "Noto.zip")),
            ("digest", None), ("digest", "sha256:invalid"),
            ("size", 0), ("size", True), ("size", updater.MAX_ASSET_BYTES + 1),
        ):
            data = release()
            data["assets"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                updater.release_details(data)

    def test_reject_legacy_zip_or_ambiguous_cask(self):
        for cask in (CASK.replace("Noto.tar.xz", "Noto.zip"),
                     CASK + '  version "3.5.1"\n', CASK.replace("b" * 64, "invalid")):
            with self.subTest(cask=cask), self.assertRaises(ValueError):
                updater.update_cask(cask, VERSION, DIGEST)


class ArchiveTests(unittest.TestCase):
    def test_download_verifies_checksum_size_and_all_fonts(self):
        with patch.object(updater, "urlopen", return_value=io.BytesIO(ARCHIVE)):
            updater.verify_download(URL, DIGEST, len(ARCHIVE), FONTS)

    def test_download_accepts_dot_slash_prefix(self):
        data = archive_bytes([f"./{font}" for font in FONTS])
        with patch.object(updater, "urlopen", return_value=io.BytesIO(data)):
            updater.verify_download(URL, hashlib.sha256(data).hexdigest(), len(data), FONTS)

    def test_reject_missing_font_despite_matching_checksum(self):
        data = archive_bytes(FONTS[:-1])
        with patch.object(updater, "urlopen", return_value=io.BytesIO(data)):
            with self.assertRaisesRegex(ValueError, "NotoSansMNerdFontMono-Thin.ttf"):
                updater.verify_download(URL, hashlib.sha256(data).hexdigest(), len(data), FONTS)

    def test_reject_mismatched_checksum_or_download_size(self):
        for digest, size in (("0" * 64, len(ARCHIVE)), (DIGEST, len(ARCHIVE) - 1),
                             (DIGEST, len(ARCHIVE) + 1)):
            with self.subTest(digest=digest, size=size), \
                    patch.object(updater, "urlopen", return_value=io.BytesIO(ARCHIVE)):
                with self.assertRaises(ValueError):
                    updater.verify_download(URL, digest, size, FONTS)

    def test_reject_invalid_archive_despite_matching_checksum(self):
        data = b"not a tar.xz archive"
        with patch.object(updater, "urlopen", return_value=io.BytesIO(data)):
            with self.assertRaises(tarfile.TarError):
                updater.verify_download(URL, hashlib.sha256(data).hexdigest(), len(data), FONTS)


class MainPolicyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cask = Path(directory.name) / "font-noto-nerd.rb"
        self.cask.write_text(CASK, encoding="utf-8")
        cask_patch = patch.object(updater, "CASK", self.cask)
        cask_patch.start()
        self.addCleanup(cask_patch.stop)
        output_patch = patch("sys.stdout", new_callable=io.StringIO)
        output_patch.start()
        self.addCleanup(output_patch.stop)

    def test_same_or_older_version_does_not_download_or_write(self):
        for version, digest in (("3.5.1", "b" * 64), ("3.4.9", DIGEST)):
            with self.subTest(version=version), \
                    patch.object(updater, "github_release", return_value=release(version, digest)), \
                    patch.object(updater, "urlopen") as download, \
                    patch.object(Path, "write_text") as write:
                updater.main()
                download.assert_not_called()
                write.assert_not_called()
                self.assertEqual(self.cask.read_text(encoding="utf-8"), CASK)

    def test_changed_digest_for_same_version_is_rejected(self):
        with patch.object(updater, "github_release", return_value=release("3.5.1")), \
                patch.object(updater, "urlopen") as download, \
                patch.object(Path, "write_text") as write:
            with self.assertRaisesRegex(ValueError, "without a version bump"):
                updater.main()
        download.assert_not_called()
        write.assert_not_called()
        self.assertEqual(self.cask.read_text(encoding="utf-8"), CASK)

    def test_failed_archive_verification_does_not_write(self):
        with patch.object(updater, "github_release", return_value=release()), \
                patch.object(updater, "urlopen", return_value=io.BytesIO(b"bad download")), \
                patch.object(Path, "write_text") as write:
            with self.assertRaisesRegex(ValueError, "does not match"):
                updater.main()
        write.assert_not_called()
        self.assertEqual(self.cask.read_text(encoding="utf-8"), CASK)

    def test_new_version_updates_after_archive_verification(self):
        with patch.object(updater, "github_release", return_value=release("3.10.0")), \
                patch.object(updater, "urlopen", return_value=io.BytesIO(ARCHIVE)) as download:
            updater.main()
        download.assert_called_once()
        updated = self.cask.read_text(encoding="utf-8")
        self.assertEqual(updater.pinned_values(updated), ("3.10.0", DIGEST))
        self.assertEqual(updater.FONT_PATTERN.findall(updated), FONTS)


if __name__ == "__main__":
    unittest.main()
