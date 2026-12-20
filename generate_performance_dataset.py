"""Reproduce the 1,000 synthetic academic scenarios. No real student data."""
from pathlib import Path
import numpy as np
import pandas as pd


def generate(n=1000, seed=42):
    rng = np.random.default_rng(seed)
    study = np.round(rng.uniform(0, 6, n), 1)
    previous = rng.integers(20, 101, n)
    attendance = rng.integers(30, 101, n)
    assignment = rng.integers(0, 101, n)
    quiz = rng.integers(20, 101, n)
    revision = rng.integers(0, 101, n)
    # An invented relationship with noise, for supervised-learning demonstration.
    score = np.clip(
        .34 * previous + .23 * quiz + .14 * attendance + .13 * assignment
        + .11 * revision + .05 * (study / 6 * 100) + rng.normal(0, 5, n),
        0, 100,
    )
    return pd.DataFrame({
        "study_hours": study,
        "previous_exam_marks": previous,
        "attendance_percentage": attendance,
        "assignment_completion": assignment,
        "quiz_average": quiz,
        "topics_revised": revision,
        "assessment_score": score.round(1),
    })


if __name__ == "__main__":
    destination = Path(__file__).resolve().parent / "performance_dataset.csv"
    generate().to_csv(destination, index=False)
    print(f"Created {destination.name}: 1,000 synthetic records.")
