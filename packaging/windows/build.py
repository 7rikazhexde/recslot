"""Build the Windows installer: recslot-Setup-X.Y.Z.exe.

The app folder holds the official embeddable Python from python.org, the locked packages,
recslot and the Flet desktop client, each as ordinary files. It is not a packed executable:
nothing is unpacked at start, and the process that sends the hotkeys is python.org's signed
pythonw.exe.

    uv run python packaging/windows/build.py [--app-only]

``--app-only`` stops before Inno Setup; the app in build/installer/app then starts with
``python\\pythonw.exe recslot-gui.pyw``.
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BUILD = ROOT / "build" / "installer"
APP = BUILD / "app"
DIST = ROOT / "dist"

PYTHON_VERSION = "3.14.11"
PYTHON_URL = (
    f"https://www.python.org/ftp/python/{PYTHON_VERSION}/"
    f"python-{PYTHON_VERSION}-embeddable-amd64.zip"
)
# From https://www.python.org/ftp/python/<version>/windows-<version>.json
PYTHON_SHA256 = "516a66eb4ac3e0ae7d3ec16ae637f7857b4e7e50bfd7655a66a3c483cfbc8c47"

# The client must match the flet package in uv.lock. The digest is on the release page:
# gh api repos/flet-dev/flet/releases/tags/v<version>
FLET_VERSION = "1.1.4"
FLET_URL = f"https://github.com/flet-dev/flet/releases/download/v{FLET_VERSION}/flet-windows.zip"
FLET_SHA256 = "f0bfde08366ba8995b3a5048a29c7af5703bb17e0ef99ee8537be799adc62448"


def run(*command: str | Path) -> str:
    result = subprocess.run(
        [str(part) for part in command], cwd=ROOT, stdout=subprocess.PIPE, text=True
    )
    if result.returncode != 0:
        sys.exit(f"failed ({result.returncode}): {' '.join(map(str, command))}\n{result.stdout}")
    return result.stdout


def download(url: str, sha256: str) -> Path:
    """Fetch ``url`` once into build/installer/downloads and check its digest."""
    target = BUILD / "downloads" / f"{sha256[:12]}-{url.rsplit('/', 1)[1]}"
    if not target.is_file():
        print(f"downloading {url}")
        target.parent.mkdir(parents=True, exist_ok=True)
        # curl.exe is part of Windows. Python's own HTTPS fails on PCs where an antivirus
        # product hooks OpenSSL ("OPENSSL_Uplink: no OPENSSL_Applink").
        curl = Path(os.environ["SYSTEMROOT"]) / "System32" / "curl.exe"
        run(curl, "--fail", "--silent", "--show-error", "--location", "--output", target, url)
    actual = hashlib.sha256(target.read_bytes()).hexdigest()
    if actual != sha256:
        target.unlink()
        sys.exit(f"wrong SHA-256 for {url}\n  expected {sha256}\n  got      {actual}")
    return target


def locked_version(package: str) -> str:
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    return next(p["version"] for p in lock["package"] if p["name"] == package)


def assemble() -> None:
    if locked_version("flet") != FLET_VERSION:
        sys.exit(
            f"uv.lock has flet {locked_version('flet')}, but build.py bundles the client of "
            f"{FLET_VERSION}: update FLET_VERSION and FLET_SHA256."
        )
    if APP.exists():
        shutil.rmtree(APP)
    python = APP / "python"
    with zipfile.ZipFile(download(PYTHON_URL, PYTHON_SHA256)) as archive:
        archive.extractall(python)
    # The ._pth file is the whole import path of an embeddable Python. It also makes it
    # ignore PYTHONPATH, the registry and the user's own site-packages.
    pth = next(python.glob("python*._pth"))
    pth.write_text(f"{pth.stem}.zip\n.\nLib\\site-packages\n", encoding="ascii")

    site = python / "Lib" / "site-packages"
    requirements = BUILD / "requirements.txt"
    run(
        "uv", "export", "--frozen", "--quiet", "--no-dev", "--extra", "gui",
        "--no-emit-project", "--output-file", requirements,
    )  # fmt: skip
    install = (
        "uv", "pip", "install", "--quiet", "--target", site, "--no-deps",
        "--python-version", PYTHON_VERSION.rpartition(".")[0],
        "--python-platform", "x86_64-pc-windows-msvc", "--only-binary", ":all:",
    )  # fmt: skip
    run(*install, "--require-hashes", "-r", requirements)
    wheels = BUILD / "wheel"
    if wheels.exists():
        shutil.rmtree(wheels)
    run("uv", "build", "--quiet", "--wheel", "--out-dir", wheels)
    run(*install, next(wheels.glob("recslot-*.whl")))
    # Console launchers point at the Python that installed them, so they would not work here.
    shutil.rmtree(site / "bin", ignore_errors=True)
    shutil.rmtree(site / "Scripts", ignore_errors=True)
    # Compile now, with hashes instead of timestamps, so that the app does not write into
    # its own folder.
    run(
        python / "python.exe", "-m", "compileall", "-q", "--invalidation-mode",
        "unchecked-hash", site,
    )  # fmt: skip

    with zipfile.ZipFile(download(FLET_URL, FLET_SHA256)) as archive:
        archive.extractall(BUILD / "client")
    (APP / "flet").mkdir()
    shutil.copytree(BUILD / "client" / "flet", APP / "flet", dirs_exist_ok=True)
    shutil.rmtree(BUILD / "client")

    shutil.copytree(HERE / "licenses", APP / "licenses")
    shutil.copy2(ROOT / "LICENSE", APP / "LICENSE.txt")
    shutil.copy2(ROOT / "src" / "recslot" / "gui" / "assets" / "recslot.ico", APP)
    shutil.copy2(HERE / "recslot-gui.pyw", APP)


def find_iscc() -> str:
    folders = [
        os.path.join(os.environ.get("PROGRAMFILES(X86)", ""), "Inno Setup 6"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6"),
    ]
    found = shutil.which("iscc") or shutil.which("iscc", path=os.pathsep.join(folders))
    if not found:
        sys.exit("Inno Setup 6 was not found: winget install JRSoftware.InnoSetup")
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Windows installer.")
    parser.add_argument("--app-only", action="store_true", help="stop before Inno Setup")
    args = parser.parse_args()

    version = run("uv", "version", "--short").strip()
    assemble()
    shown = run(APP / "python" / "python.exe", "-m", "recslot", "--version").strip()
    if shown != f"recslot {version}":
        sys.exit(f"the bundled app reports {shown!r}, expected recslot {version}")
    print(f"assembled {APP} ({shown}, Python {PYTHON_VERSION}, Flet {FLET_VERSION})")
    if args.app_only:
        return

    run(
        find_iscc(), "/Qp", f"/DAppVersion={version}", f"/DSourceDir={APP}",
        f"/DOutputDir={DIST}", HERE / "recslot.iss",
    )  # fmt: skip
    setup = DIST / f"recslot-Setup-{version}.exe"
    digest = hashlib.sha256(setup.read_bytes()).hexdigest()
    setup.with_name(f"{setup.name}.sha256").write_text(
        f"{digest}  {setup.name}\n", encoding="ascii", newline="\n"
    )
    print(f"built {setup} ({setup.stat().st_size / 1e6:.0f} MB)\nSHA-256 {digest}")


if __name__ == "__main__":
    main()
