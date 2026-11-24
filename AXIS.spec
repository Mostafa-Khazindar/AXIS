# PyInstaller diagnostic onedir specification for AXIS.
# Build intentionally keeps the console visible so startup errors are readable.

from pathlib import Path
import os

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs


project_root = Path(SPECPATH)
task_model = Path(os.environ.get("USERPROFILE", "")) / ".axis" / "gesture_recognizer.task"

datas = [
    (str(project_root / "models" / "gesture_model.pkl"), "models"),
    (str(project_root / "axis_config.json"), "."),
]

# The current tracker looks for this model in %USERPROFILE%\\.axis at runtime.
# The bundled copy is placed under assets/ for the upcoming resource-path change.
# Until that change is made, the existing runtime cache remains the active path.
if task_model.is_file():
    datas.append((str(task_model), "assets"))
else:
    print(f"WARNING: MediaPipe task model not found: {task_model}")

# Preserve package data used by MediaPipe's Python distribution.
datas += collect_data_files("mediapipe")

# Register MediaPipe's native DLLs as binaries so Windows resolves them from
# the bundled package directory during extension initialization.
mediapipe_binaries = collect_dynamic_libs("mediapipe")

hiddenimports = [
    "axis",
    "axis.actions",
    "axis.classifier",
    "axis.gestures",
    "axis.interface",
    "axis.kalman",
    "axis.logger",
    "axis.tracker",
    "evaluation",
    "evaluation.analyze_study",
    "evaluation.experiment_logger",
    "evaluation.sus_questionnaire",
    "training",
    "training.evaluate",
    "training.train_classifier",
    "mediapipe.tasks",
    "mediapipe.tasks.python",
    "mediapipe.tasks.python.vision",
]


a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root)],
    binaries=mediapipe_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

# Do not bundle the outdated MSVCP140.dll.
# Windows will provide the compatible system runtime instead.
a.binaries = [
    binary for binary in a.binaries
    if str(binary[0]).replace("\\", "/").lower() != "msvcp140.dll"
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AXIS",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="AXIS",
)
