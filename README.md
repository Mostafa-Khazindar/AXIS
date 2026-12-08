# AXIS — Adaptive Vision-Based Touchless Hand Gesture Interface

> **For AI Assistants, Reports & Presentations:** Read **[FULL_PROJECT_CONTEXT_FOR_AI.md](FULL_PROJECT_CONTEXT_FOR_AI.md)** first — it contains the complete Desktop architecture, verified fixes, **59/59** test status, Stage 1 vs Stage 2 metrics, 2-phase study protocol, presentation/report outlines, and strict anti-hallucination rules (`TBD` vs verified numbers).

AXIS is a Windows Desktop Human-Computer Interaction (HCI) application in Python that translates natural webcam hand gestures into real-time OS mouse and keyboard commands with high accuracy, low latency, and Midas-Touch protection.

---

## Quick Start (Windows Desktop)

```powershell
# 1. First-time setup (Python 3.10–3.12)
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# 2. Launch AXIS GUI (or double-click RUN_AXIS.bat)
python main.py
```

### Additional Launch Modes & Evaluation Tools
```powershell
python main.py --study                                         # Launch Participant Experiment Suite (or RUN_TESTER_STUDY.bat)
python main.py --eval                                          # Evaluate ML model & Confusion Matrix (or RUN_EVALUATION.bat)
python main.py --analyze                                       # Generate comparative statistical charts
python -m evaluation.compare_stages --data data/landmarks_sample.csv  # Stage 1 (Rules) vs Stage 2 (Trained ML)
python -m unittest discover -s tests -p "test*.py"             # Run full automated test suite (59/59 tests)
```

---

## Gesture Vocabulary & Control Safeguards

| Gesture | Action | Safeguards |
|---|---|---|
| `open_palm` | Move Cursor (`MIDDLE_MCP` palm anchor) | Speed-adaptive EMA smoothing, `0.003` dead-zone, arms click, releases closing-intent cleanly (`< 0.55` rad) |
| `fist` | Left Click → Auto-Drag | Stationary = single click; hold & move `>= 0.035` = drag (`6 px` anti-double-click nudge); opening palm drops immediately |
| `point` | Right Click | Armed single right click (`0.50s` cooldown) |
| `peace` | Variable Scroll Mode | Palm vertical displacement with `0.03` neutral zone and OS-native Windows `±120` wheel notches |
| `pinch` | Zoom Mode | Supports pinched vertical motion or thumb-index spread via `Ctrl + wheel` (`finally: keyUp("ctrl")`) |
| `thumbs_up` | Switch Window (`Alt+Tab`) | Protected by `_is_valid_thumbs_up()` geometric veto + `0.70` confidence threshold (`1.2s` cooldown) |
| `ok_sign` | Confirm (`Enter`) | Detected strictly via geometry (`0.60s` cooldown) |

---

## Verification & Evaluation Summary

- **Automated Unit & Regression Tests:** **59 / 59 OK** (`tests/`).
- **Stage 1 (Rules Baseline) vs Stage 2 (Trained SVM) on `data/landmarks_sample.csv` (1,500 synthetic dev samples):** `70.00%` Accuracy / `0.6167` Macro F1 → `80.00%` Accuracy / `0.7294` Macro F1.
- **User Study Suite Ready (`evaluation/`):** Includes Phase 1 Controlled Tasks + Phase 2 Free Exploration + combined **SUS + Raw NASA-TLX** post-test survey ([docs/EVALUATION_PLAN.md](docs/EVALUATION_PLAN.md)). Live human-participant study results remain **`TBD`** until trials are executed.
