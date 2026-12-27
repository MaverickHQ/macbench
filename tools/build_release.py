"""Recreate the two wheels and the aggregate study without any lab history."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from package import VERSION, build

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "studies" / "cascade"
MEMBERS = (
    "README.md", "SHA256SUMS", "article.md", "replay.py", "report.csv",
    "report.md", "summary.json",
)
PINS = ROOT / "docs" / (VERSION + ".sha256")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_checked(folder):
    pins = {name: value for value, name in
            (line.split() for line in PINS.read_text().splitlines())}
    files = [build(role, folder) for role in ("reader", "operator")]
    archive = folder / "MacBench-Cascade-study.zip"
    with zipfile.ZipFile(archive, "x") as output:
        for name in sorted(MEMBERS):
            source = STUDY / name
            if source.is_symlink() or source.resolve() != source:
                raise ValueError("Unexpected study link")
            output.writestr(zipfile.ZipInfo(name), source.read_bytes())
    files.append(archive)
    if {p.name: sha(p) for p in files} != pins:
        raise ValueError("Release bytes differ from " + PINS.name)

    # Exercise the exact archive in a clean directory before exporting anything.
    with tempfile.TemporaryDirectory() as extract:
        with zipfile.ZipFile(archive) as saved:
            saved.extractall(extract)
        subprocess.run([sys.executable, "-IB", "replay.py"], cwd=extract,
                       check=True, stdout=subprocess.DEVNULL, timeout=15)
        for name in ("report.csv", "report.md"):
            if (Path(extract) / "out" / name).read_bytes() != (STUDY / name).read_bytes():
                raise ValueError("Replayed report changed")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify in temporary storage only")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        files = build_checked(Path(work).resolve())
        for item in files:
            print(sha(item), item.name)
        if not args.check:
            dest = ROOT / "dist"
            if dest.is_symlink():
                raise ValueError("Refusing a linked destination")
            dest.mkdir(exist_ok=True)
            for source in [*files, PINS]:
                path = dest / source.name
                if path.is_symlink() or (path.exists() and sha(source) != sha(path)):
                    raise ValueError("Refusing to replace " + path.name)
                if not path.exists():
                    with path.open("xb") as handle:
                        handle.write(source.read_bytes())
            print("Verified files in dist/")


if __name__ == "__main__":
    main()
