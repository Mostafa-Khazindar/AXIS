# AXIS Web Public Preview V0.1

The release directory `public-preview-v0.1/` is a static browser deployment artifact. It contains only the approved AXIS Web runtime, the verified browser model/runtime assets, third-party notices, and deterministic W1 parity fixtures required by the current self-check.

## Included

- `index.html`, runtime JavaScript, CSS, and presentation-only preview notices.
- `models/gesture_model.onnx`.
- MediaPipe Tasks Vision model/WASM assets and notices.
- ONNX Runtime Web assets.
- `w1/fixtures.json` and `w1/reference.json` for the existing 18-fixture parity check.

## Excluded

- Desktop Python source, models, datasets, evaluation logs, academic documents, and research records.
- Internal W1/W3/participant-flow browser test pages.
- Conversion scripts, training files, development documentation, and Git metadata.
- Participant identifiers, credentials, environment files, and centralized submission endpoints.

## Deployment constraints

- Serve the directory as static HTTPS content.
- Do not add analytics, uploads, databases, or participant-data collection.
- Keep the repository private and publish only this sanitized directory after review.
- Scroll is available but labeled **Experimental** until physical-camera validation is complete.
- Researcher analytics, HCI collection, SUS submission, and export remain under development.
