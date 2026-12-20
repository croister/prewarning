from pathlib import Path

import pytest

from utils import app_dirs
from utils.app_dirs import (
    INSTALLED_MARKER_NAME,
    MACOS_PLATFORM,
    WINDOWS_PLATFORM,
    XDG_CONFIG_HOME,
    AppDirs,
    prepare_app_dirs,
    resolve_app_dirs,
)

LINUX_PLATFORM = "linux"


@pytest.fixture
def application_dir(tmp_path) -> Path:
    """An application directory with bundled default settings and sounds."""
    app = tmp_path / "app"
    (app / "config").mkdir(parents=True)
    (app / "config" / "prewarning.ini").write_text("[Common]\nlanguage = en\n")
    (app / "config" / "logging.yaml").write_text("version: 1\n")
    (app / "config" / "babel.cfg").write_text("not copied\n")
    voice = app / "sounds" / "sv-SE-MattiasNeural"
    voice.mkdir(parents=True)
    (app / "sounds" / "ding.mp3").write_bytes(b"ding")
    (voice / "1.mp3").write_bytes(b"one")
    return app


@pytest.fixture
def home(tmp_path) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    return home


def _install(application_dir: Path) -> None:
    (application_dir / INSTALLED_MARKER_NAME).touch()


class TestResolvePortable:
    def test_everything_is_next_to_the_application(self, application_dir, home):
        dirs = resolve_app_dirs(application_dir, {}, home, LINUX_PLATFORM)
        assert dirs.installed is False
        assert dirs.configuration_dir == application_dir / "config"
        assert dirs.data_dir == application_dir / "data"
        assert dirs.log_dir == application_dir / "logs"
        assert dirs.sounds_dir == application_dir / "sounds"
        assert dirs.default_file_dir == application_dir

    def test_ignores_xdg_variables(self, application_dir, home, tmp_path):
        environ = {"XDG_CONFIG_HOME": str(tmp_path / "cfg")}
        dirs = resolve_app_dirs(application_dir, environ, home, LINUX_PLATFORM)
        assert dirs.configuration_dir == application_dir / "config"


class TestResolveInstalled:
    def test_uses_xdg_defaults(self, application_dir, home):
        _install(application_dir)
        dirs = resolve_app_dirs(application_dir, {}, home, LINUX_PLATFORM)
        assert dirs.installed is True
        assert dirs.application_dir == application_dir
        assert dirs.configuration_dir == home / ".config" / "prewarning"
        assert dirs.data_dir == home / ".local" / "state" / "prewarning"
        assert dirs.log_dir == home / ".local" / "state" / "prewarning" / "logs"
        assert dirs.sounds_dir == (home / ".local" / "share" / "prewarning" / "sounds")
        assert dirs.default_file_dir == home

    def test_uses_xdg_variables(self, application_dir, home, tmp_path):
        _install(application_dir)
        environ = {
            "XDG_CONFIG_HOME": str(tmp_path / "cfg"),
            "XDG_DATA_HOME": str(tmp_path / "share"),
            "XDG_STATE_HOME": str(tmp_path / "state"),
        }
        dirs = resolve_app_dirs(application_dir, environ, home, LINUX_PLATFORM)
        assert dirs.configuration_dir == tmp_path / "cfg" / "prewarning"
        assert dirs.sounds_dir == tmp_path / "share" / "prewarning" / "sounds"
        assert dirs.data_dir == tmp_path / "state" / "prewarning"
        assert dirs.log_dir == tmp_path / "state" / "prewarning" / "logs"

    @pytest.mark.parametrize("value", ["", "relative/path"])
    def test_ignores_empty_and_relative_xdg_values(self, application_dir, home, value):
        _install(application_dir)
        dirs = resolve_app_dirs(
            application_dir, {XDG_CONFIG_HOME.variable: value}, home, LINUX_PLATFORM
        )
        assert dirs.configuration_dir == home / ".config" / "prewarning"

    def test_marker_must_be_a_file(self, application_dir, home):
        (application_dir / INSTALLED_MARKER_NAME).mkdir()
        assert (
            resolve_app_dirs(application_dir, {}, home, LINUX_PLATFORM).installed
            is False
        )


class TestResolveWindows:
    def test_portable_copy_is_unchanged(self, application_dir, home):
        dirs = resolve_app_dirs(application_dir, {}, home, WINDOWS_PLATFORM)
        assert dirs.installed is False
        assert dirs.configuration_dir == application_dir / "config"
        assert dirs.sounds_dir == application_dir / "sounds"

    def test_installed_uses_appdata_and_localappdata(
        self, application_dir, home, tmp_path
    ):
        _install(application_dir)
        environ = {
            "APPDATA": str(tmp_path / "Roaming"),
            "LOCALAPPDATA": str(tmp_path / "Local"),
            "XDG_CONFIG_HOME": str(tmp_path / "ignored"),
        }
        dirs = resolve_app_dirs(application_dir, environ, home, WINDOWS_PLATFORM)
        local = tmp_path / "Local" / "PreWarning"
        assert dirs.installed is True
        assert dirs.configuration_dir == tmp_path / "Roaming" / "PreWarning"
        assert dirs.sounds_dir == local / "sounds"
        assert dirs.data_dir == local / "data"
        assert dirs.log_dir == local / "logs"
        assert dirs.default_file_dir == home

    def test_installed_falls_back_to_the_profile(self, application_dir, home):
        _install(application_dir)
        dirs = resolve_app_dirs(application_dir, {}, home, WINDOWS_PLATFORM)
        assert dirs.configuration_dir == home / "AppData/Roaming/PreWarning"
        assert dirs.sounds_dir == home / "AppData/Local/PreWarning/sounds"

    def test_first_start_copies_defaults(self, application_dir, home, tmp_path):
        _install(application_dir)
        environ = {
            "APPDATA": str(tmp_path / "Roaming"),
            "LOCALAPPDATA": str(tmp_path / "Local"),
        }
        dirs = resolve_app_dirs(application_dir, environ, home, WINDOWS_PLATFORM)
        prepare_app_dirs(dirs)
        assert (dirs.configuration_dir / "prewarning.ini").is_file()
        assert (dirs.sounds_dir / "sv-SE-MattiasNeural" / "1.mp3").is_file()
        assert dirs.log_dir.is_dir()


class TestResolveMacos:
    @pytest.fixture
    def bundle_dir(self, tmp_path) -> Path:
        """The resources directory inside an application bundle."""
        resources = (
            tmp_path / "Applications" / "PreWarning.app" / "Contents" / "Resources"
        )
        (resources / "config").mkdir(parents=True)
        (resources / "config" / "prewarning.ini").write_text("[Common]\n")
        (resources / "sounds").mkdir()
        (resources / "sounds" / "ding.mp3").write_bytes(b"ding")
        return resources

    def test_bundle_uses_library(self, bundle_dir, home):
        dirs = resolve_app_dirs(bundle_dir, {}, home, MACOS_PLATFORM)
        support = home / "Library" / "Application Support" / "PreWarning"
        assert dirs.installed is True
        assert dirs.configuration_dir == support
        assert dirs.sounds_dir == support / "sounds"
        assert dirs.data_dir == support / "data"
        assert dirs.log_dir == home / "Library" / "Logs" / "PreWarning"
        assert dirs.default_file_dir == home

    def test_bundle_needs_no_marker_and_ignores_xdg(self, bundle_dir, home, tmp_path):
        environ = {XDG_CONFIG_HOME.variable: str(tmp_path / "cfg")}
        dirs = resolve_app_dirs(bundle_dir, environ, home, MACOS_PLATFORM)
        assert dirs.configuration_dir.is_relative_to(home / "Library")

    def test_source_checkout_stays_portable(self, application_dir, home):
        dirs = resolve_app_dirs(application_dir, {}, home, MACOS_PLATFORM)
        assert dirs.installed is False
        assert dirs.configuration_dir == application_dir / "config"

    def test_first_start_copies_defaults(self, bundle_dir, home):
        dirs = resolve_app_dirs(bundle_dir, {}, home, MACOS_PLATFORM)
        prepare_app_dirs(dirs)
        assert (dirs.configuration_dir / "prewarning.ini").is_file()
        assert (dirs.sounds_dir / "ding.mp3").is_file()
        assert dirs.log_dir.is_dir()


class TestPreparePortable:
    def test_creates_writable_dirs_and_copies_nothing(self, application_dir, home):
        dirs = resolve_app_dirs(application_dir, {}, home, LINUX_PLATFORM)
        prepare_app_dirs(dirs)
        assert dirs.data_dir.is_dir()
        assert dirs.log_dir.is_dir()
        assert list(home.iterdir()) == []


class TestPrepareInstalled:
    @pytest.fixture
    def dirs(self, application_dir, home) -> AppDirs:
        _install(application_dir)
        return resolve_app_dirs(application_dir, {}, home, LINUX_PLATFORM)

    def test_first_start_copies_defaults(self, dirs):
        prepare_app_dirs(dirs)
        assert (dirs.configuration_dir / "prewarning.ini").read_text() == (
            "[Common]\nlanguage = en\n"
        )
        assert (dirs.configuration_dir / "logging.yaml").is_file()
        assert not (dirs.configuration_dir / "babel.cfg").exists()
        assert (dirs.sounds_dir / "ding.mp3").read_bytes() == b"ding"
        assert (dirs.sounds_dir / "sv-SE-MattiasNeural" / "1.mp3").is_file()
        assert dirs.data_dir.is_dir()
        assert dirs.log_dir.is_dir()

    def test_does_not_overwrite_user_settings(self, dirs):
        dirs.configuration_dir.mkdir(parents=True)
        (dirs.configuration_dir / "prewarning.ini").write_text("mine")
        prepare_app_dirs(dirs)
        assert (dirs.configuration_dir / "prewarning.ini").read_text() == "mine"

    def test_does_not_restore_deleted_voices(self, dirs):
        prepare_app_dirs(dirs)
        voice = dirs.sounds_dir / "sv-SE-MattiasNeural"
        (voice / "1.mp3").unlink()
        voice.rmdir()
        prepare_app_dirs(dirs)
        assert not voice.exists()

    def test_copies_are_writable_when_bundle_is_read_only(self, dirs):
        bundled = [
            dirs.bundled_configuration_dir / "prewarning.ini",
            dirs.bundled_sounds_dir / "ding.mp3",
        ]
        for path in bundled:
            path.chmod(0o444)
        try:
            prepare_app_dirs(dirs)
            (dirs.configuration_dir / "prewarning.ini").write_text("changed")
            (dirs.sounds_dir / "ding.mp3").write_bytes(b"changed")
            (dirs.sounds_dir / "new-voice").mkdir()
        finally:
            for path in bundled:
                path.chmod(0o644)

    def test_redoes_an_interrupted_sounds_copy(self, dirs):
        partial = dirs.sounds_dir.with_name("sounds.partial")
        partial.mkdir(parents=True)
        (partial / "leftover.mp3").write_bytes(b"x")
        prepare_app_dirs(dirs)
        assert not partial.exists()
        assert (dirs.sounds_dir / "ding.mp3").is_file()
        assert not (dirs.sounds_dir / "leftover.mp3").exists()


def test_current_app_dirs_is_portable_in_a_source_checkout():
    """The repository has no marker, so tests and source runs stay portable."""
    dirs = app_dirs.current_app_dirs()
    assert dirs.installed is False
    assert dirs.configuration_dir == dirs.application_dir / "config"
