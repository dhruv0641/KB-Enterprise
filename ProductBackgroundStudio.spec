# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

block_cipher = None

datas = [
    ('app', 'app'),
    ('ARCHITECTURE.md', '.'),
    ('PRODUCT_BACKGROUND_STUDIO_MASTER_PLAN.md', '.'),
]

# Collect onnxruntime, rembg and diffusers data if available
try:
    datas += collect_data_files('rembg')
except Exception:
    pass

try:
    datas += collect_data_files('onnxruntime')
except Exception:
    pass

import importlib.metadata as _md

_EXCLUDED_META = {
    'pip', 'setuptools', 'pytest', 'pyinstaller', 'pyinstaller-hooks-contrib',
    'iniconfig', 'pluggy', 'altgraph', 'pefile',
}
for _dist in _md.distributions():
    _name = (_dist.metadata.get('Name') or '').strip()
    if _name and _name.lower() not in _EXCLUDED_META:
        try:
            datas += copy_metadata(_name)
        except Exception:
            pass

for _data_pkg in ('diffusers', 'certifi'):
    try:
        datas += collect_data_files(_data_pkg)
    except Exception:
        pass

hiddenimports = [
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'PIL',
    'PIL.Image',
    'PIL.ImageDraw',
    'PIL.ImageFilter',
    'PIL.ImageOps',
    'numpy',
    'cv2',
    'imagehash',
    'pydantic',
    'sqlite3',
    'ctypes',
    'ctypes.wintypes',
    'app.core.config',
    'app.core.paths',
    'app.core.logging_config',
    'app.core.events',
    'app.core.exceptions',
    'app.core.quality_policy',
    'app.storage.database',
    'app.services.image_service',
    'app.services.project_service',
    'app.services.job_service',
    'app.services.compositing.compositor',
    'app.services.image.composition_analyzer',
    'app.services.verification.preservation_verifier',
    'app.services.verification.quality_evaluator',
    'app.services.verification.quality_gate_engine',
    'app.services.uniqueness.uniqueness_manager',
    'app.services.gemini.prompt_planner',
    'app.services.gemini.secret_storage',
    'app.services.segmentation.segmentation_engine',
    'app.services.generation.diffusion_generator',
    'app.services.generation.photographic_synthesizer',
    'app.services.generation.studio_renderer',
    'app.services.enhancement.super_resolution_engine',
    'app.ui.main_window',
    'app.ui.theme',
    'app.ui.dialogs.mask_editor_dialog',
    'app.ui.pages.dashboard_page',
    'app.ui.pages.new_project_page',
    'app.ui.pages.projects_page',
    'app.ui.pages.queue_page',
    'app.ui.pages.gallery_page',
    'app.ui.pages.model_page',
    'app.ui.pages.settings_page',
    'app.ui.pages.logs_page',
]

try:
    hiddenimports += collect_submodules(
        'diffusers',
        filter=lambda n: (
            n in ('diffusers', 'diffusers.configuration_utils')
            or n.startswith('diffusers.utils')
            or n.startswith('diffusers.models')
            or n.startswith('diffusers.schedulers')
            or n.startswith('diffusers.loaders')
            or 'stable_diffusion' in n
            or 'pipeline_utils' in n
        ),
    )
except Exception:
    pass

try:
    hiddenimports += collect_submodules(
        'transformers',
        filter=lambda n: n.startswith('transformers.models.clip'),
    )
except Exception:
    pass

a = Analysis(
    ['app/main.py'],
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'notebook', 'scipy.spatial.cKDTree'],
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
    name='ProductBackgroundStudio',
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
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='ProductBackgroundStudio',
)

