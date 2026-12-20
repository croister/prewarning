import configparser
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from utils import app_id

PACKAGING_DIR = Path(__file__).resolve().parent.parent / "packaging" / "linux"
DESKTOP_FILE = PACKAGING_DIR / f"{app_id.APP_ID}.desktop"
METAINFO_FILE = PACKAGING_DIR / f"{app_id.APP_ID}.metainfo.xml"
SPEC_FILE = Path(__file__).resolve().parent.parent / "prewarning.spec"


class TestSetProgramName:
    def test_sets_glib_program_name_on_linux(self):
        glib = MagicMock()
        with (
            patch.object(app_id.sys, "platform", "linux"),
            patch.object(app_id.ctypes, "CDLL", return_value=glib),
        ):
            assert app_id.set_program_name() is True
        glib.g_set_prgname.assert_called_once_with(b"se.croister.PreWarning")

    @pytest.mark.parametrize("platform", ["win32", "darwin"])
    def test_does_nothing_on_other_platforms(self, platform):
        with (
            patch.object(app_id.sys, "platform", platform),
            patch.object(app_id.ctypes, "CDLL") as cdll,
        ):
            assert app_id.set_program_name() is False
        cdll.assert_not_called()

    def test_returns_false_when_glib_is_missing(self):
        with (
            patch.object(app_id.sys, "platform", "linux"),
            patch.object(app_id.ctypes, "CDLL", side_effect=OSError("missing")),
        ):
            assert app_id.set_program_name() is False


class TestPackagingMetadata:
    """The app ID must be the same everywhere the desktop uses it."""

    def test_desktop_entry_matches_app_id(self):
        entry = configparser.ConfigParser(interpolation=None)
        entry.optionxform = str  # type: ignore[assignment,method-assign]
        entry.read(DESKTOP_FILE, encoding="utf-8")
        section = entry["Desktop Entry"]
        assert section["Icon"] == app_id.APP_ID
        assert section["StartupWMClass"] == app_id.APP_ID

    def test_metainfo_matches_app_id(self):
        root = ET.parse(METAINFO_FILE).getroot()
        assert root.findtext("id") == app_id.APP_ID
        assert root.findtext("launchable") == f"{app_id.APP_ID}.desktop"

    @pytest.mark.parametrize(
        "size", ["16x16", "32x32", "48x48", "64x64", "128x128", "256x256"]
    )
    def test_icons_exist(self, size):
        icon = PACKAGING_DIR / "icons" / "hicolor" / size / "apps"
        assert (icon / f"{app_id.APP_ID}.png").is_file()

    def test_macos_bundle_identifier_matches_app_id(self):
        assert f"bundle_identifier='{app_id.APP_ID}'" in SPEC_FILE.read_text()


def test_glib_is_loaded_by_its_linux_name():
    """find_library would make PyInstaller bundle GLib into the macOS app."""
    glib = MagicMock()
    with (
        patch.object(app_id.sys, "platform", "linux"),
        patch.object(app_id.ctypes, "CDLL", return_value=glib) as cdll,
    ):
        app_id.set_program_name()
    cdll.assert_called_once_with("libglib-2.0.so.0")
    assert "import ctypes.util" not in Path(app_id.__file__).read_text()
