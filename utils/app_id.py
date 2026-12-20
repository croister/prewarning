"""Application identity shared with the desktop environment."""

import ctypes
import logging
import sys

# The reverse-DNS application ID. It must match the desktop entry name
# (packaging/linux/se.croister.PreWarning.desktop), the MetaInfo ID and the
# macOS bundle identifier.
APP_ID = "se.croister.PreWarning"

# GLib's library name on Linux. It is loaded by name instead of with
# ctypes.util.find_library, because PyInstaller bundles every library such a
# call finds at build time, which pulled Homebrew's GLib into the macOS app.
GLIB_LIBRARY = "libglib-2.0.so.0"
LINUX_PLATFORM_PREFIX = "linux"

_logger = logging.getLogger(__name__)


def set_program_name() -> bool:
    """Set the GLib program name to the application ID on Linux.

    GTK sends the program name to Wayland as the window's app_id, and the
    desktop environment uses it to find the desktop entry and its icon. wxGTK
    otherwise derives it from the executable name. It must be called before
    the wx.App is created, because wxGTK only sets the name when it is unset.

    Returns:
        True if the name was set, False on other platforms or on failure.
    """
    if not sys.platform.startswith(LINUX_PLATFORM_PREFIX):
        return False
    try:
        glib = ctypes.CDLL(GLIB_LIBRARY)
        glib.g_set_prgname.argtypes = [ctypes.c_char_p]
        glib.g_set_prgname.restype = None
        glib.g_set_prgname(APP_ID.encode())
    except (OSError, AttributeError) as e:
        _logger.warning("Unable to set the program name to %s: %s", APP_ID, e)
        return False
    return True
