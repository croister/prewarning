"""Where the application reads its resources and writes its files.

A portable copy (the zip, or a source checkout) keeps everything next to the
application, as it always has. An installed copy (a Linux package or a Windows
installer) runs from a location the user cannot write to, so it writes to the
per-user XDG base directories on Linux and to %APPDATA% and %LOCALAPPDATA% on
Windows instead. A package marks itself as installed with the file
INSTALLED_MARKER_NAME in the application directory.

On macOS, a copy inside an application bundle (PreWarning.app) always writes
to ~/Library, whether it came from the disk image or the zip: macOS may run a
downloaded bundle from a read-only location, and writing into a bundle breaks
its code signature.
"""

import os
import shutil
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

# A file in the application directory that marks an installed copy.
INSTALLED_MARKER_NAME = "installed.flag"

# The directory name used inside each XDG base directory.
APP_DIR_NAME = "prewarning"

# The directory name used inside %APPDATA% and %LOCALAPPDATA% on Windows.
WINDOWS_APP_DIR_NAME = "PreWarning"

# sys.platform on Windows and macOS.
WINDOWS_PLATFORM = "win32"
MACOS_PLATFORM = "darwin"

# The directory name used inside ~/Library on macOS.
MACOS_APP_DIR_NAME = "PreWarning"
# The suffix of a macOS application bundle.
MACOS_BUNDLE_SUFFIX = ".app"
# The per-user macOS folders, relative to the home directory.
MACOS_APPLICATION_SUPPORT = Path("Library", "Application Support")
MACOS_LOGS = Path("Library", "Logs")


class BaseDir(NamedTuple):
    """A per-user base directory: an environment variable that sets it, and
    its default location relative to the home directory."""

    variable: str
    default: Path


XDG_CONFIG_HOME = BaseDir("XDG_CONFIG_HOME", Path(".config"))
XDG_DATA_HOME = BaseDir("XDG_DATA_HOME", Path(".local", "share"))
XDG_STATE_HOME = BaseDir("XDG_STATE_HOME", Path(".local", "state"))
WINDOWS_ROAMING_APPDATA = BaseDir("APPDATA", Path("AppData", "Roaming"))
WINDOWS_LOCAL_APPDATA = BaseDir("LOCALAPPDATA", Path("AppData", "Local"))

CONFIGURATION_DIR_NAME = "config"
DATA_DIR_NAME = "data"
LOG_DIR_NAME = "logs"
SOUNDS_DIR_NAME = "sounds"

# The files copied from the bundled defaults on the first start of an
# installed copy.
DEFAULT_CONFIGURATION_FILE_NAMES = ("prewarning.ini", "logging.yaml")


@dataclass(frozen=True)
class AppDirs:
    """The directories the application uses."""

    # True for an installed copy, False for a portable one.
    installed: bool
    # Read-only resources: code, translations, icons and bundled defaults.
    application_dir: Path
    # Settings (prewarning.ini, logging.yaml).
    configuration_dir: Path
    # Saved runtime state.
    data_dir: Path
    # Log files.
    log_dir: Path
    # Announcement sounds and voices; voices are downloaded into it.
    sounds_dir: Path
    # Where file dialogs start.
    default_file_dir: Path

    @property
    def bundled_configuration_dir(self) -> Path:
        return self.application_dir / CONFIGURATION_DIR_NAME

    @property
    def bundled_sounds_dir(self) -> Path:
        return self.application_dir / SOUNDS_DIR_NAME


def _base_dir(environ: Mapping[str, str], home: Path, base_dir: BaseDir) -> Path:
    """Return a base directory from the environment; relative values are ignored."""
    value = environ.get(base_dir.variable, "")
    if value and Path(value).is_absolute():
        return Path(value)
    return home / base_dir.default


def resolve_app_dirs(
    application_dir: Path,
    environ: Mapping[str, str],
    home: Path,
    platform: str | None = None,
) -> AppDirs:
    """Work out the directories for a copy of the application.

    Args:
        application_dir: The directory containing the application resources.
        environ: The environment variables.
        home: The user's home directory.
        platform: sys.platform of the system; defaults to the running one.
    """
    if platform is None:
        platform = sys.platform
    if platform == MACOS_PLATFORM and _in_macos_bundle(application_dir):
        return _macos_app_dirs(application_dir, home)
    if not (application_dir / INSTALLED_MARKER_NAME).is_file():
        return AppDirs(
            installed=False,
            application_dir=application_dir,
            configuration_dir=application_dir / CONFIGURATION_DIR_NAME,
            data_dir=application_dir / DATA_DIR_NAME,
            log_dir=application_dir / LOG_DIR_NAME,
            sounds_dir=application_dir / SOUNDS_DIR_NAME,
            default_file_dir=application_dir,
        )

    if platform == WINDOWS_PLATFORM:
        return _windows_app_dirs(application_dir, environ, home)

    config_home = _base_dir(environ, home, XDG_CONFIG_HOME)
    data_home = _base_dir(environ, home, XDG_DATA_HOME)
    state_home = _base_dir(environ, home, XDG_STATE_HOME)
    state_dir = state_home / APP_DIR_NAME
    return AppDirs(
        installed=True,
        application_dir=application_dir,
        configuration_dir=config_home / APP_DIR_NAME,
        data_dir=state_dir,
        log_dir=state_dir / LOG_DIR_NAME,
        sounds_dir=data_home / APP_DIR_NAME / SOUNDS_DIR_NAME,
        default_file_dir=home,
    )


def _in_macos_bundle(application_dir: Path) -> bool:
    return any(part.endswith(MACOS_BUNDLE_SUFFIX) for part in application_dir.parts)


def _macos_app_dirs(application_dir: Path, home: Path) -> AppDirs:
    """The directories of a macOS application bundle."""
    support_dir = home / MACOS_APPLICATION_SUPPORT / MACOS_APP_DIR_NAME
    return AppDirs(
        installed=True,
        application_dir=application_dir,
        configuration_dir=support_dir,
        data_dir=support_dir / DATA_DIR_NAME,
        log_dir=home / MACOS_LOGS / MACOS_APP_DIR_NAME,
        sounds_dir=support_dir / SOUNDS_DIR_NAME,
        default_file_dir=home,
    )


def _windows_app_dirs(
    application_dir: Path, environ: Mapping[str, str], home: Path
) -> AppDirs:
    """The directories of an installed copy on Windows.

    Settings go to the roaming %APPDATA%. Voices (about 34 MB), state and logs
    go to %LOCALAPPDATA%, so they do not roam with the user profile.
    """
    roaming = _base_dir(environ, home, WINDOWS_ROAMING_APPDATA)
    local = _base_dir(environ, home, WINDOWS_LOCAL_APPDATA)
    local_dir = local / WINDOWS_APP_DIR_NAME
    return AppDirs(
        installed=True,
        application_dir=application_dir,
        configuration_dir=roaming / WINDOWS_APP_DIR_NAME,
        data_dir=local_dir / DATA_DIR_NAME,
        log_dir=local_dir / LOG_DIR_NAME,
        sounds_dir=local_dir / SOUNDS_DIR_NAME,
        default_file_dir=home,
    )


def _copy_tree(source: Path, target: Path) -> None:
    """Copy a directory tree without copying permissions.

    The bundled files of a package are read-only; the copies must be writable.
    """
    target.mkdir(parents=True, exist_ok=True)
    for child in source.iterdir():
        if child.is_dir():
            _copy_tree(child, target / child.name)
        elif child.is_file():
            (target / child.name).write_bytes(child.read_bytes())


def prepare_app_dirs(dirs: AppDirs) -> None:
    """Create the writable directories and, for an installed copy, copy the
    bundled default settings and sounds into them on the first start.

    Existing files are never overwritten.
    """
    for directory in (dirs.configuration_dir, dirs.data_dir, dirs.log_dir):
        directory.mkdir(parents=True, exist_ok=True)

    if not dirs.installed:
        return

    for name in DEFAULT_CONFIGURATION_FILE_NAMES:
        source = dirs.bundled_configuration_dir / name
        target = dirs.configuration_dir / name
        if source.is_file() and not target.exists():
            target.write_bytes(source.read_bytes())

    if not dirs.sounds_dir.exists() and dirs.bundled_sounds_dir.is_dir():
        # Copy to a temporary name first, so an interrupted copy is redone on
        # the next start instead of leaving an incomplete sounds directory.
        partial = dirs.sounds_dir.with_name(dirs.sounds_dir.name + ".partial")
        if partial.exists():
            shutil.rmtree(partial)
        _copy_tree(dirs.bundled_sounds_dir, partial)
        partial.rename(dirs.sounds_dir)


def current_app_dirs() -> AppDirs:
    """Return the directories for the running copy of the application."""
    return resolve_app_dirs(
        Path(__file__).resolve().parent.parent.absolute(), os.environ, Path.home()
    )
