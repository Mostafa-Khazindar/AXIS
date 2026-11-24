# OpenCV Package Note

The verified environment contains both `opencv-python==4.11.0.86` and `opencv-contrib-python==4.11.0.86`. Both distributions provide the same import namespace, `cv2`; installing both can create file ownership and reproducibility ambiguity even when `pip check` passes.

Source inspection found only standard OpenCV APIs (`VideoCapture`, color conversion, resize, drawing, and camera properties). No `cv2.xfeatures2d`, contrib-only module, or other contrib API is imported by the tracked AXIS source.

## Decision for this preparation

- Do not uninstall, upgrade, or alter either package.
- Keep `opencv-python` as the proposed direct runtime dependency.
- Keep `opencv-contrib-python` documented as an environment duplicate, not as a second runtime requirement.
- Before any future clean-environment rebuild, test `opencv-python` alone and record camera/GUI results. Remove the duplicate only through an explicitly approved environment change.
