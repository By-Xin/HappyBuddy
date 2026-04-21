# PyInstaller spec for the Buddy Companion tray app.

from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

SPEC_DIR = Path(SPEC).resolve().parent
APP_DIR = SPEC_DIR.parent / 'app'

hiddenimports = collect_submodules('pystray') + collect_submodules('PIL')


a = Analysis(
    [str(APP_DIR / 'run_companion.py')],
    pathex=[str(APP_DIR)],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='BuddyCompanion',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)
