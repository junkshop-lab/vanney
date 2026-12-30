# Vanney onedir build 用の設定ファイル (PyInstaller 6.x)
#
# 使い方 (Windows):
#   1. この .spec と Vanney.py を置き、assets/Vanney.ico も用意する
#   2. そのフォルダで PowerShell / コマンドプロンプトを開く
#   3. py -m PyInstaller Vanney.spec
#   4. 出来上がりは dist\Vanney\Vanney.exe
#      配布するときは dist\Vanney フォルダごと渡すこと
#      (exe だけコピーしても、隣の _internal が無いと動かない)
#
# datas の ('assets/Vanney.ico', '.') は、ウィンドウアイコンとして読むためのもの。
# EXE の icon='assets/Vanney.ico' は exe ファイル自体のアイコン。

# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['Vanney.py'],
    pathex=[],
    binaries=[],
    datas=[('assets/Vanney.ico', '.')],
    hiddenimports=[],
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
    name='Vanney',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/Vanney.ico',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Vanney',
)
