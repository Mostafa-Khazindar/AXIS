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

class SUSQuestionnaire:
    """
    A standalone Tkinter window for conducting a System Usability Scale (SUS) questionnaire.
    """
    def __init__(self, master: tk.Tk | tk.Toplevel):
        self.master = master
        self.master.title("System Usability Scale (SUS)")
        self.master.configure(bg=BG_DARK)
        self.master.geometry("800x800")
        
        self.results_dir = os.path.join(os.path.dirname(__file__), "results")
        os.makedirs(self.results_dir, exist_ok=True)
        
        self.responses: List[tk.IntVar] = []
        
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Sets up the UI elements."""
        main_frame = tk.Frame(self.master, bg=BG_DARK)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        title_label = tk.Label(main_frame, text="System Usability Scale (SUS) Questionnaire", font=TITLE_FONT, bg=BG_DARK, fg=ACCENT_COLOR)
        title_label.pack(pady=(0, 20))
        
        # Participant ID
        pid_frame = tk.Frame(main_frame, bg=BG_DARK)
        pid_frame.pack(fill=tk.X, pady=(0, 20))
        pid_label = tk.Label(pid_frame, text="Participant ID:", font=FONT, bg=BG_DARK, fg=TEXT_COLOR)
        pid_label.pack(side=tk.LEFT)
        self.pid_entry = tk.Entry(pid_frame, font=FONT, bg=BG_LIGHT, fg=TEXT_COLOR, insertbackground=TEXT_COLOR)
        self.pid_entry.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
        
        # Canvas for scrollable area
        canvas = tk.Canvas(main_frame, bg=BG_DARK, highlightthickness=0)
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=BG_DARK)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Questions
        headers_frame = tk.Frame(scrollable_frame, bg=BG_DARK)
        headers_frame.pack(fill=tk.X, pady=(0, 10))
        tk.Label(headers_frame, text="Strongly Disagree (1)", font=FONT, bg=BG_DARK, fg=TEXT_COLOR).pack(side=tk.LEFT)
        tk.Label(headers_frame, text="Strongly Agree (5)", font=FONT, bg=BG_DARK, fg=TEXT_COLOR).pack(side=tk.RIGHT)
        
        for i, question in enumerate(SUS_QUESTIONS):
            q_frame = tk.Frame(scrollable_frame, bg=BG_LIGHT, bd=1, relief=tk.SOLID)
            q_frame.pack(fill=tk.X, pady=5, padx=5)
            
            q_label = tk.Label(q_frame, text=question, font=FONT, bg=BG_LIGHT, fg=TEXT_COLOR, justify=tk.LEFT, wraplength=700)
            q_label.pack(anchor="w", padx=10, pady=5)
            
            rb_frame = tk.Frame(q_frame, bg=BG_LIGHT)
            rb_frame.pack(fill=tk.X, padx=10, pady=5)
            
            var = tk.IntVar(value=0)
            self.responses.append(var)
            
            for val in range(1, 6):
                rb = tk.Radiobutton(
                    rb_frame, text=str(val), variable=var, value=val,
                    bg=BG_LIGHT, fg=TEXT_COLOR, selectcolor=BG_DARK, activebackground=BG_LIGHT, activeforeground=ACCENT_COLOR,
                    font=FONT
                )
                rb.pack(side=tk.LEFT, expand=True)
                
        # Submit button
        submit_btn = tk.Button(
            scrollable_frame, text="Submit Responses", font=TITLE_FONT, bg=BG_DARK, fg=ACCENT_COLOR,
            activebackground=BG_LIGHT, activeforeground=ACCENT_COLOR, command=self._submit
        )
        submit_btn.pack(pady=20)

    def _calculate_sus(self) -> float:
        """Calculates the composite SUS score."""
        total = 0
        for i, var in enumerate(self.responses):
            val = var.get()
            q_num = i + 1
            if q_num % 2 != 0: # Odd
                total += (val - 1)
            else: # Even
                total += (5 - val)
        return total * 2.5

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
        """Handles submission of the questionnaire."""
        pid = self.pid_entry.get().strip()
        if not pid:
            messagebox.showwarning("Missing Information", "Please enter a Participant ID.")
            return
            
        for i, var in enumerate(self.responses):
            if var.get() == 0:
                messagebox.showwarning("Incomplete", f"Please answer question {i+1}.")
                return
                
        score = self._calculate_sus()
        interpretation = self._get_interpretation(score)
        
        timestamp = datetime.datetime.now()
        ts_str = timestamp.strftime("%Y%m%d_%H%M%S")
        
        result_data = {
            "participant_id": pid,
            "timestamp": timestamp.isoformat(),
            "responses": [var.get() for var in self.responses],
            "sus_score": score,
            "interpretation": interpretation
        }
        
        # Save JSON
        json_path = os.path.join(self.results_dir, f"sus_{ts_str}.json")
        try:
            with open(json_path, 'w') as f:
                json.dump(result_data, f, indent=4)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save JSON result: {e}")
            return
            
        # Append to CSV
        csv_path = os.path.join(self.results_dir, "sus_results.csv")
        file_exists = os.path.isfile(csv_path)
        
        try:
            with open(csv_path, 'a', newline='') as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow(["Participant ID", "Timestamp", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10", "SUS Score", "Interpretation"])
                
                row = [pid, timestamp.isoformat()] + result_data["responses"] + [score, interpretation]
                writer.writerow(row)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save CSV result: {e}")
            return
            
        msg = f"SUS Score: {score}\nInterpretation: {interpretation}\n\nResults saved successfully."
        messagebox.showinfo("Submission Complete", msg)
        self.master.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = SUSQuestionnaire(root)
    root.mainloop()
