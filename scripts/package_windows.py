"""Build the Windows installers from the PyInstaller output.

Usage:
    uv run scripts/package_windows.py --version 2.4.0 --iscc "C:\\...\\ISCC.exe"

Run scripts/package.py first. CI installs the tools; see
.github/workflows/ci.yml.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
PACKAGING_DIR = PROJECT_DIR / "packaging" / "windows"
INNO_SCRIPT = PACKAGING_DIR / "prewarning.iss"
STAGING_DIR = PROJECT_DIR / "build" / "windows"
DEFAULT_APP_DIR = PROJECT_DIR / "dist" / "prewarning"
DEFAULT_OUTPUT_DIR = PROJECT_DIR / "dist" / "packages"

EXECUTABLE_NAME = "prewarning.exe"
# The folder inside the staging directory that the installers package.
STAGED_APP_DIR_NAME = "prewarning"
# The folder PyInstaller 6 puts the bundled resources in.
RESOURCES_DIR_NAME = "_internal"
# A bundled file that identifies the resources folder.
BUNDLED_CONFIG_FILE = Path("config", "prewarning.ini")

# Must match utils.app_dirs.INSTALLED_MARKER_NAME. Not imported, because that
# would import the application package.
INSTALLED_MARKER_NAME = "installed.flag"

FORMAT_EXE = "exe"
FORMATS = (FORMAT_EXE,)


def numeric_version(version: str) -> str:
    """Return the numeric part of a version, as Windows version fields need.

    "2.4.0-dev+abc1234" becomes "2.4.0".
    """
    match = re.match(r"\d+(\.\d+){0,3}", version)
    if match is None:
        raise SystemExit(f"The version {version!r} does not start with a number")
    return match.group(0)


def find_resources_dir(app_dir: Path) -> Path:
    """Return the directory holding the bundled resources.

    PyInstaller 6 puts them in _internal; the marker must go next to them,
    because that is where the application looks for it.
    """
    for candidate in (app_dir / RESOURCES_DIR_NAME, app_dir):
        if (candidate / BUNDLED_CONFIG_FILE).is_file():
            return candidate
    raise SystemExit(f"No bundled {BUNDLED_CONFIG_FILE.as_posix()} found in {app_dir}")


def stage_app(app_dir: Path, staging_dir: Path) -> Path:
    """Copy the PyInstaller output and mark the copy as installed."""
    if not (app_dir / EXECUTABLE_NAME).is_file():
        raise SystemExit(f"{app_dir / EXECUTABLE_NAME} not found")
    target = staging_dir / STAGED_APP_DIR_NAME
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(app_dir, target)
    (find_resources_dir(target) / INSTALLED_MARKER_NAME).touch()
    return target


def inno_defines(staged_app: Path, version: str, output_dir: Path) -> dict[str, str]:
    """The preprocessor defines that prewarning.iss requires."""
    return {
        "AppVersion": version,
        "AppVersionNumeric": numeric_version(version),
        "StagingDir": str(staged_app),
        "OutputDir": str(output_dir),
        "ProjectDir": str(PROJECT_DIR),
    }


def build_exe(iscc: Path, staged_app: Path, version: str, output_dir: Path) -> None:
    defines = inno_defines(staged_app, version, output_dir)
    subprocess.run(
        [
            str(iscc),
            "/Q",  # quiet: only print errors
            *(f"/D{name}={value}" for name, value in defines.items()),
            str(INNO_SCRIPT),
        ],
        check=True,
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True, help="the package version")
    parser.add_argument(
        "--app-dir",
        type=Path,
        default=DEFAULT_APP_DIR,
        help="the PyInstaller output directory",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument(
        "--formats",
        default=",".join(FORMATS),
        help=f"comma-separated subset of {', '.join(FORMATS)}",
    )
    parser.add_argument("--iscc", type=Path, help="path to the Inno Setup ISCC.exe")
    args = parser.parse_args(argv)
    args.formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    unknown = set(args.formats) - set(FORMATS)
    if unknown:
        parser.error(f"unknown formats: {', '.join(sorted(unknown))}")
    if FORMAT_EXE in args.formats and args.iscc is None:
        parser.error(f"--iscc is required for {FORMAT_EXE}")
    return args


def main(argv: list[str]) -> None:
    args = parse_args(argv)
    args.output_dir = args.output_dir.resolve()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    staged_app = stage_app(args.app_dir, STAGING_DIR)

    if FORMAT_EXE in args.formats:
        build_exe(args.iscc, staged_app, args.version, args.output_dir)

    for package in sorted(args.output_dir.iterdir()):
        print(f"Built {package}")


if __name__ == "__main__":
    main(sys.argv[1:])
