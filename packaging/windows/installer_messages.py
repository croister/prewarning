"""Texts of the Windows installer that are translated with the application.

The English texts are extracted into locales/prewarning.pot (see
config/babel.cfg) and translated in the .po files like the application's own
texts. scripts/package_windows.py writes them, in every installer language,
into an Inno Setup include file.

This module must not import the application, because the build script runs
without it.
"""

from typing import NamedTuple


def N_(message: str) -> str:
    """Mark a text for translation; it is translated when the installer is built."""
    return message


class InstallerLanguage(NamedTuple):
    """A language of the installer."""

    # The Inno Setup language name, used as the prefix of custom messages.
    inno_name: str
    # The Inno Setup translation of its own texts.
    messages_file: str


# The installer languages, by application language code (a folder in locales/,
# or "en" for the source language). The installer sets the application to the
# language it runs in.
INSTALLER_LANGUAGES = {
    "en": InstallerLanguage("english", "compiler:Default.isl"),
    "sv": InstallerLanguage("swedish", "compiler:Languages\\Swedish.isl"),
}

# The application name, substituted for {app_name} in the texts.
APP_NAME = "PreWarning"

# The translated custom messages, by Inno Setup message name.
MESSAGES = {
    "DeleteUserDataQuestion": N_(
        "Do you also want to delete your {app_name} settings, voices and logs?"
    ),
    "DeleteUserDataKeepHint": N_("Choose No to keep them for a later installation."),
}
