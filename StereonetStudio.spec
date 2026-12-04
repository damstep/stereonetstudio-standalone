# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build recipe:  pyinstaller --noconfirm StereonetStudio.spec
# Result: dist/StereonetStudio/StereonetStudio.exe (+ its _internal folder)

a = Analysis(
    ['StereonetStudio.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('stereonet_studio/i18n', 'stereonet_studio/i18n'),
        ('stereonet_studio/icon.png', 'stereonet_studio'),
        ('LICENSE', '.'),
    ],
    hiddenimports=['matplotlib.backends.backend_qtagg'],
    excludes=['tkinter', 'PySide6', 'PySide2', 'PyQt5', 'IPython', 'pandas', 'scipy'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='StereonetStudio',
    icon='StereonetStudio.ico',
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name='StereonetStudio', upx=False)
