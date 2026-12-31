"""Verify the live installer linked by both generated website pages.

Requires authenticated GitHub CLI network access. Downloads into a disposable
directory, compares GitHub's asset digest, then removes the temporary copy.
"""
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "infler6/sorting-machine"


class Downloads(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "a" and "data-download" in values:
            self.urls.append(values.get("href"))


def main() -> None:
    source = (ROOT / "src" / "sorting_machine.py").read_text(encoding="utf-8")
    version = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', source, re.MULTILINE).group(1)
    tag = f"v{version}"
    release = json.loads(subprocess.check_output(
        ["gh", "release", "view", tag, "--repo", REPOSITORY,
         "--json", "tagName,assets,isDraft,isPrerelease"], text=True))
    if release["isDraft"] or release["isPrerelease"]:
        raise RuntimeError("Website target is not a public stable release")
    asset = next(item for item in release["assets"]
                 if item["name"] == "Sorting-Machine-Setup.exe")
    for name in ("index.html", "indexupdatedsrmachine3.html"):
        parser = Downloads()
        parser.feed((ROOT / name).read_text(encoding="utf-8"))
        if parser.urls != [asset["url"], asset["url"]]:
            raise RuntimeError(f"{name} does not point both buttons at {asset['url']}")
    with tempfile.TemporaryDirectory(prefix="sorting-machine-release-") as location:
        subprocess.run(["gh", "release", "download", tag, "--repo", REPOSITORY,
                        "--pattern", asset["name"], "--dir", location], check=True)
        downloaded = Path(location) / asset["name"]
        with downloaded.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        if digest != asset["digest"].split(":", 1)[1]:
            raise RuntimeError("Downloaded installer checksum differs from release metadata")
        if downloaded.stat().st_size != asset["size"]:
            raise RuntimeError("Downloaded installer size differs from release metadata")
        print(f"Both website pages target {tag}; downloaded {asset['size']} bytes; SHA-256 {digest}")


if __name__ == "__main__":
    main()
