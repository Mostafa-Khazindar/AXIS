import os
import json
import csv
import datetime
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Any, List

# AXIS Color Palette
BG_DARK = "#08080a"
BG_LIGHT = "#131318"
TEXT_COLOR = "#e5e5ea"
ACCENT_COLOR = "#5eead4"
FONT = ("Consolas", 10)
TITLE_FONT = ("Consolas", 14, "bold")

SUS_QUESTIONS = [
    "1. I think that I would like to use this system frequently.",
    "2. I found the system unnecessarily complex.",
    "3. I thought the system was easy to use.",
    "4. I think that I would need the support of a technical person to be able to use this system.",
    "5. I found the various functions in this system were well integrated.",
    "6. I thought there was too much inconsistency in this system.",
    "7. I would imagine that most people would learn to use this system very quickly.",
    "8. I found the system very cumbersome to use.",
    "9. I felt very confident using the system.",
    "10. I needed to learn a lot of things before I could get going with this system."
]

NASA_TLX_SCALES = [
    ("Mental Demand", "How mentally demanding was controlling the interface?"),
    ("Physical Demand", "How physically tiring was holding hand gestures?"),
    ("Temporal Demand", "How hurried or rushed was the pace of the tasks?"),
    ("Performance", "How dissatisfied were you with your task success? (0=Perfect, 100=Failure)"),
    ("Effort", "How hard did you have to work to accomplish your performance?"),
    ("Frustration", "How irritated, stressed, or annoyed did you feel?"),
]


def calculate_sus(responses: List[int]) -> float:
    """Compute standard System Usability Scale score (0-100)."""
    total = 0
    for i, val in enumerate(responses):
        if (i + 1) % 2 != 0:
            total += val - 1
        else:
            total += 5 - val
    return total * 2.5


def calculate_nasa_tlx(ratings: List[int]) -> float:
    """Compute Raw NASA-TLX overall workload score (mean of 6 scales, 0-100)."""
    if not ratings:
        return 0.0
    return round(sum(ratings) / len(ratings), 1)


class SUSQuestionnaire:
    """
    Post-test survey window for System Usability Scale (SUS) + Raw NASA-TLX.
    """
    def __init__(self, master: tk.Tk | tk.Toplevel):
        self.master = master
        self.master.title("Post-Test Survey — SUS & NASA-TLX")
        self.master.configure(bg=BG_DARK)
        self.master.geometry("820x840")

        self.results_dir = os.path.join(os.path.dirname(__file__), "results")
        os.makedirs(self.results_dir, exist_ok=True)

        self.responses: List[tk.IntVar] = []
        self.tlx_vars: List[tk.IntVar] = []

        self._setup_ui()

    def _setup_ui(self) -> None:
        """Sets up the UI elements."""
        main_frame = tk.Frame(self.master, bg=BG_DARK)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        title_label = tk.Label(
            main_frame, text="Post-Test Survey — SUS & NASA-TLX",
            font=TITLE_FONT, bg=BG_DARK, fg=ACCENT_COLOR,
        )
        title_label.pack(pady=(0, 15))

        # Participant ID
        pid_frame = tk.Frame(main_frame, bg=BG_DARK)
        pid_frame.pack(fill=tk.X, pady=(0, 15))
        tk.Label(pid_frame, text="Participant ID:", font=FONT, bg=BG_DARK, fg=TEXT_COLOR).pack(side=tk.LEFT)
        self.pid_entry = tk.Entry(pid_frame, font=FONT, bg=BG_LIGHT, fg=TEXT_COLOR, insertbackground=TEXT_COLOR)
        self.pid_entry.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)

        # Scrollable body
        canvas = tk.Canvas(main_frame, bg=BG_DARK, highlightthickness=0)
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=BG_DARK)
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Part 1: SUS
        headers_frame = tk.Frame(scrollable_frame, bg=BG_DARK)
        headers_frame.pack(fill=tk.X, pady=(0, 10))
        tk.Label(headers_frame, text="Part 1 — SUS: Strongly Disagree (1)", font=FONT, bg=BG_DARK, fg=TEXT_COLOR).pack(side=tk.LEFT)
        tk.Label(headers_frame, text="Strongly Agree (5)", font=FONT, bg=BG_DARK, fg=TEXT_COLOR).pack(side=tk.RIGHT)

        for question in SUS_QUESTIONS:
            q_frame = tk.Frame(scrollable_frame, bg=BG_LIGHT, bd=1, relief=tk.SOLID)
            q_frame.pack(fill=tk.X, pady=4, padx=5)
            tk.Label(q_frame, text=question, font=FONT, bg=BG_LIGHT, fg=TEXT_COLOR, justify=tk.LEFT, wraplength=700).pack(anchor="w", padx=10, pady=4)
            rb_frame = tk.Frame(q_frame, bg=BG_LIGHT)
            rb_frame.pack(fill=tk.X, padx=10, pady=4)
            var = tk.IntVar(value=0)
            self.responses.append(var)
            for val in range(1, 6):
                tk.Radiobutton(
                    rb_frame, text=str(val), variable=var, value=val,
                    bg=BG_LIGHT, fg=TEXT_COLOR, selectcolor=BG_DARK,
                    activebackground=BG_LIGHT, activeforeground=ACCENT_COLOR, font=FONT,
                ).pack(side=tk.LEFT, expand=True)

        # Part 2: Raw NASA-TLX sliders
        tk.Label(
            scrollable_frame,
            text="Part 2 — NASA-TLX Workload (0 = Very Low, 100 = Very High)",
            font=TITLE_FONT, bg=BG_DARK, fg=ACCENT_COLOR,
        ).pack(anchor="w", pady=(20, 8), padx=5)

        for name, desc in NASA_TLX_SCALES:
            s_frame = tk.Frame(scrollable_frame, bg=BG_LIGHT, bd=1, relief=tk.SOLID)
            s_frame.pack(fill=tk.X, pady=4, padx=5)
            tk.Label(s_frame, text=f"{name}: {desc}", font=FONT, bg=BG_LIGHT, fg=TEXT_COLOR, justify=tk.LEFT, wraplength=700).pack(anchor="w", padx=10, pady=(4, 0))
            var = tk.IntVar(value=50)
            self.tlx_vars.append(var)
            tk.Scale(
                s_frame, from_=0, to=100, resolution=5, orient=tk.HORIZONTAL,
                variable=var, bg=BG_LIGHT, fg=ACCENT_COLOR, troughcolor=BG_DARK,
                highlightthickness=0, font=FONT,
            ).pack(fill=tk.X, padx=10, pady=(0, 6))

        tk.Button(
            scrollable_frame, text="Submit Responses", font=TITLE_FONT, bg=BG_DARK, fg=ACCENT_COLOR,
            activebackground=BG_LIGHT, activeforeground=ACCENT_COLOR, command=self._submit,
        ).pack(pady=20)

    def _calculate_sus(self) -> float:
        """Calculates the composite SUS score."""
        return calculate_sus([v.get() for v in self.responses])

    def _get_interpretation(self, score: float) -> str:
        """Gets interpretation label for SUS score."""
        if score < 50:
            return "Not Acceptable"
        elif score <= 70:
            return "Marginal"
        elif score <= 85:
            return "Acceptable"
        else:
            return "Excellent"

    def _submit(self) -> None:
        """Handles submission of SUS and NASA-TLX responses."""
        pid = self.pid_entry.get().strip()
        if not pid:
            messagebox.showwarning("Missing Information", "Please enter a Participant ID.")
            return

        for i, var in enumerate(self.responses):
            if var.get() == 0:
                messagebox.showwarning("Incomplete", f"Please answer question {i + 1}.")
                return

        sus_vals = [var.get() for var in self.responses]
        tlx_vals = [var.get() for var in self.tlx_vars]
        score = calculate_sus(sus_vals)
        interpretation = self._get_interpretation(score)
        tlx_score = calculate_nasa_tlx(tlx_vals)

        timestamp = datetime.datetime.now()
        ts_str = timestamp.strftime("%Y%m%d_%H%M%S")

        result_data = {
            "participant_id": pid,
            "timestamp": timestamp.isoformat(),
            "responses": sus_vals,
            "sus_score": score,
            "interpretation": interpretation,
            "nasa_tlx_subscales": {name: val for (name, _), val in zip(NASA_TLX_SCALES, tlx_vals)},
            "nasa_tlx_score": tlx_score,
        }

        json_path = os.path.join(self.results_dir, f"sus_{ts_str}.json")
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(result_data, f, indent=4)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save JSON result: {e}")
            return

        # Keep sus_results.csv schema unchanged for backward compatibility
        csv_path = os.path.join(self.results_dir, "sus_results.csv")
        file_exists = os.path.isfile(csv_path)
        try:
            with open(csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow(["Participant ID", "Timestamp", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10", "SUS Score", "Interpretation"])
                writer.writerow([pid, timestamp.isoformat()] + sus_vals + [score, interpretation])
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save SUS CSV result: {e}")
            return

        # Save NASA-TLX scores to dedicated CSV
        tlx_csv_path = os.path.join(self.results_dir, "nasa_tlx_results.csv")
        tlx_exists = os.path.isfile(tlx_csv_path)
        try:
            with open(tlx_csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not tlx_exists:
                    writer.writerow(["Participant ID", "Timestamp", "Mental", "Physical", "Temporal", "Performance", "Effort", "Frustration", "NASA-TLX Score"])
                writer.writerow([pid, timestamp.isoformat()] + tlx_vals + [tlx_score])
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save NASA-TLX CSV result: {e}")
            return

        msg = (
            f"SUS Score: {score} ({interpretation})\n"
            f"NASA-TLX Workload: {tlx_score} / 100\n\n"
            "Results saved successfully."
        )
        messagebox.showinfo("Submission Complete", msg)
        self.master.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = SUSQuestionnaire(root)
    root.mainloop()
