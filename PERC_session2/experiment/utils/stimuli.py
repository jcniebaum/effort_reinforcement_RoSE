"""Load and prepare PERC puzzle stimuli from puzzles.xlsx.

CUSTOMIZE THIS FILE for a different stimulus set.

Unlike the scene/matrix reference experiments (which preload a flat list of
ImageStim), PERC's stimuli are described by a spreadsheet and the PsychoPy
objects are built per-trial in trials.py. So this module returns a StimulusSet:
a list of per-trial puzzle-row dicts (in sheet order) that also carries the
image-path resolver used throughout the trial loop.
"""

from pathlib import Path

import pandas as pd


class StimulusSet(list):
    """A list of puzzle-row dicts that also carries the image-path resolver.

    Subclassing ``list`` (rather than returning the raw DataFrame) keeps the
    shared, byte-identical ``eyetracking.validate_experiment_setup`` happy: it
    does ``if not preloaded_images`` and ``len(...)``, which are unambiguous on
    a list but raise "truth value is ambiguous" on a bare DataFrame.
    """

    resolve_path = None


REQUIRED_COLUMNS = {
    "phase", "puzzle_image", "puzzle_id", "trial_id", "correct_answer",
    "num_answers", "puzzle_text", "puzzle_difficulty", "label",
}


def load_and_prepare_stimuli(base_dir, win_stim=None, exp_info=None,
                             puzzle_filename="puzzles.xlsx"):
    """Read puzzles.xlsx (in the stimuli/ folder), validate the
    required columns, and pre-resolve every referenced image path.

    Args:
        base_dir: the ``experiment/`` directory (framework convention).
        win_stim: accepted for signature parity with the framework contract;
            unused here because PsychoPy stimuli are built per-trial in trials.py.
        exp_info: accepted for parity; unused.

    Returns:
        StimulusSet: list of puzzle-row dicts in sheet order, with ``.resolve_path``.
    """
    base_dir = Path(base_dir)
    puzzle_path = base_dir / "stimuli" / puzzle_filename
    if not puzzle_path.exists():
        raise FileNotFoundError(f"Puzzle data file not found: {puzzle_path}")

    puzzle_data = pd.read_excel(puzzle_path)

    missing = REQUIRED_COLUMNS - set(puzzle_data.columns)
    if missing:
        raise ValueError(f"puzzles.xlsx missing required columns: {missing}")

    # Images are referenced relative to experiment/stimuli/ (e.g.
    # "puzzles/a9.jpg", "answers/a9_1.jpg", "images/correct_feedback.png"),
    # with the project root as a fallback search root.
    search_roots = [base_dir / "stimuli", base_dir.parent]

    def resolve_path(rel):
        if rel is None or (isinstance(rel, float) and pd.isna(rel)) or rel == "":
            return None
        rel = str(rel)
        if Path(rel).is_absolute() and Path(rel).exists():
            return rel
        for root in search_roots:
            candidate = root / rel
            if candidate.exists():
                return str(candidate)
        return None

    # Fail fast if any referenced image is missing.
    missing_files = []
    for _, row in puzzle_data.iterrows():
        if resolve_path(row["puzzle_image"]) is None:
            missing_files.append(row["puzzle_image"])
        n = int(row["num_answers"])
        for i in range(1, n + 1):
            if resolve_path(row.get(f"answer_{i}")) is None:
                missing_files.append(row.get(f"answer_{i}"))
    if missing_files:
        preview = "\n  - ".join(str(m) for m in missing_files[:10])
        extra = (
            f"\n  ...and {len(missing_files) - 10} more"
            if len(missing_files) > 10 else ""
        )
        raise FileNotFoundError(
            "Image files listed in puzzles.xlsx not found under "
            f"{[str(r) for r in search_roots]}:\n  - {preview}{extra}"
        )

    stimuli = StimulusSet(puzzle_data.to_dict(orient="records"))
    stimuli.resolve_path = resolve_path
    print(f"Loaded {len(stimuli)} puzzles from {puzzle_path.name}")
    return stimuli
