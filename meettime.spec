# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller Specification for MeetTime – Smart Google Meet Scheduler.
Packages the full desktop application into a standalone Windows executable.
"""
import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None
project_root = os.path.abspath(SPECPATH)

# Collect CustomTkinter assets (themes, json, fonts) and COM typelib
datas = [
    (os.path.join(project_root, 'assets'), 'assets'),
]
if os.path.exists(os.path.join(project_root, 'services', '_com_gen')):
    datas.append((os.path.join(project_root, 'services', '_com_gen'), 'services/_com_gen'))
    datas.append((os.path.join(project_root, 'services', '_com_gen'), 'comtypes/gen'))
datas += collect_data_files('customtkinter')

# Collect all necessary hidden imports
hiddenimports = [
    'customtkinter',
    'apscheduler',
    'apscheduler.triggers.date',
    'apscheduler.triggers.cron',
    'apscheduler.schedulers.background',
    'pystray',
    'winotify',
    'PIL',
    'PIL.Image',
    'sqlite3',
    'winsound',
    'winreg',
    'webbrowser',
    'comtypes',
    'comtypes.client',
    'comtypes.gen',
    'comtypes.gen.UIAutomationClient',
    'comtypes.gen.stdole',
    'comtypes.gen._00020430_0000_0000_C000_000000000046_0_2_0',
    'comtypes.gen._944DE083_8FB8_45CF_BCB7_C477ACB2F897_0_1_0',
    'win32gui',
    'win32con',
    'win32api',
    'pythoncom',
    'pywintypes',
    'av',
]
hiddenimports += collect_submodules('customtkinter')
hiddenimports += collect_submodules('apscheduler')
hiddenimports += collect_submodules('av')

a = Analysis(
    ['main.py'],
    pathex=[project_root],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter.test', 'unittest', 'test'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MeetTime',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # Windowed GUI application (no console popup)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(project_root, 'assets', 'app_icon.ico') if os.path.exists(os.path.join(project_root, 'assets', 'app_icon.ico')) else None
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='MeetTime'
)
