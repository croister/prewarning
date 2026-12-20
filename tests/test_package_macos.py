import importlib.util
import re
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from utils import app_dirs

_PROJECT_DIR = Path(__file__).resolve().parent.parent
_SCRIPT = _PROJECT_DIR / "scripts" / "package_macos.py"
_spec = importlib.util.spec_from_file_location("package_macos", _SCRIPT)
assert _spec is not None and _spec.loader is not None
package_macos = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(package_macos)

_WORKFLOW = _PROJECT_DIR / ".github" / "workflows" / "ci.yml"
_SMOKE_TEST = _PROJECT_DIR / "packaging" / "macos" / "smoke_test.sh"

_OTOOL_BUILD_VERSION = """
Load command 9
      cmd LC_BUILD_VERSION
  cmdsize 32
 platform 1
    minos 11.0
      sdk 14.2
   ntools 1
"""

_OTOOL_VERSION_MIN = """
Load command 8
      cmd LC_VERSION_MIN_MACOSX
  cmdsize 16
  version 10.13
      sdk 10.15
"""


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("2.4.0", "2.4.0"),
        ("2.4.0-dev+abc1234", "2.4.0"),
        ("2.4.0.dev0+abc1234", "2.4.0"),
    ],
)
def test_numeric_version(version, expected):
    assert package_macos.numeric_version(version) == expected


def test_package_names():
    assert package_macos.package_names("2.4.0", "arm64") == (
        "PreWarning-2.4.0-macos-arm64.dmg",
        "prewarning-2.4.0-macos-arm64.zip",
    )


def test_minimum_versions_from_build_version():
    assert package_macos.minimum_versions(_OTOOL_BUILD_VERSION) == ["11.0"]


def test_minimum_versions_from_version_min():
    assert package_macos.minimum_versions(_OTOOL_VERSION_MIN) == ["10.13"]


def test_minimum_versions_ignores_the_sdk():
    assert "14.2" not in package_macos.minimum_versions(_OTOOL_BUILD_VERSION)


@pytest.mark.parametrize(
    ("found", "too_new"),
    [
        ("10.13", False),
        ("11.0", False),
        ("12.0", False),
        ("12.1", True),
        ("14.0", True),
    ],
)
def test_version_comparison(found, too_new):
    minimum = package_macos.version_tuple(package_macos.MACOS_MINIMUM_VERSION)
    assert (package_macos.version_tuple(found) > minimum) is too_new


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (bytes.fromhex("cffaedfe") + b"\0" * 12, True),  # thin 64-bit
        (bytes.fromhex("cafebabe") + b"\0" * 12, True),  # universal
        (b"#!/bin/sh\n", False),
        (b"", False),
    ],
)
def test_is_mach_o(tmp_path, content, expected):
    path = tmp_path / "file"
    path.write_bytes(content)
    assert package_macos.is_mach_o(path) is expected


def test_is_mach_o_skips_symlinks(tmp_path):
    target = tmp_path / "binary"
    target.write_bytes(bytes.fromhex("cffaedfe"))
    link = tmp_path / "link"
    link.symlink_to(target)
    assert package_macos.is_mach_o(link) is False


def _workflow() -> dict:
    return YAML(typ="safe", pure=True).load(_WORKFLOW.read_text())


def _build_matrix() -> list[dict]:
    workflow = _workflow()
    return workflow["jobs"]["build"]["strategy"]["matrix"]["include"]


def test_ci_uses_the_minimum_macos_version():
    workflow = _workflow()
    target = workflow["jobs"]["build"]["env"]["MACOSX_DEPLOYMENT_TARGET"]
    assert target == package_macos.MACOS_MINIMUM_VERSION


def test_ci_builds_every_architecture():
    macos = {
        entry["arch"]: entry["python_platform"]
        for entry in _build_matrix()
        if "arch" in entry
    }
    assert macos == package_macos.ARCHITECTURES


def test_smoke_test_matches_the_bundle():
    smoke_test = _SMOKE_TEST.read_text()
    assert f'EXECUTABLE_NAME="{package_macos.EXECUTABLE_NAME}"' in smoke_test
    assert f'DATA_DIR_NAME="{app_dirs.MACOS_APP_DIR_NAME}"' in smoke_test


def test_bundle_name_is_an_app_bundle():
    assert package_macos.BUNDLE_NAME.endswith(app_dirs.MACOS_BUNDLE_SUFFIX)


def test_spec_uses_the_shared_settings():
    spec = (_PROJECT_DIR / "prewarning.spec").read_text()
    for name in ("BUNDLE_NAME", "APP_NAME", "MACOS_MINIMUM_VERSION", "numeric_version"):
        assert re.search(rf"package_macos\.{name}\b", spec), name
    assert "name='prewarning'" in spec  # the executable, see EXECUTABLE_NAME
    assert package_macos.EXECUTABLE_NAME == "prewarning"


def test_zip_downloads_are_not_unpacked():
    """download-artifact unpacks a zip file unless skip-decompress is set."""
    for job_name, job in _workflow()["jobs"].items():
        for step in job.get("steps", []):
            if not str(step.get("uses", "")).startswith("actions/download-artifact"):
                continue
            pattern = step["with"].get("pattern", "")
            if pattern.endswith(".zip"):
                assert step["with"].get("skip-decompress") is True, (job_name, pattern)
