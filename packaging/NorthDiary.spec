# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import sys
from runpy import run_path
from PyInstaller.utils.win32 import versioninfo as vi
ROOT = Path(SPECPATH).parent
from PyInstaller.utils.hooks import collect_submodules, collect_data_files
from PyInstaller.utils.hooks import copy_metadata

datas = [(str(ROOT / 'northdiary/resources'), 'northdiary/resources'), (str(ROOT / 'licenses'), 'licenses'), (str(ROOT / '使用说明.txt'), '.')]
datas.append((str(ROOT / 'northdiary/assets'), 'northdiary/assets'))
datas += collect_data_files('ebooklib')
datas += copy_metadata('EbookLib')
datas += copy_metadata('lxml')


version = run_path(str(ROOT / 'northdiary/__init__.py'))['__version__']
number = (*map(int, version.split('.')), 0)
windows_version = vi.VSVersionInfo(
  ffi=vi.FixedFileInfo(filevers=number,prodvers=number,mask=0x3f,flags=0x0,OS=0x40004,fileType=0x1,subtype=0x0,date=(0,0)),
  kids=[vi.StringFileInfo([vi.StringTable('080404B0',[
    vi.StringStruct('CompanyName','NorthCape'),
    vi.StringStruct('FileDescription','NorthDiary 个人日记与记忆档案'),
    vi.StringStruct('FileVersion',version + '.0'),
    vi.StringStruct('InternalName','NorthDiary'),
    vi.StringStruct('OriginalFilename','NorthDiary.exe'),
    vi.StringStruct('ProductName','NorthDiary'),
    vi.StringStruct('ProductVersion',version),
    vi.StringStruct('LegalCopyright','Copyright 2026 NorthCape')
  ])]),vi.VarFileInfo([vi.VarStruct('Translation',[2052,1200])])]
)

a = Analysis(
    [str(ROOT / 'main.py')],
    pathex=[str(ROOT)],
    binaries=[(str(p), '.') for p in (Path(sys.base_prefix) / 'Library/bin').glob('*.dll') if p.name in {'sqlite3.dll','ffi.dll','libmpdec-4.dll'}],
    datas=datas,
    hiddenimports=['lxml._elementpath'] + collect_submodules('winrt'),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'unittest', 'numpy', 'matplotlib', 'PIL'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='NorthDiary',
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
    version=windows_version,
    icon=[str(ROOT / 'northdiary/resources/northdiary.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='NorthDiary',
)
