"""Publish the checksum-pinned fleet firmware after verifying downloaded draft assets."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import zipfile

from fleet_release_support import sha, verify_firmware
from release_safety import check_directory

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.5.0rc2"
TAG = "fleet-v" + VERSION
NAME = "TeleRC-Fleet-LoRa-v" + VERSION + ".zip"
COMMIT = "05046eb954d3dcef90b7218d133c934e51ae275d"
PACKAGE_SHA = "ff0716d7cb91f8ede20b8474c98d1cb6b1d58d39e7d10d3fdb3d09bf5532daf4"
REQUIRED = {NAME, "BUILD_REPORT.json", "README.md", "SHA256SUMS.txt"}


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True)


def validate(folder):
    folder = Path(folder)
    if {p.name for p in folder.iterdir()} != REQUIRED:
        raise ValueError("Missing or unexpected firmware release assets")
    check_directory(folder)
    if sha(folder / NAME) != PACKAGE_SHA:
        raise ValueError("Firmware differs from the reviewed build")
    verify_firmware(folder / NAME, COMMIT, name=NAME, version=VERSION)
    with zipfile.ZipFile(folder / NAME) as archive:
        report = archive.read(NAME[:-4] + "/BUILD_REPORT.json")
    if report != (folder / "BUILD_REPORT.json").read_bytes():
        raise ValueError("External build report differs from the firmware package")
    rows = (folder / "SHA256SUMS.txt").read_text().splitlines()
    listed = dict(row.split("  ", 1)[::-1] for row in rows)
    actual = {p.name: sha(p) for p in folder.iterdir() if p.name != "SHA256SUMS.txt"}
    if len(rows) != len(listed) or listed != actual:
        raise ValueError("Release checksum manifest differs from the assets")


def stage():
    folder = ROOT / "fleet-release"
    folder.mkdir()
    for name in (NAME, "BUILD_REPORT.json"):
        shutil.copyfile(ROOT / "incoming" / name, folder / name)
    shutil.copyfile(ROOT / "docs/releases" / (TAG + ".md"), folder / "README.md")
    (folder / "SHA256SUMS.txt").write_text(
        "".join(sha(p) + "  " + p.name + "\n" for p in sorted(folder.iterdir()))
    )
    validate(folder)
    return folder


def find_release(repo):
    releases = json.loads(gh("api", f"repos/{repo}/releases?per_page=100"))
    return next((r for r in releases if r["tag_name"] == TAG), None)


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    folder = stage()
    release = find_release(repo)
    if release is None:
        gh(
            "release", "create", TAG, "--repo", repo, "--target", COMMIT,
            "--draft", "--prerelease", "--latest=false",
            "--title", "TeleRC Fleet LoRa v0.5.0rc2 — Automatic route recovery",
            "--notes-file", str(folder / "README.md"),
            *[str(p) for p in sorted(folder.iterdir())],
        )
        # GitHub's list endpoint can lag behind successful creation.
        for attempt in range(10):
            release = find_release(repo)
            if release is not None:
                break
            time.sleep(2)
        if release is None:
            raise RuntimeError("Draft uploaded but not visible yet. Rerun to finish verification.")
    if not release["draft"]:
        raise ValueError("Refusing to replace an existing published firmware release")
    expected = {p.name: sha(p) for p in folder.iterdir()}
    if (not release["draft"] or release["target_commitish"] != COMMIT
            or len(release["assets"]) != len(expected)
            or {a["name"] for a in release["assets"]} != set(expected)):
        raise ValueError("Draft release source or assets differ")
    with tempfile.TemporaryDirectory() as temporary:
        for asset in release["assets"]:
            if (asset["state"] != "uploaded"
                    or asset.get("digest") != "sha256:" + expected[asset["name"]]):
                raise ValueError("Uploaded asset digest mismatch")
            path = Path(temporary) / asset["name"]
            with path.open("wb") as stream:
                subprocess.run(
                    ["gh", "api", f"repos/{repo}/releases/assets/{asset['id']}",
                     "-H", "Accept: application/octet-stream"],
                    stdout=stream, check=True,
                )
            if sha(path) != expected[asset["name"]]:
                raise ValueError("Downloaded asset digest mismatch")
        validate(temporary)
    gh(
        "api", "--method", "PATCH", f"repos/{repo}/releases/{release['id']}",
        "-F", "draft=false", "-F", "prerelease=true", "-f", "make_latest=false",
    )
    published = json.loads(gh("api", f"repos/{repo}/releases/{release['id']}"))
    if published["draft"] or not published["prerelease"] or published["target_commitish"] != COMMIT:
        raise ValueError("Published firmware identity differs")
    print("Published verified firmware:", published["html_url"])


if __name__ == "__main__":
    main()
