#!/usr/bin/env python3
"""Update the selected Noto fonts from a verified Nerd Fonts release."""

import hashlib
import json
import re
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

REPO = "ryanoasis/nerd-fonts"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
CASK = Path(__file__).resolve().parent.parent / "Casks/font-noto-nerd.rb"
TAG_PATTERN = re.compile(r"^v(\d+\.\d+\.\d+)$")
VERSION_PATTERN = re.compile(r'(?m)^  version "(\d+\.\d+\.\d+)"$')
SHA_PATTERN = re.compile(r'(?m)^  sha256 "([0-9a-f]{64})"$')
FONT_PATTERN = re.compile(r'(?m)^  font "([^"]+)"$')
ARCHIVE_NAME = "Noto.tar.xz"
CASK_URL = f'  url "https://github.com/{REPO}/releases/download/v#{{version}}/{ARCHIVE_NAME}"'
MAX_ASSET_BYTES = 200 * 1024 * 1024


def github_release():
    request = Request(API_URL, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "homebrew-xiaoxiao-font-updater",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def release_details(release):
    if release.get("draft") or release.get("prerelease"):
        raise ValueError("Latest release must not be a draft or prerelease")
    tag = release.get("tag_name", "")
    match = TAG_PATTERN.fullmatch(tag)
    if not match:
        raise ValueError(f"Unexpected release tag: {tag!r}")
    matching = [asset for asset in release.get("assets", [])
                if asset.get("name") == ARCHIVE_NAME]
    if len(matching) != 1:
        raise ValueError(f"Expected exactly one release asset named {ARCHIVE_NAME}")
    asset = matching[0]
    expected_url = f"https://github.com/{REPO}/releases/download/{tag}/{ARCHIVE_NAME}"
    if asset.get("browser_download_url") != expected_url:
        raise ValueError("Release asset URL does not match the expected repository and tag")
    digest = asset.get("digest", "")
    if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Release asset must publish a valid SHA-256 digest")
    size = asset.get("size")
    if type(size) is not int or not 0 < size <= MAX_ASSET_BYTES:
        raise ValueError("Release asset size is missing or exceeds the limit")
    return match.group(1), digest.removeprefix("sha256:"), expected_url, size


def pinned_values(cask):
    versions = VERSION_PATTERN.findall(cask)
    hashes = SHA_PATTERN.findall(cask)
    if len(versions) != 1 or len(hashes) != 1:
        raise ValueError("Expected exactly one pinned version and SHA-256 in cask")
    if cask.splitlines().count(CASK_URL) != 1:
        raise ValueError("Cask must use the version-pinned Noto.tar.xz URL")
    return versions[0], hashes[0]


def update_cask(cask, version, digest):
    pinned_values(cask)
    cask = VERSION_PATTERN.sub(lambda _: f'  version "{version}"', cask, count=1)
    return SHA_PATTERN.sub(lambda _: f'  sha256 "{digest}"', cask, count=1)


def verify_download(url, expected_digest, expected_size, fonts):
    request = Request(url, headers={"User-Agent": "homebrew-xiaoxiao-font-updater"})
    hasher = hashlib.sha256()
    count = 0
    with tempfile.TemporaryFile() as archive:
        with urlopen(request, timeout=60) as response:
            while block := response.read(1024 * 1024):
                count += len(block)
                if count > MAX_ASSET_BYTES or count > expected_size:
                    raise ValueError("Release download exceeds expected size")
                hasher.update(block)
                archive.write(block)
        if count != expected_size or hasher.hexdigest() != expected_digest:
            raise ValueError("Downloaded release does not match GitHub asset size and SHA-256")

        archive.seek(0)
        missing = set(fonts)
        # Read archive metadata only; never extract or execute downloaded files.
        with tarfile.open(fileobj=archive, mode="r|xz") as contents:
            for member in contents:
                if member.isfile():
                    missing.discard(member.name.removeprefix("./"))
        if missing:
            raise ValueError(f"Release archive is missing declared fonts: {', '.join(sorted(missing))}")


def main():
    original = CASK.read_text(encoding="utf-8")
    current, current_digest = pinned_values(original)
    fonts = FONT_PATTERN.findall(original)
    if not fonts:
        raise ValueError("Cask must declare at least one font")
    latest, latest_digest, url, size = release_details(github_release())
    if tuple(map(int, latest.split("."))) < tuple(map(int, current.split("."))):
        print(f"Skipping downgrade: pinned {current}, upstream latest {latest}")
        return
    if latest == current:
        if latest_digest != current_digest:
            raise ValueError("SHA-256 changed without a version bump; review manually")
        print(f"Already up to date: {current}")
        return

    verify_download(url, latest_digest, size, fonts)
    CASK.write_text(update_cask(original, latest, latest_digest), encoding="utf-8")
    print(f"Updated Noto font cask: {current} -> {latest} (verified SHA-256 and font paths)")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, tarfile.TarError) as exc:
        print(f"Cask update failed: {exc}", file=sys.stderr)
        sys.exit(1)
