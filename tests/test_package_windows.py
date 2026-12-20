import importlib.util
import re
from pathlib import Path

import pytest

from utils import app_dirs

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "package_windows.py"
_spec = importlib.util.spec_from_file_location("package_windows", _SCRIPT)
assert _spec is not None and _spec.loader is not None
package_windows = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(package_windows)


@pytest.fixture
def pyinstaller_output(tmp_path) -> Path:
    """A minimal PyInstaller 6 onedir layout for Windows."""
    app = tmp_path / "dist" / "prewarning"
    internal = app / "_internal"
    (internal / "config").mkdir(parents=True)
    (internal / "config" / "prewarning.ini").write_text("[Common]\n")
    (app / "prewarning.exe").write_bytes(b"MZ")
    return app


def test_marker_name_matches_the_application():
    assert package_windows.INSTALLED_MARKER_NAME == app_dirs.INSTALLED_MARKER_NAME


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("2.4.0", "2.4.0"),
        ("2.4.0-dev", "2.4.0"),
        ("2.4.0-dev+abc1234", "2.4.0"),
        ("10.2", "10.2"),
    ],
)
def test_numeric_version(version, expected):
    assert package_windows.numeric_version(version) == expected


def test_numeric_version_needs_a_number():
    with pytest.raises(SystemExit):
        package_windows.numeric_version("dev")


def test_marker_goes_next_to_the_bundled_resources(pyinstaller_output, tmp_path):
    staged = package_windows.stage_app(pyinstaller_output, tmp_path / "staging")
    assert (staged / "_internal" / app_dirs.INSTALLED_MARKER_NAME).is_file()
    assert not (
        pyinstaller_output / "_internal" / app_dirs.INSTALLED_MARKER_NAME
    ).exists()


def test_staging_needs_the_executable(pyinstaller_output, tmp_path):
    (pyinstaller_output / "prewarning.exe").unlink()
    with pytest.raises(SystemExit):
        package_windows.stage_app(pyinstaller_output, tmp_path / "staging")


def test_iscc_is_required_for_exe(capsys):
    with pytest.raises(SystemExit):
        package_windows.parse_args(["--version", "1", "--formats", "exe"])
    assert "--iscc" in capsys.readouterr().err


def test_inno_script_matches_the_application():
    script = package_windows.INNO_SCRIPT.read_text(encoding="utf-8-sig")
    assert f'#define DataDirName "{app_dirs.WINDOWS_APP_DIR_NAME}"' in script
    assert f'#define AppExeName "{package_windows.EXECUTABLE_NAME}"' in script


def test_inno_script_requires_every_define_the_build_passes(tmp_path):
    script = package_windows.INNO_SCRIPT.read_text(encoding="utf-8-sig")
    required = set(re.findall(r"^#ifndef (\w+)$", script, re.MULTILINE))
    defines = package_windows.inno_defines(tmp_path, "2.4.0-dev", tmp_path)
    assert set(defines) == required


def _inno_define(name: str) -> str:
    script = package_windows.INNO_SCRIPT.read_text(encoding="utf-8-sig")
    match = re.search(rf'^#define {name} "([^"]*)"$', script, re.MULTILINE)
    assert match is not None, name
    return match.group(1)


@pytest.mark.parametrize(
    ("inno_define", "powershell_variable"),
    [
        ("AppGuid", "AppGuid"),
        ("AppExeName", "ExeName"),
        ("DataDirName", "DataDirName"),
        ("DeleteUserDataParam", "DeleteUserDataParam"),
    ],
)
def test_smoke_test_matches_the_installer(inno_define, powershell_variable):
    smoke_test = (package_windows.PACKAGING_DIR / "smoke_test.ps1").read_text()
    value = _inno_define(inno_define)
    assert f'${powershell_variable} = "{value}"' in smoke_test


def test_smoke_test_checks_the_installed_marker():
    smoke_test = (package_windows.PACKAGING_DIR / "smoke_test.ps1").read_text()
    marker = f"{package_windows.RESOURCES_DIR_NAME}\\{app_dirs.INSTALLED_MARKER_NAME}"
    assert f'$InstalledMarker = "{marker}"' in smoke_test


installer_messages = package_windows.load_installer_messages()


def test_installer_languages_match_the_application_languages():
    import prewarning

    assert set(installer_messages.INSTALLER_LANGUAGES) == set(
        prewarning._get_supported_languages()
    )


@pytest.mark.parametrize("language_code", list(installer_messages.INSTALLER_LANGUAGES))
def test_every_message_is_translated(language_code):
    messages = package_windows.translate_messages(language_code)
    assert set(messages) == set(installer_messages.MESSAGES)
    assert all(
        installer_messages.APP_NAME in messages[n]
        for n in messages
        if "{app_name}" in installer_messages.MESSAGES[n]
    )


def test_app_name_matches_the_inno_script():
    assert _inno_define("AppName") == installer_messages.APP_NAME


def test_languages_include(tmp_path):
    include = tmp_path / "languages.iss"
    package_windows.write_languages_include(include)
    # Inno Setup only reads a file as UTF-8 when it has a BOM.
    assert include.read_bytes().startswith(b"\xef\xbb\xbf")
    text = include.read_text(encoding="utf-8-sig")
    for code, language in installer_messages.INSTALLER_LANGUAGES.items():
        assert (
            f'Name: "{language.inno_name}"; MessagesFile: "{language.messages_file}"'
            in text
        )
        assert f"{language.inno_name}.AppLanguageCode={code}\n" in text
        for name in installer_messages.MESSAGES:
            assert f"\n{language.inno_name}.{name}=" in text


def _write_catalog(locales_dir, language_code, translations):
    from babel.messages.catalog import Catalog
    from babel.messages.mofile import write_mo

    catalog = Catalog(locale=language_code)
    for msgid, msgstr in translations.items():
        catalog.add(msgid, msgstr)
    target = locales_dir / language_code / "LC_MESSAGES"
    target.mkdir(parents=True)
    with (target / f"{package_windows.GETTEXT_DOMAIN}.mo").open("wb") as f:
        write_mo(f, catalog)


def test_untranslated_message_stops_the_build(tmp_path):
    _write_catalog(tmp_path, "sv", {})
    with pytest.raises(SystemExit, match="not translated"):
        package_windows.translate_messages("sv", tmp_path)


def test_inno_special_characters_stop_the_build(tmp_path):
    translations = {
        text: "100 % klart" for text in installer_messages.MESSAGES.values()
    }
    _write_catalog(tmp_path, "sv", translations)
    with pytest.raises(SystemExit, match="contains %"):
        package_windows.translate_messages("sv", tmp_path)


def test_installer_writes_the_language_where_the_application_reads_it():
    import prewarning
    from utils.config import Config

    assert _inno_define("LanguageSection") == Config.SECTION_COMMON
    # configparser stores option names in lower case.
    assert _inno_define("LanguageKey") == (
        prewarning.PreWarning.CONFIG_OPTION_LANGUAGE.name.lower()
    )


def test_installer_copies_the_bundled_settings_file():
    script = package_windows.INNO_SCRIPT.read_text(encoding="utf-8-sig")
    settings_name = _inno_define("SettingsFileName")
    assert settings_name == package_windows.BUNDLED_CONFIG_FILE.name
    bundled = "\\".join(
        ("{app}", package_windows.RESOURCES_DIR_NAME)
        + package_windows.BUNDLED_CONFIG_FILE.parent.parts
    )
    assert f'#define BundledSettingsFile "{bundled}\\" + SettingsFileName' in script
