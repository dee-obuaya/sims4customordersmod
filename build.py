r"""
Compile the mod with Python 3.7 and package it as a .ts4script
straight into the Sims 4 Mods folder.

Close the game first, then run from the project folder:
    py -3.7 build.py
"""
import compileall
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

MOD_FILE_NAME = "DeeSimmer_CustomOrders.ts4script"
SRC = Path(__file__).resolve().parent / "src"
MODS = Path.home() / "Documents" / "Electronic Arts" / "The Sims 4" / "Mods"


def main():
    if sys.version_info[:2] != (3, 7):
        sys.exit("Run this with Python 3.7:  py -3.7 build.py")
    if not MODS.is_dir():
        sys.exit("Mods folder not found at %s\nEdit MODS at the top of build.py." % MODS)

    with tempfile.TemporaryDirectory() as tmp:
        build = Path(tmp) / "src"
        shutil.copytree(str(SRC), str(build), ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        # legacy=True puts each .pyc next to its .py, which is the layout the game expects.
        # ddir="" records clean relative paths (e.g. "DeeSimmer_custom_orders/safety.py")
        # in the compiled files, instead of this PC's temp folder and Windows username.
        # Error reports stay readable and private for every player.
        if not compileall.compile_dir(str(build), ddir="", legacy=True, quiet=1):
            sys.exit("Compile failed; see the errors above.")

        out = MODS / MOD_FILE_NAME
        with zipfile.ZipFile(str(out), "w", zipfile.ZIP_DEFLATED) as zf:
            for pyc in sorted(build.rglob("*.pyc")):
                zf.write(str(pyc), pyc.relative_to(build).as_posix())

    print("Built %s" % out)


if __name__ == "__main__":
    main()