"""
Experiment Context
==================

ExperimentContext holds all shared state for one session: windows, eyetracker,
output directories, subject info, and debug settings.

Passing ctx as an explicit argument makes every function's dependencies visible.
Compare to the old approach where win_stim/win_gui were module-level globals in
general_utils.py and dst_utils.py — with globals you cannot tell which functions
depend on which state without reading every line.

Usage:
    ctx = ExperimentContext(
        win_stim=win_stim,
        win_gui=win_gui,
        eyetracker=eyetracker,
        eyna_data_file=eyna_data_file,
        behavioral_dir=behavioral_dir,
        exp_info=exp_info,
        list_prefix=list_prefix,
        image_paths=image_paths,
        debug=DebugConfig(enabled=True, skip_to_step="11a", auto_keypress=True),
    )
    if ctx.should_run("10b1"):
        ...
"""

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class DebugConfig:
    """
    Controls all debug/testing features.

    Keep this in one place so toggling debug mode is a single line change,
    not a hunt through module globals.
    """
    enabled: bool = False
    # Route output to data/dev/ (fresh per-run folder, no overwrite concern).
    # Independent of `enabled` — you can have dev_run=True with debug features off
    # (e.g. manual keypresses but isolated output) or debug features on with a real
    # participant folder (e.g. verbose logging in a genuine run).
    dev_run: bool = False
    # Skip instruction screens (saves time during development runs)
    skip_instructions: bool = False
    # Automatically inject a keypress instead of waiting for the participant
    auto_keypress: bool = False
    auto_keypress_delay: float = 0.1   # seconds to wait before injecting key
    # Jump partway into the experiment; earlier stages are skipped
    skip_to_step: Optional[str] = None
    # Simulate eye tracking without hardware (returns fixed gaze at centre)
    mock_eyetracker: bool = False



@dataclass
class ExperimentContext:
    """
    All shared experiment state in one place.

    Fields are required at construction time (after setup completes) so there
    is no risk of using a None window or a missing output directory mid-trial.

    Mutable state (median_response_time_baseline, absolute_trial_num) starts at
    a sensible default and is updated by trial blocks as the session progresses.
    """

    # --- Display ---
    win_stim: Any         # PsychoPy Window shown to participant
    win_gui: Any          # PsychoPy Window shown to experimenter

    # --- Eye tracking ---
    eyetracker: Optional[Any]    # Eyetracker object; None if behavioural-only

    # --- Output ---
    eyna_data_file: Any          # Open file handle for EYNA timing log
    behavioral_dir: Path         # Directory for per-stage behavioural CSVs
    start_time_str: str          # Experiment start timestamp "YYYYMMDD_HHMM"; used
                                 # as suffix for all per-run output files so runs
                                 # within the same day can be distinguished.

    # --- Experiment configuration ---
    exp_info: dict               # From PsychoPy dialog (Subject #, Group #, …)
    list_prefix: str             # 'stimuli/list/group1/' or 'stimuli/list/group2/'
    image_paths: dict            # All image file paths (from dst_config.get_image_paths())

    # --- Debug ---
    debug: DebugConfig = field(default_factory=DebugConfig)

    # --- Eye tracking extras (optional, set after setup) ---
    verify_check: Optional[Any] = None  # VerifyCheck object; always set after setup_eyetracking_system().
                                        # eye_tracking_enabled=False lives on eyetracker, not here.

    # --- Mutable session state ---
    # Median correct-response time from baseline; used for RT-based rewards.
    median_response_time_baseline: Optional[float] = None
    # Increments with every trial across the whole session; used to sync
    # behavioural and eye-tracking data files during analysis.
    absolute_trial_num: int = 0

    # ------------------------------------------------------------------ #
    # Convenience properties                                               #
    # ------------------------------------------------------------------ #

    @property
    def subject_id(self) -> str:
        return str(self.exp_info["Subject #"])

    @property
    def group_id(self) -> int:
        return int(self.exp_info["Group #"])

    # ------------------------------------------------------------------ #
    # Debug helpers                                                        #
    # ------------------------------------------------------------------ #

    def should_run(self, step_id: str) -> bool:
        """
        Return True if this step should execute.

        In normal mode: always True.
        In debug mode with skip_to_step set: True only for steps >= skip_to_step.

        Examples:
            ctx.should_run("10a")    # True if skip_to_step <= "10a"
            ctx.should_run("11c")    # True if skip_to_step <= "11c"
        """
        if not self.debug.enabled or not self.debug.skip_to_step:
            return True
        result = _parse_step(step_id) >= _parse_step(self.debug.skip_to_step)
        if not result:
            logger.debug("Skipping step %s (skip_to_step=%s)", step_id, self.debug.skip_to_step)
        return result


# ------------------------------------------------------------------ #
# Module-level helpers                                               #
# ------------------------------------------------------------------ #

def _parse_step(step_id: str) -> tuple:
    """
    Convert a step string like '10a2b' into a comparable tuple (10, 'a', 2, 'b').
    Mixed int/str tuples sort correctly: (10, 'a') < (10, 'b') < (11,).
    """
    parts = re.findall(r'(\d+|[a-z]+)', step_id.lower())
    return tuple(int(p) if p.isdigit() else p for p in parts)
