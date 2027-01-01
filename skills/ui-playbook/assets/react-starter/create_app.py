"""Sets up a React 19 starter in an empty folder.

Use: python -B create_app.py <target folder>
The cottoncandy code (MIT) comes from the zip beside this script; only installing the libraries needs the network.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

# Source: https://github.com/stochastichimp/cottoncandy
COMMIT = "bcd3fa386441493f1c19be9f73cf3be8f0971bcb"
SHA256 = "0bf4a8c337a1e108cf86e4826e5f4d66c2f87e39d216d574c14fcb297f08a665"
HERE = Path(__file__).resolve().parent
ZIP = HERE / f"cottoncandy-{COMMIT[:7]}.zip"
HIDDEN = 0x08000000 if os.name == "nt" else 0  # no command window


def run(args, cwd):
    r = subprocess.run(args, cwd=cwd, creationflags=HIDDEN, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"ERROR while running {' '.join(map(str, args))}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    dest = Path(sys.argv[1]).resolve()
    if dest.exists() and any(dest.iterdir()):
        sys.exit(f"{dest} is not empty. Choose another folder.")
    npm = shutil.which("npm") or sys.exit("npm is not installed.")
    if hashlib.sha256(ZIP.read_bytes()).hexdigest() != SHA256:
        sys.exit(f"{ZIP.name} does not match its checksum. Get the right file first.")

    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP) as z:
        z.extractall(dest)
    shutil.copytree(HERE / "template", dest, dirs_exist_ok=True)
    run([npm, "ci", "--ignore-scripts", "--no-fund", "--no-audit"], dest)
    print(f"Done: {dest}\nNext: npm run typecheck, npm run build, npm run dev")


if __name__ == "__main__":
    main()
