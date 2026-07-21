"""Experimenter/subject info dialog and per-session CSV file setup.

This module is experiment-agnostic:
  - The experiment name is auto-derived from the enclosing folder name.
  - The CSV header is passed in from experiment.py via `csv_header=...`.
"""

from pathlib import Path
from typing import Any, Dict, TextIO, Tuple

from psychopy import core, gui


def setup_experiment_info(csv_header: str) -> Tuple[Dict[str, Any], TextIO, Path]:
    """Show dialog box for experiment information and create data file.

    Args:
        csv_header: Full first line of the data file (include trailing newline).
            Must match the column order written by run_single_trial in trials.py.
    """
    # `base_dir` is the experiment/ directory (parent of this utils package).
    # The project name (e.g. "Rose01", "Unity03") is one level above that.
    base_dir = Path(__file__).resolve().parent.parent
    experiment_name = base_dir.parent.name

    while True:
        exp_info = {
            "Experiment": experiment_name,
            "Experimenter": "",
            "Subject #": "",
            "Trial": 1,
        }

        dlg = gui.DlgFromDict(exp_info, title="Experiment Information")
        if not dlg.OK:
            core.quit()

        # Add path to pass to EYNA (if available)
        exp_info.update({"Path": base_dir})

        data_dir = base_dir.parent / "data" / "experiment"
        data_dir.mkdir(parents=True, exist_ok=True)
        filename = (
            data_dir / f"subject_{exp_info['Subject #']}_{exp_info['Experimenter']}.csv"
        )

        if filename.exists():
            print(
                f"WARNING: Data file already exists for Subject {exp_info['Subject #']}"
            )
            print(f"   File: {filename}")

            overwrite_dlg = gui.Dlg(title="Subject Already Exists")
            overwrite_dlg.addText(
                f"Data file already exists for Subject {exp_info['Subject #']}:"
            )
            overwrite_dlg.addText(f"{filename}")
            overwrite_dlg.addText("")
            overwrite_dlg.addText("What would you like to do?")
            overwrite_dlg.addField(
                "Action:",
                choices=[
                    "Cancel and re-enter subject info",
                    "Overwrite existing data",
                    "Exit experiment",
                ],
            )

            overwrite_data = overwrite_dlg.show()

            if not overwrite_dlg.OK or overwrite_data[0] == "Exit experiment":
                print("Experiment cancelled by user.")
                core.quit()
            elif overwrite_data[0] == "Cancel and re-enter subject info":
                print("Re-entering subject information...")
                continue
            elif overwrite_data[0] == "Overwrite existing data":
                print(f"Overwriting existing data for Subject {exp_info['Subject #']}")
                backup_path = filename.with_suffix(".csv.backup")
                try:
                    filename.rename(backup_path)
                except Exception as e:
                    print(f"   Warning: Could not create backup: {e}")
                break
        else:
            print(f"Creating new data file for Subject {exp_info['Subject #']}")
            break

    dataFile = open(filename, "w")
    dataFile.write(csv_header)

    return exp_info, dataFile, base_dir
