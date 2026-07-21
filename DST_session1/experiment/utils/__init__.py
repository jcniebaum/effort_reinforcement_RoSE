"""
DST experiment utilities, organized by concern.

Unlike the PERC/Rose01/Unity03 experiments (functional shared modules), DST
keeps its own proven architecture inside this package: an object-oriented
TrialBlock runner, dataclass configs, live window state in general_utils,
and a resume/recovery system richer than the shared framework's.
`experiment.py` imports submodules directly (from utils import general_utils,
from utils.dst_trials import ..., etc.).

Submodules:

    general_utils     windows/timing/session-info dialogs + resume/recovery/cleanup
    eyna_utils        EYNA calibration, eyetracker, verify check, section recalibration
    context           ExperimentContext / DebugConfig dataclasses
    dst_config        counterbalancing (group/iteration), colors/directions, image paths
    display_utils     visual constants + key-reminder stims (per-task)
    dst_instructions  instruction screens (per-task)
    trial_runner      TrialBlock base: list loading, output CSVs, session state, verify checks
    dst_trials        the 9 concrete DST block classes (per-task)

Migrated from the flat project-root layout 2026-07-14; module names kept to
preserve the `general_utils.win_stim`-style live-module-state references.
"""
