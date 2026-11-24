"""
main.py
───────
AXIS — Touchless Hand Gesture Interface
Canonical Entry Point for Academic Submission & Execution.
"""

import argparse
import sys
import os


def main():
    parser = argparse.ArgumentParser(
        description="AXIS - Touchless Hand Gesture Interface",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Usage examples:
  python main.py            Launch the AXIS GUI application (Default)
  python main.py --study    Launch the Participant Experiment & Tester Suite
  python main.py --eval     Run the ML Benchmark & Confusion Matrix Evaluator
  python main.py --analyze  Run the Statistical Analysis & Plot Generator
        """
    )
    parser.add_argument(
        "--study", action="store_true",
        help="Launch the Participant & Tester Experiment Suite"
    )
    parser.add_argument(
        "--eval", action="store_true",
        help="Evaluate ML model accuracy and generate confusion matrix"
    )
    parser.add_argument(
        "--analyze", action="store_true",
        help="Compute comparative statistics and generate evaluation bar charts"
    )

    args = parser.parse_args()

    if args.study:
        import tkinter as tk
        from evaluation.experiment_logger import TesterExperimentWindow
        root = tk.Tk()
        app = TesterExperimentWindow(root)
        root.mainloop()

    elif args.eval:
        from training.evaluate import main as eval_main
        model_p = os.path.join("models", "gesture_model.pkl")
        data_p  = os.path.join("data", "landmarks_sample.csv")
        sys.argv = [sys.argv[0], "--model", model_p, "--data", data_p]
        eval_main()

    elif args.analyze:
        from evaluation.analyze_study import analyze
        analyze()

    else:
        print("=" * 60)
        print("  AXIS — Touchless Hand Gesture Interface")
        print("=" * 60)
        from axis import UserInterface
        app = UserInterface()
        app.run()


if __name__ == "__main__":
    main()
