# -*- mode: python ; coding: utf-8 -*-

import importlib.metadata
import importlib.util
import platform
import os
from PyInstaller.utils.hooks import copy_metadata


IS_WINDOWS = platform.system() == 'Windows'
IS_MACOS = platform.system() == 'Darwin'

datas = [
    ('punchsources', 'punchsources'),
    ('startlistsources', 'startlistsources'),
    ('sounds', 'sounds'),
    ('utils', 'utils'),
    ('validators', 'validators'),
    ('config', 'config'),
    ('locales', 'locales'),
    ('favicon.ico', '.'),
]

datas += copy_metadata('prewarning')
for req in (importlib.metadata.requires('prewarning') or []):
    name = req.split(';')[0].split('==')[0].split('>=')[0].split('~=')[0].split('!=')[0].strip()
    try:
        datas += copy_metadata(name)
    except Exception:
        pass

icon = None
if IS_WINDOWS and os.path.exists('favicon.ico'):
    icon = 'favicon.ico'
elif IS_MACOS and os.path.exists('favicon.icns'):
    icon = 'favicon.icns'

a = Analysis(
    ['prewarning.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=[
        '_cffi_backend',
        'xml.etree.ElementTree',
        'zipfile',
        'urllib.error',
        'urllib.request',
        'startlistsources.start_list_source_file',
        'startlistsources.start_list_source_ola_mysql',
        'startlistsources._base',
        'punchsources.punch_source_ola_mysql',
        'punchsources.punch_source_olresultat_se',
        'punchsources._base',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='prewarning',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon,
)

if IS_MACOS:
    # The bundle name, version handling and minimum macOS version are shared
    # with scripts/package_macos.py.
    _spec = importlib.util.spec_from_file_location(
        'package_macos', os.path.join(SPECPATH, 'scripts', 'package_macos.py')
    )
    package_macos = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(package_macos)
    bundle_version = package_macos.numeric_version(importlib.metadata.version('prewarning'))
    app = BUNDLE(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,  # UPX breaks the code signature on macOS
        name=package_macos.BUNDLE_NAME,
        icon=icon,
        bundle_identifier='se.croister.PreWarning',
        version=bundle_version,
        info_plist={
            'CFBundleName': package_macos.APP_NAME,
            'CFBundleDisplayName': package_macos.APP_NAME,
            'CFBundleVersion': bundle_version,
            'LSMinimumSystemVersion': package_macos.MACOS_MINIMUM_VERSION,
            'NSHighResolutionCapable': True,
        },
    )
else:
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name='prewarning',
    )
