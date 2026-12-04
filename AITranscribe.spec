# -*- mode: python ; coding: utf-8 -*-
# Đóng gói:  .venv\Scripts\pyinstaller --noconfirm AITranscribe.spec
import re
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

datas = [("assets/fonts", "assets/fonts")] + collect_data_files("faster_whisper")
binaries = collect_dynamic_libs("ctranslate2")

VERSION = re.search(r'__version__ = "([^"]+)"', Path("aitranscribe/__init__.py").read_text(encoding="utf-8")).group(1)
version_info = None
if sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                     StringTable, VarFileInfo, VarStruct, VSVersionInfo)
    numbers = tuple(int(n) for n in VERSION.split(".")) + (0,)
    strings = {"ProductName": "AI Transcribe Desktop", "FileDescription": "AI Transcribe Desktop",
               "ProductVersion": VERSION, "FileVersion": VERSION, "CompanyName": "Nguyễn Thanh Liêm",
               "LegalCopyright": "© 2024–2026 Nguyễn Thanh Liêm"}
    version_info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[StringFileInfo([StringTable("040904B0", [StringStruct(k, v) for k, v in strings.items()])]),
              VarFileInfo([VarStruct("Translation", [1033, 1200])])])

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=["PySide6.QtSvg"],
    excludes=["tkinter", "matplotlib", "torch", "PySide6.QtQml", "PySide6.QtQuick"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="AI Transcribe Desktop",
    console=False,
    version=version_info,
    icon="assets/icons/app.icns" if sys.platform == "darwin" else "assets/icons/app.ico",
)
coll = COLLECT(exe, a.binaries, a.datas, name="AI Transcribe Desktop")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="AI Transcribe Desktop.app", icon="assets/icons/app.icns",
                 bundle_identifier="vn.aitranscribe.desktop", version=VERSION)
