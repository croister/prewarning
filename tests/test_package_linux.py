import importlib.util
import os
from pathlib import Path

import pytest

from utils import app_dirs, app_id

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "package_linux.py"
_spec = importlib.util.spec_from_file_location("package_linux", _SCRIPT)
assert _spec is not None and _spec.loader is not None
package_linux = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(package_linux)


@pytest.fixture
def pyinstaller_output(tmp_path) -> Path:
    """A minimal PyInstaller 6 onedir layout."""
    app = tmp_path / "dist" / "prewarning"
    internal = app / "_internal"
    (internal / "config").mkdir(parents=True)
    (internal / "config" / "prewarning.ini").write_text("[Common]\n")
    executable = app / "prewarning"
    executable.write_text("#!/bin/sh\n")
    executable.chmod(0o755)
    return app


def test_constants_match_the_application():
    assert package_linux.APP_ID == app_id.APP_ID
    assert package_linux.INSTALLED_MARKER_NAME == app_dirs.INSTALLED_MARKER_NAME


def test_marker_goes_next_to_the_bundled_resources(pyinstaller_output, tmp_path):
    staged = package_linux.stage_app(pyinstaller_output, tmp_path / "staging")
    assert (staged / "_internal" / app_dirs.INSTALLED_MARKER_NAME).is_file()
    assert not (staged / app_dirs.INSTALLED_MARKER_NAME).exists()


def test_staging_leaves_the_pyinstaller_output_unchanged(pyinstaller_output, tmp_path):
    package_linux.stage_app(pyinstaller_output, tmp_path / "staging")
    marker = pyinstaller_output / "_internal" / app_dirs.INSTALLED_MARKER_NAME
    assert not marker.exists()


def test_staging_keeps_the_executable_bit(pyinstaller_output, tmp_path):
    staged = package_linux.stage_app(pyinstaller_output, tmp_path / "staging")
    assert os.access(staged / "prewarning", os.X_OK)


def test_staging_rejects_output_without_bundled_config(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(SystemExit):
        package_linux.stage_app(empty, tmp_path / "staging")


def test_appdir_layout(pyinstaller_output, tmp_path):
    staged = package_linux.stage_app(pyinstaller_output, tmp_path / "staging")
    appdir = tmp_path / "PreWarning.AppDir"
    package_linux.build_appdir(staged, appdir)

    assert os.access(appdir / "AppRun", os.X_OK)
    assert "usr/lib/prewarning/prewarning" in (appdir / "AppRun").read_text()
    assert (appdir / "usr" / "lib" / "prewarning" / "prewarning").is_file()
    marker = appdir / "usr/lib/prewarning/_internal" / app_dirs.INSTALLED_MARKER_NAME
    assert marker.is_file()
    # appimagetool needs these at the top level.
    assert (appdir / f"{app_id.APP_ID}.desktop").is_file()
    assert (appdir / f"{app_id.APP_ID}.png").is_file()
    assert os.readlink(appdir / ".DirIcon") == f"{app_id.APP_ID}.png"
    share = appdir / "usr" / "share"
    assert (share / "applications" / f"{app_id.APP_ID}.desktop").is_file()
    assert (share / "metainfo" / f"{app_id.APP_ID}.appdata.xml").is_file()
    assert (share / "icons/hicolor/256x256/apps" / f"{app_id.APP_ID}.png").is_file()


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--version", "1", "--formats", "deb"], "--nfpm"),
        (["--version", "1", "--formats", "archlinux"], "--nfpm"),
        (["--version", "1", "--formats", "appimage"], "--appimagetool"),
        (["--version", "1", "--formats", "snap"], "unknown formats"),
    ],
)
def test_arguments_are_checked(argv, message, capsys):
    with pytest.raises(SystemExit):
        package_linux.parse_args(argv)
    assert message in capsys.readouterr().err


def test_nfpm_config_installs_every_icon():
    config = package_linux.NFPM_CONFIG.read_text()
    icons = package_linux.PACKAGING_DIR / "icons" / "hicolor"
    for icon in icons.glob("*/apps/*.png"):
        relative = icon.relative_to(package_linux.PROJECT_DIR).as_posix()
        assert f"src: {relative}" in config


def test_nfpm_config_reads_the_staging_directory():
    staged = package_linux.STAGING_DIR / "prewarning"
    relative = staged.relative_to(package_linux.PROJECT_DIR).as_posix()
    assert f"src: {relative}\n" in package_linux.NFPM_CONFIG.read_text()


_READELF_OUTPUT = """
Dynamic section at offset 0x2d8 contains 3 entries:
  Tag        Type                         Name/Value
 0x0000000000000001 (NEEDED)             Shared library: [libc.so.6]
 0x000000000000001d (RUNPATH)            Library runpath: [/opt/hostedtoolcache/Python/3.15.2/x64/lib]
 0x000000000000000f (RPATH)              Library rpath: [$ORIGIN:$ORIGIN/../wxpython.libs]
"""


def test_parse_runpaths():
    assert package_linux.parse_runpaths(_READELF_OUTPUT) == [
        "/opt/hostedtoolcache/Python/3.15.2/x64/lib",
        "$ORIGIN",
        "$ORIGIN/../wxpython.libs",
    ]


def test_parse_runpaths_without_entries():
    assert package_linux.parse_runpaths("Shared library: [libc.so.6]") == []


@pytest.mark.parametrize(
    ("runpath", "allowed"),
    [
        ("$ORIGIN/../lib", True),
        ("/usr/lib/x86_64-linux-gnu/pulseaudio", True),
        ("/opt/hostedtoolcache/Python/3.15.2/x64/lib", False),
        ("/home/runner/work/lib", False),
    ],
)
def test_allowed_runpath_prefixes(runpath, allowed):
    assert runpath.startswith(package_linux.ALLOWED_RUNPATH_PREFIXES) is allowed


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("2.4.0", "2.4.0"),
        ("2.4.0-dev", "2.4.0dev"),
        ("2.4.0-dev+abc1234", "2.4.0dev_abc1234"),
    ],
)
def test_archlinux_version(version, expected):
    result = package_linux.archlinux_version(version)
    assert result == expected
    assert "-" not in result


def test_archlinux_config_keeps_the_version_as_given(tmp_path, monkeypatch):
    monkeypatch.setattr(package_linux, "STAGING_DIR", tmp_path)
    config = package_linux.nfpm_config_for("archlinux").read_text()
    assert "version_schema: none\n" in config
    assert "version_schema: semver" not in config
    assert package_linux.nfpm_config_for("deb") == package_linux.NFPM_CONFIG
