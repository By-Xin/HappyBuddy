# PyInstaller spec for the Buddy Companion tray app.

from PyInstaller.utils.hooks import collect_submodules

hiddenimports = collect_submodules('pystray') + collect_submodules('PIL')


a = Analysis(
    ['../app/run_companion.py'],
    pathex=['../app'],
    argv_emulation=False,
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
