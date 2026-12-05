# AXIS Unified Repository

This branch combines the AXIS Desktop application and AXIS Web while preserving
their independent Git histories.

## Structure

- Desktop runtime remains at the repository root: `axis/`, `models/`, `data/`,
  `evaluation/`, `tests/`, `training/`, and `main.py`.
- The browser companion is isolated under `web/`.
- Web application entry files and browser-served assets are under `web/public/`.
- Web source modules are under `web/src/`.
- W1 conversion and parity artifacts are under `web/w1/`.

## History and workflow

The `web/` tree was imported with Git subtree without squash. The integration
commit has the Desktop development commit and the AXIS_Web commit as parents,
so both histories remain available. Desktop collaborators can continue using
the existing root-level commands; Web changes should be reviewed using paths
under `web/`.

## Deployment requirements

- Deploy only `web/public/` (or a future Web build output).
- Do not expose the repository root, Desktop Python files, datasets, academic
  documents, tester logs, participant records, or Desktop model files.
- Use HTTPS because webcam permission requires a secure browser context.
- Keep all camera processing client-side and do not add upload endpoints without
  explicit research and privacy approval.
- Keep deployment configuration separate from Desktop runtime configuration.

## Validation

Web browser regression pages are available at `web/public/w3-tests.html` and
`web/public/participant-flow-tests.html`. Desktop regression tests must be run
from the repository root with the approved Python 3.12 environment.
