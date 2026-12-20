"""Build the Linux packages (AppImage, .deb, .rpm, Arch) from the PyInstaller output.

Usage:
    uv run scripts/package_linux.py --version 2.4.0 \\
        --nfpm /path/to/nfpm \\
        --appimagetool /path/to/appimagetool-x86_64.AppImage \\
        --appimage-runtime /path/to/runtime-x86_64

Run scripts/package.py first. The tools are downloaded by CI; see
.github/workflows/ci.yml for the pinned versions.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
PACKAGING_DIR = PROJECT_DIR / "packaging" / "linux"
NFPM_CONFIG = PACKAGING_DIR / "nfpm.yaml"
# nfpm.yaml reads the staged application from here.
STAGING_DIR = PROJECT_DIR / "build" / "linux"

APP_ID = "se.croister.PreWarning"
EXECUTABLE_NAME = "prewarning"

# Must match utils.app_dirs.INSTALLED_MARKER_NAME. Not imported, because that
# would import the application package.
INSTALLED_MARKER_NAME = "installed.flag"

FORMATS = ("appimage", "deb", "rpm", "archlinux")
NFPM_FORMATS = ("deb", "rpm", "archlinux")

APPRUN = """#!/bin/sh
# Start PreWarning from inside the mounted AppImage.
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/prewarning/prewarning" "$@"
"""


def find_resources_dir(app_dir: Path) -> Path:
    """Return the directory holding the bundled resources.

    PyInstaller 6 puts them in _internal; the marker must go next to them,
    because that is where the application looks for it.
    """
    for candidate in (app_dir / "_internal", app_dir):
        if (candidate / "config" / "prewarning.ini").is_file():
            return candidate
    raise SystemExit(f"No bundled config/prewarning.ini found in {app_dir}")


# Absolute library search paths that may appear in bundled libraries.
ALLOWED_RUNPATH_PREFIXES = ("$ORIGIN", "/usr/lib", "/lib")


def find_bad_runpaths(app_dir: Path) -> list[str]:
    """Return bundled libraries whose RPATH/RUNPATH points outside the bundle
    and the system library directories, such as the build machine's Python.
    """
    readelf = shutil.which("readelf")
    if readelf is None:
        raise SystemExit("readelf (binutils) is needed to check the bundle")
    bad = []
    for path in sorted(app_dir.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        if path.name != EXECUTABLE_NAME and ".so" not in path.name:
            continue
        result = subprocess.run(
            [readelf, "-d", str(path)], capture_output=True, text=True, check=False
        )
        bad.extend(
            f"{path.relative_to(app_dir)}: {entry}"
            for entry in parse_runpaths(result.stdout)
            if not entry.startswith(ALLOWED_RUNPATH_PREFIXES)
        )
    return bad


def parse_runpaths(readelf_output: str) -> list[str]:
    """Return the RPATH and RUNPATH entries from `readelf -d` output."""
    entries = []
    for line in readelf_output.splitlines():
        if "(RPATH)" in line or "(RUNPATH)" in line:
            start, end = line.find("["), line.rfind("]")
            if 0 <= start < end:
                entries.extend(e for e in line[start + 1 : end].split(":") if e)
    return entries


def stage_app(app_dir: Path, staging_dir: Path) -> Path:
    """Copy the PyInstaller output and mark the copy as installed."""
    target = staging_dir / "prewarning"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(app_dir, target, symlinks=True)
    (find_resources_dir(target) / INSTALLED_MARKER_NAME).touch()
    if not os.access(target / EXECUTABLE_NAME, os.X_OK):
        raise SystemExit(f"{target / EXECUTABLE_NAME} is not executable")
    return target


def archlinux_version(version: str) -> str:
    """Convert a semantic version to an Arch Linux pkgver.

    pkgver may not contain hyphens, and nfpm drops the pre-release part for
    Arch packages, so a development build would claim to be the release.
    "2.4.0-dev+abc1234" becomes "2.4.0dev_abc1234", which pacman sorts
    before "2.4.0".
    """
    return version.replace("-", "").replace("+", "_")


def nfpm_config_for(packager: str) -> Path:
    """Return the nfpm config to use for a packager.

    The Arch package gets a copy that uses the version as given, because the
    semver schema loses the pre-release part there.
    """
    if packager != "archlinux":
        return NFPM_CONFIG
    config = STAGING_DIR / "nfpm-archlinux.yaml"
    text = NFPM_CONFIG.read_text()
    if "version_schema: semver\n" not in text:
        raise SystemExit(f"{NFPM_CONFIG} must set version_schema: semver")
    config.write_text(
        text.replace("version_schema: semver\n", "version_schema: none\n")
    )
    return config


def build_nfpm(packager: str, nfpm: Path, version: str, output_dir: Path) -> None:
    if packager == "archlinux":
        version = archlinux_version(version)
    env = dict(os.environ, PACKAGE_VERSION=version)
    subprocess.run(
        [
            str(nfpm),
            "package",
            "--config",
            str(nfpm_config_for(packager)),
            "--packager",
            packager,
            "--target",
            f"{output_dir}{os.sep}",
        ],
        cwd=PROJECT_DIR,
        env=env,
        check=True,
    )


def build_appdir(staged_app: Path, appdir: Path) -> None:
    """Lay out the AppDir that appimagetool turns into an AppImage."""
    if appdir.exists():
        shutil.rmtree(appdir)
    lib_dir = appdir / "usr" / "lib" / "prewarning"
    lib_dir.parent.mkdir(parents=True)
    shutil.copytree(staged_app, lib_dir, symlinks=True)

    share = appdir / "usr" / "share"
    shutil.copytree(PACKAGING_DIR / "icons", share / "icons")
    (share / "applications").mkdir(parents=True)
    shutil.copy2(
        PACKAGING_DIR / f"{APP_ID}.desktop",
        share / "applications" / f"{APP_ID}.desktop",
    )
    (share / "metainfo").mkdir(parents=True)
    shutil.copy2(
        PACKAGING_DIR / f"{APP_ID}.metainfo.xml",
        share / "metainfo" / f"{APP_ID}.appdata.xml",
    )

    # appimagetool needs the desktop entry and the icon at the top level.
    shutil.copy2(PACKAGING_DIR / f"{APP_ID}.desktop", appdir / f"{APP_ID}.desktop")
    icon = PACKAGING_DIR / "icons" / "hicolor" / "256x256" / "apps" / f"{APP_ID}.png"
    shutil.copy2(icon, appdir / f"{APP_ID}.png")
    (appdir / ".DirIcon").symlink_to(f"{APP_ID}.png")

    apprun = appdir / "AppRun"
    apprun.write_text(APPRUN)
    apprun.chmod(0o755)


def build_appimage(
    appimagetool: Path,
    runtime: Path,
    staged_app: Path,
    staging_dir: Path,
    version: str,
    output_dir: Path,
) -> None:
    appdir = staging_dir / "PreWarning.AppDir"
    build_appdir(staged_app, appdir)
    output = output_dir / f"PreWarning-{version}-x86_64.AppImage"
    # APPIMAGE_EXTRACT_AND_RUN lets appimagetool (itself an AppImage) run
    # without FUSE, which CI runners and containers do not have.
    env = dict(os.environ, ARCH="x86_64", APPIMAGE_EXTRACT_AND_RUN="1")
    subprocess.run(
        [
            str(appimagetool),
            "--runtime-file",
            str(runtime),
            "--no-appstream",
            str(appdir),
            str(output),
        ],
        cwd=staging_dir,
        env=env,
        check=True,
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True, help="the package version")
    parser.add_argument(
        "--app-dir",
        type=Path,
        default=PROJECT_DIR / "dist" / "prewarning",
        help="the PyInstaller output directory",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=PROJECT_DIR / "dist" / "packages"
    )
    parser.add_argument(
        "--formats",
        default=",".join(FORMATS),
        help=f"comma-separated subset of {', '.join(FORMATS)}",
    )
    parser.add_argument("--nfpm", type=Path, help="path to nfpm (deb, rpm, archlinux)")
    parser.add_argument("--appimagetool", type=Path, help="path to appimagetool")
    parser.add_argument(
        "--appimage-runtime", type=Path, help="path to the AppImage type2 runtime"
    )
    args = parser.parse_args(argv)
    args.formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    unknown = set(args.formats) - set(FORMATS)
    if unknown:
        parser.error(f"unknown formats: {', '.join(sorted(unknown))}")
    if set(NFPM_FORMATS) & set(args.formats) and args.nfpm is None:
        parser.error("--nfpm is required for deb, rpm and archlinux")
    if "appimage" in args.formats and (
        args.appimagetool is None or args.appimage_runtime is None
    ):
        parser.error("--appimagetool and --appimage-runtime are required for appimage")
    return args


def main(argv: list[str]) -> None:
    args = parse_args(argv)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    staged_app = stage_app(args.app_dir, STAGING_DIR)
    bad_runpaths = find_bad_runpaths(staged_app)
    if bad_runpaths:
        raise SystemExit(
            "Bundled libraries search for libraries outside the bundle:\n  "
            + "\n  ".join(bad_runpaths[:20])
        )

    for packager in NFPM_FORMATS:
        if packager in args.formats:
            build_nfpm(packager, args.nfpm, args.version, args.output_dir)
    if "appimage" in args.formats:
        build_appimage(
            args.appimagetool,
            args.appimage_runtime,
            staged_app,
            STAGING_DIR,
            args.version,
            args.output_dir,
        )

    for package in sorted(args.output_dir.iterdir()):
        print(f"Built {package}")


if __name__ == "__main__":
    main(sys.argv[1:])
