"""Build the macOS disk image and portable zip from the PyInstaller app bundle.

Usage (on macOS, after scripts/package.py):
    uv run --no-sync scripts/package_macos.py --version 2.4.0 --arch arm64

Before packaging, the bundle is checked: it must contain code for the expected
architecture, every binary must run on MACOS_MINIMUM_VERSION, and its code
signature must be valid.
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_APP = PROJECT_DIR / "dist" / "PreWarning.app"
DEFAULT_OUTPUT_DIR = PROJECT_DIR / "dist" / "packages"

APP_NAME = "PreWarning"
# The name of the bundle PyInstaller builds, see prewarning.spec.
BUNDLE_NAME = f"{APP_NAME}.app"
# The executable inside Contents/MacOS, see prewarning.spec.
EXECUTABLE_NAME = "prewarning"

# The oldest macOS version the app supports. CI sets MACOSX_DEPLOYMENT_TARGET
# to the same value, so uv installs wheels that run on it.
MACOS_MINIMUM_VERSION = "12.0"

# The architectures, as macOS names them, and uv's matching --python-platform.
ARCHITECTURES = {
    "arm64": "aarch64-apple-darwin",
    "x86_64": "x86_64-apple-darwin",
}

# The first bytes of thin and universal Mach-O files, in both byte orders.
MACH_O_MAGICS = {
    bytes.fromhex(magic)
    for magic in (
        "feedface",
        "feedfacf",
        "cefaedfe",
        "cffaedfe",
        "cafebabe",
        "bebafeca",
    )
}

# The minimum macOS version in `otool -l` output: "minos" in LC_BUILD_VERSION,
# "version" in the older LC_VERSION_MIN_MACOSX.
_MINOS = re.compile(r"^\s*minos\s+(\d+(?:\.\d+)*)\s*$", re.MULTILINE)
_VERSION_MIN = re.compile(
    r"cmd LC_VERSION_MIN_MACOSX\s+cmdsize \d+\s+version (\d+(?:\.\d+)*)"
)


def version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def numeric_version(version: str) -> str:
    """Return the numeric part of a version, as Info.plist needs.

    "2.4.0-dev+abc1234" and "2.4.0.dev0+abc1234" become "2.4.0".
    """
    match = re.match(r"\d+(\.\d+){0,2}", version)
    if match is None:
        raise SystemExit(f"The version {version!r} does not start with a number")
    return match.group(0)


def package_names(version: str, arch: str) -> tuple[str, str]:
    """The file names of the disk image and the portable zip."""
    return (
        f"{APP_NAME}-{version}-macos-{arch}.dmg",
        f"prewarning-{version}-macos-{arch}.zip",
    )


def minimum_versions(otool_output: str) -> list[str]:
    """Return the minimum macOS versions in `otool -l` output."""
    return _MINOS.findall(otool_output) + _VERSION_MIN.findall(otool_output)


def is_mach_o(path: Path) -> bool:
    if not path.is_file() or path.is_symlink():
        return False
    with path.open("rb") as f:
        return f.read(4) in MACH_O_MAGICS


def run(args: list[str]) -> str:
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout


def check_architecture(app: Path, arch: str) -> None:
    executable = app / "Contents" / "MacOS" / EXECUTABLE_NAME
    archs = run(["lipo", "-archs", str(executable)]).split()
    if arch not in archs:
        raise SystemExit(f"{executable} is built for {archs}, not {arch}")


def check_minimum_versions(app: Path) -> None:
    """Fail if a binary in the bundle needs a newer macOS than the minimum."""
    minimum = version_tuple(MACOS_MINIMUM_VERSION)
    too_new = []
    for path in sorted(app.rglob("*")):
        if not is_mach_o(path):
            continue
        for found in minimum_versions(run(["otool", "-l", str(path)])):
            if version_tuple(found) > minimum:
                too_new.append(f"{path.relative_to(app)}: macOS {found}")
    if too_new:
        raise SystemExit(
            f"These binaries need a newer macOS than {MACOS_MINIMUM_VERSION}:\n  "
            + "\n  ".join(too_new[:20])
        )


def check_signature(app: Path) -> None:
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)


def build_dmg(app: Path, output: Path) -> None:
    """Build a disk image with the app and a link to /Applications."""
    with tempfile.TemporaryDirectory() as staging_name:
        staging = Path(staging_name)
        # ditto keeps the bundle's symlinks, permissions and signature.
        subprocess.run(["ditto", str(app), str(staging / BUNDLE_NAME)], check=True)
        (staging / "Applications").symlink_to("/Applications")
        output.unlink(missing_ok=True)
        subprocess.run(
            [
                "hdiutil",
                "create",
                "-volname",
                APP_NAME,
                "-srcfolder",
                str(staging),
                "-fs",
                "HFS+",
                "-format",
                "UDZO",
                str(output),
            ],
            check=True,
        )


def build_zip(app: Path, output: Path) -> None:
    """Build the portable zip; ditto keeps symlinks and permissions."""
    output.unlink(missing_ok=True)
    subprocess.run(
        ["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(app), str(output)],
        check=True,
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True, help="the package version")
    parser.add_argument("--arch", required=True, choices=sorted(ARCHITECTURES))
    parser.add_argument("--app", type=Path, default=DEFAULT_APP)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args(argv)


def main(argv: list[str]) -> None:
    args = parse_args(argv)
    if sys.platform != "darwin" or shutil.which("hdiutil") is None:
        raise SystemExit("Building the macOS packages needs macOS")
    if not args.app.is_dir():
        raise SystemExit(f"{args.app} not found; run scripts/package.py first")

    check_architecture(args.app, args.arch)
    check_minimum_versions(args.app)
    check_signature(args.app)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    dmg_name, zip_name = package_names(args.version, args.arch)
    build_dmg(args.app, args.output_dir / dmg_name)
    build_zip(args.app, args.output_dir / zip_name)
    for name in (dmg_name, zip_name):
        print(f"Built {args.output_dir / name}")


if __name__ == "__main__":
    main(sys.argv[1:])
