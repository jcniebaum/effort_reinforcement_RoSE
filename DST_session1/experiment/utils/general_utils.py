"""
General Utilities for PsychoPy Experiments

This file contains commonly used utility functions that rarely need
modification.

The only thing users will modify here is to set the configuration
constants based on their monitor properties.

"""

################################################################
# IMPORTS
################################################################

from psychopy import visual, core, event, gui, monitors
import json, logging, re, shutil, subprocess
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, TextIO, List
from datetime import datetime
from .context import DebugConfig

logger = logging.getLogger(__name__)

################################################################
# CONFIGURATION CONSTANTS
################################################################

# Monitor settings (modify these for your display setup)
MONITOR_WIDTH_CM = 52.5            # Physical width of monitor in cm
VIEWING_DISTANCE_CM = 68           # Distance from participant to screen in cm
MONITOR_RESOLUTION = (1920, 1080)  # Screen resolution in pixels
MONITOR_REFRESH_RATE = 60          # Monitor refresh rate in Hz

# Window settings
GUI_SCREEN_INDEX  = 0       # Screen number for experimenter GUI
STIM_SCREEN_INDEX = 1       # Screen number for participant display
# Background blue options (rgb255): mid-blue=(80,115,165), dark=(68,100,153), darker=(55,85,140)
GUI_BACKGROUND_COLOR  = (10, 10, 10)    # Dark for experimenter GUI (rgb255) — the EYNA calibration UI inherits this window color
STIM_BACKGROUND_COLOR = (55, 85, 140)   # Mid-blue for participant screen (rgb255)

# Runtime color constants in PsychoPy's rgb (-1..1) convention, derived from the
# rgb255 values above so both representations always stay in sync.

# Debug defaults — configured by dst_main_experiment_s1.py at startup.
# Values here are all disabled so accidental imports don't enable debug mode.
DEBUG_CONFIG = DebugConfig()
################################################################
# WINDOW AND MONITOR SETUP
################################################################

win_stim = None
win_gui = None

def setup_windows() -> Tuple[visual.Window, visual.Window]:
    """Create PsychoPy windows for dual-screen experiment setup."""
    # EYNA GUI monitor (for experimenter interface)
    mon_gui = setup_monitor(
        name="eyna",
        width=MONITOR_WIDTH_CM,
        distance=VIEWING_DISTANCE_CM,
        size=MONITOR_RESOLUTION,
        units="pix",
    )

    # Stimulus monitor (for participant viewing)
    mon_stim = setup_monitor(
        name="psychopy",
        width=MONITOR_WIDTH_CM,
        distance=VIEWING_DISTANCE_CM,
        size=MONITOR_RESOLUTION,
        units="pix",
    )

    win_gui = visual.Window(
        size=MONITOR_RESOLUTION,
        screen=GUI_SCREEN_INDEX,
        fullscr=True,
        color=GUI_BACKGROUND_COLOR,
        colorSpace="rgb255",
        units="height",
        monitor=mon_gui,
    )

    win_stim = visual.Window(
        size=MONITOR_RESOLUTION,
        screen=STIM_SCREEN_INDEX,
        fullscr=True,
        color=STIM_BACKGROUND_COLOR,
        colorSpace="rgb255",
        units="height",
        monitor=mon_stim,
        useFBO=True,
        waitBlanking=True
    )

    # Flip windows to initialize
    win_stim.flip()
    win_gui.flip()

    logger.info("Windows created — GUI: %s, Stimulus: %s", win_gui.size, win_stim.size)
    logger.debug("Monitors — GUI: %s, Stimulus: %s", mon_gui.name, mon_stim.name)
    return win_gui, win_stim


def setup_monitor(
    name: str = "testMonitor",
    width: float = 53,
    distance: float = 57,
    size: Tuple[int, int] = (1920, 1080),
    units: str = "deg"
) -> monitors.Monitor:
    """Set up a monitor using PsychoPy's Monitor Center."""
    mon = monitors.Monitor(name)
    mon.setWidth(width)
    mon.setDistance(distance)
    mon.setSizePix(size)
    mon.saveMon()
    return mon


################################################################
# TIMING SYSTEM
################################################################

def setup_timing_system(
    win_stim: visual.Window,
    trial_duration_ms: Optional[int] = None,
    monitor_refresh_rate: int = MONITOR_REFRESH_RATE
) -> Tuple[core.Clock, Dict[str, Any]]:
    """
    Set up synchronized timing system for precise stimulus presentation.

    Args:
        win_stim: PsychoPy stimulus window
        trial_duration_ms: Fixed trial duration in ms, or None for self-paced trials
        monitor_refresh_rate: Monitor refresh rate in Hz
    """
    # Synchronize timing between PsychoPy and global clock (EYNA)
    win_time_now = win_stim.getFutureFlipTime(clock=None)
    global_clock = core.Clock()
    global_clock.addTime(win_time_now)

    # Log initial timing for verification
    win_time_initial = win_stim.getFutureFlipTime(clock=None)
    global_time_initial = global_clock.getTime()
    logger.debug("Timing sync — Window: %.3f, Global: %.3f", win_time_initial, global_time_initial)

    timing_params = {
        "monitor_refresh_rate": monitor_refresh_rate,
        "trial_duration": trial_duration_ms,  # None for self-paced
        "warm_up_frames": round(600 / 1000 * monitor_refresh_rate),  # 600ms warm-up
    }

    # Calculate frames per trial (only if fixed duration specified)
    if trial_duration_ms is not None:
        timing_params["frames_per_trial"] = round(
            trial_duration_ms / 1000 * monitor_refresh_rate
        )

        # Calculate actual duration achieved
        actual_duration = timing_params["frames_per_trial"] / monitor_refresh_rate * 1000
        if abs(actual_duration - trial_duration_ms) > 1:
            logger.warning("Timing adjusted: requested %dms, actual %.1fms",
                           trial_duration_ms, actual_duration)
    else:
        timing_params["frames_per_trial"] = None  # Self-paced trials

    if trial_duration_ms is not None:
        logger.info("Timing configured — %d frames at %dHz",
                    timing_params['frames_per_trial'], monitor_refresh_rate)
    else:
        logger.info("Timing configured — self-paced trials at %dHz", monitor_refresh_rate)

    return global_clock, timing_params

def prepare_experiment_warmup(win_stim: visual.Window, timing_params: Dict[str, Any]) -> None:
    """Run warm-up period to improve timing accuracy for first trial."""
    warm_up_frames = timing_params["warm_up_frames"]
    logger.debug("Running %d warm-up frames...", warm_up_frames)
    for frame in range(warm_up_frames):
        win_stim.flip()
    logger.debug("Warm-up complete")


################################################################
# EXPERIMENT INFO AND DATA FILES
################################################################

def create_session_directory(base_dir: Path, subject_id: str, start_time_str: str, dev_mode: bool = False) -> Tuple[Path, Path, Path]:
    """
    Ensure the standard template data tree (shared with PERC/Rose01/Unity03):

        data/experiment/        behavioral CSVs + EYNA timing CSV + session state
        data/EYNA/calibration/  written by EYNA (path derived from exp_info['Path'])
        data/EYNA/recorded/     raw gaze, one subject_{id}/ folder per participant
        data/logs/              launcher logs + session_info summaries

    All filenames embed the subject and start_time_str (YYYYMMDD_HHMM), so
    same-day reruns coexist in the shared folders without collision.
    Dev runs are isolated under data/dev/ with the same shape.

    Args:
        start_time_str: "YYYYMMDD_HHMM" captured once at experiment start.

    Returns:
        Tuple of (data_root, eyna_dir, behavioral_dir)
    """
    data_root = base_dir.parent / "data"
    if dev_mode:
        data_root = data_root / "dev"

    behavioral_dir = data_root / "experiment"
    eyna_dir = data_root / "EYNA"

    behavioral_dir.mkdir(parents=True, exist_ok=True)
    (eyna_dir / "calibration").mkdir(parents=True, exist_ok=True)
    (eyna_dir / "recorded").mkdir(parents=True, exist_ok=True)
    (data_root / "logs").mkdir(parents=True, exist_ok=True)

    logger.debug("Data root: %s", data_root)
    return data_root, eyna_dir, behavioral_dir


def _session_state_path(base_dir: Path, subject_id: str, start_time_str: str) -> Path:
    """Per-subject session-state file inside data/experiment/.

    Date-only suffix (not time) so a crash-and-relaunch on the same day finds
    the state written by the crashed run. Matches TrialBlock._state_file_path.
    """
    date = start_time_str[:8]
    state_dir = base_dir.parent / "data" / "experiment"
    state_dir.mkdir(parents=True, exist_ok=True)
    return state_dir / f"session_state_{subject_id}_{date}.json"

def setup_experiment_info(session: str = "1") -> Tuple[Dict[str, Any], TextIO, Path]:
    """
    Experiment setup — two dialogs, with conditional conflict handling.

    Args:
        session: session number shown (read-only) in the dialog and stamped
            into exp_info ("1" for DST_session1, "2" for DST_session2 — the
            two projects share this module byte-identically).

    Dialog 1 (always):
        Experimenter, Subject #, Session (fixed), Developer options

    If Experimenter != "DEV" and an existing session dir is found:
        Developer options = True  →  Dialog 2 includes Action dropdown
        Developer options = False →  Read-only info dialog (always resumes)

    Dialog 2 (only if Developer options checked):
        DEV RUN, Debug mode, Skip instructions, Auto keypress, Keypress delay,
        Skip to step, Session state (fixed).
        If an existing session exists: also shows Action dropdown.

    If Experimenter == "DEV": skip conflict check entirely (dev runs are isolated).

    Returns
    -------
    (exp_info, eyna_data_file, base_dir, behavioral_dir, eyna_dir)
    """
    # experiment/ directory (this module lives in experiment/utils/). Stimulus
    # paths are relative to it; the data/ tree lives beside it at project root.
    base_dir = Path(__file__).resolve().parents[1]
    start_time = datetime.now()
    start_time_str = start_time.strftime("%Y%m%d_%H%M")

    debug_enabled = DEBUG_CONFIG.enabled

    # ── Dialog 1: Participant info ──────────────────────────────────── #
    dlg1_info = {
        "Experimenter":      "",
        "Subject #":         "",
        "Session":           session,
        "Developer options": False,
    }
    dlg1 = gui.DlgFromDict(
        dlg1_info,
        title="Experiment Setup",
        order=["Experimenter", "Subject #", "Session", "Developer options"],
        fixed=["Session"],
    )
    if not dlg1.OK:
        core.quit()

    subject_id        = str(dlg1_info["Subject #"]).strip()
    experimenter      = str(dlg1_info["Experimenter"]).strip()
    developer_options = bool(dlg1_info["Developer options"])
    # Any experimenter name containing "DEV" (case-insensitive) routes to isolated
    # data/dev/ dirs and skips the conflict check. Matches "DEV", "Dev Jesse", etc.
    is_dev_identity   = "DEV" in experimenter.upper()

    # ── Check for existing session ──────────────────────────────────── #
    # Skip for DEV experimenter — dev runs land in data/dev/ so there is no clash.
    existing_session_dir = None
    last_completed_step  = None
    current_step         = None
    session_action       = "fresh_run"   # updated below if existing session found
    session_reason       = ""
    existing_state_file  = None

    if not is_dev_identity:
        existing_state_file = _find_existing_session_state(base_dir, subject_id)
        if existing_state_file:
            state = _read_session_state_file(existing_state_file)
            last_completed_step = state.get("last_completed_step")   # None if not yet written
            current_step        = state.get("current_step")          # set at block start; if != last_completed, may have crashed mid-block

    # ── Dialog 2: Developer options ─────────────────────────────────────── #
    if developer_options:
        # Build a human-readable session status line.
        # current_step is written at block start; if it differs from last_completed_step,
        # the session may have crashed mid-block (between current_step and last_completed_step).
        if last_completed_step:
            last_step_display = last_completed_step
        elif current_step:
            last_step_display = f"{current_step} (in progress — may have crashed)"
        else:
            last_step_display = "N/A"

        autofill_step = last_completed_step or (DEBUG_CONFIG.skip_to_step or "")

        # Experimenter and Subject # are read-only in Dialog 2 (confirmed from Dialog 1).
        # Action: dropdown when existing session exists; fixed "N/A" otherwise.
        # Skip to step: editable, pre-filled from last completed step if resuming
        #   (developer can change to resume from an earlier step if needed).
        dlg2_info = {
            "Dry run":            debug_enabled,
            "Experimenter":       experimenter,
            "Subject #":          subject_id,
            "Last session step":  last_step_display,
            "Action":             ["Resume", "Start new"] if existing_session_dir else "N/A",
            "Skip to step":       autofill_step,
            "Debug mode":         debug_enabled,
            "Skip instructions":  DEBUG_CONFIG.skip_instructions,
            "Auto keypress":      DEBUG_CONFIG.auto_keypress,
            "Keypress delay (s)": DEBUG_CONFIG.auto_keypress_delay,
        }
        dlg2_fixed = ["Experimenter", "Subject #", "Last session step"] + ([] if existing_session_dir else ["Action"])

        dlg2 = gui.DlgFromDict(
            dlg2_info,
            title="Developer Options",
            order=[
                "Dry run", "Experimenter", "Subject #",
                "Last session step", "Action", "Skip to step",
                "Debug mode", "Skip instructions", "Auto keypress", "Keypress delay (s)",
            ],
            fixed=dlg2_fixed,
        )
        if not dlg2.OK:
            core.quit()

        DEBUG_CONFIG.dev_run             = bool(dlg2_info["Dry run"])
        DEBUG_CONFIG.enabled             = bool(dlg2_info["Debug mode"])
        DEBUG_CONFIG.skip_instructions   = bool(dlg2_info["Skip instructions"])
        DEBUG_CONFIG.auto_keypress       = bool(dlg2_info["Auto keypress"])
        DEBUG_CONFIG.auto_keypress_delay = float(dlg2_info["Keypress delay (s)"])
        raw_step = str(dlg2_info["Skip to step"]).strip()
        DEBUG_CONFIG.skip_to_step = raw_step if raw_step else None
        # If skip_to_step is set, debug mode must be on for should_run() to use it.
        if DEBUG_CONFIG.skip_to_step and not DEBUG_CONFIG.enabled:
            DEBUG_CONFIG.enabled = True
            logger.warning("skip_to_step '%s' set without Debug mode — enabling automatically",
                           DEBUG_CONFIG.skip_to_step)

        # Handle action when an existing session was found
        if existing_state_file:
            action = dlg2_info.get("Action", "Resume")
            if action == "Start new":
                replaced_dir = _replace_session_data(base_dir, subject_id, start_time_str)
                logger.info("DEV: Old data moved to %s — fresh state", replaced_dir)
                _update_session_state_file(
                    _session_state_path(base_dir, subject_id, start_time_str),
                    last_completed_step=None,
                    start_new_at=start_time_str)
                last_completed_step  = None
                DEBUG_CONFIG.skip_to_step = None   # Starting fresh — clear autofilled step
                session_action = "start_new"
            else:  # Resume
                # Autofill skip_to_step from last completed step if experimenter left it blank
                if not DEBUG_CONFIG.skip_to_step:
                    DEBUG_CONFIG.skip_to_step = last_completed_step
                logger.info("DEV resume: will start from step '%s'", DEBUG_CONFIG.skip_to_step)
                _update_session_state_file(
                    _session_state_path(base_dir, subject_id, start_time_str),
                    resumed_at=start_time_str,
                    resumed_from_step=last_completed_step,
                    skip_to_step=DEBUG_CONFIG.skip_to_step)
                session_action = "resume"

    elif existing_state_file:
        # Non-dev path with existing session: show info + Resume/Start new choice.
        if last_completed_step:
            resuming_from = last_completed_step
        elif current_step:
            resuming_from = f"{current_step} (in progress — may have crashed)"
        else:
            resuming_from = "(no step data)"

        resume_info = {
            "Participant":         subject_id,
            "Resuming from":       resuming_from,
            "Resume/Restart note": "",
            "Action":              ["Resume", "Start new"],
        }
        resume_dlg = gui.DlgFromDict(
            resume_info,
            title="Existing session found",
            order=["Participant", "Resuming from", "Resume/Restart note", "Action"],
            fixed=["Participant", "Resuming from"],
        )
        if not resume_dlg.OK:
            core.quit()

        reason = str(resume_info["Resume/Restart note"]).strip()

        session_reason = reason
        if resume_info["Action"] == "Start new":
            replaced_dir = _replace_session_data(base_dir, subject_id, start_time_str)
            logger.info(
                "START NEW — participant %s, old data moved to %s, reason: '%s'",
                subject_id, replaced_dir, reason or "(none given)",
            )
            _update_session_state_file(
                _session_state_path(base_dir, subject_id, start_time_str),
                last_completed_step=None,
                start_new_at=start_time_str)
            session_action = "start_new"
            # Fresh run — no step-skip needed
            DEBUG_CONFIG.enabled           = False
            DEBUG_CONFIG.skip_to_step      = None
            DEBUG_CONFIG.skip_instructions = False
            DEBUG_CONFIG.auto_keypress     = False
            DEBUG_CONFIG.dev_run           = False
        else:  # Resume
            logger.info(
                "RESUME — participant %s, resuming from step '%s', reason: '%s', state file: %s",
                subject_id, last_completed_step or "(beginning)", reason or "(none given)",
                existing_state_file,
            )
            session_action = "resume"
            # Enable step-skip silently — no other debug features.
            # If last_completed_step is None (no step data), skip_to_step stays None
            # and should_run() returns True for everything (runs from the beginning).
            DEBUG_CONFIG.enabled           = bool(last_completed_step)
            DEBUG_CONFIG.skip_to_step      = last_completed_step
            DEBUG_CONFIG.skip_instructions = False
            DEBUG_CONFIG.auto_keypress     = False
            DEBUG_CONFIG.dev_run           = False
            _update_session_state_file(
                _session_state_path(base_dir, subject_id, start_time_str),
                resumed_at=start_time_str,
                resumed_from_step=last_completed_step,
                skip_to_step=DEBUG_CONFIG.skip_to_step)

    else:
        # Normal fresh run, no developer options
        DEBUG_CONFIG.enabled           = False
        DEBUG_CONFIG.skip_instructions = False
        DEBUG_CONFIG.auto_keypress     = False
        DEBUG_CONFIG.skip_to_step      = None
        DEBUG_CONFIG.dev_run           = False

    dev_mode = DEBUG_CONFIG.dev_run

    exp_info = {
        # Project folder name (e.g. "DST_session1") — shown in the EYNA
        # calibration UI, so the two DST projects self-label correctly while
        # sharing this module byte-identically.
        "Experiment":   base_dir.parent.name,
        "Experimenter": experimenter,
        "Subject #":    subject_id,
        "Session":      session,
        "Trial":        1,   # Required by EYNA internals (button_controller.py)
    }
    exp_info["start_time_str"] = start_time_str

    session_dir, eyna_dir, behavioral_dir = create_session_directory(
        base_dir, subject_id, start_time_str, dev_mode=dev_mode
    )

    exp_info["Group #"] = (int(subject_id) % 2) + 1
    logger.debug("Calculated group ID: %d", exp_info["Group #"])

    # Required by EYNA (ui_manager reads info['Path']; calibration output
    # paths derive from it). Assigned LAST deliberately: the calibration UI
    # renders every exp_info item except the final one, and the long path
    # runs off screen.
    exp_info["Path"] = base_dir

    _write_session_info(session_dir, exp_info, dev_mode, start_time_str,
                        session_action, session_reason)

    # EYNA timing log: synchronized timestamps for merging with eye gaze data.
    # Lives in data/experiment/ beside the behavioral CSVs (template convention).
    eyna_filename = behavioral_dir / f"subject_{subject_id}_{start_time_str}_timing.csv"
    eyna_data_file = open(eyna_filename, "w")
    eyna_data_file.write(
        "absolute_trial_num,stage_name,stage_trial_num,trial_type,"
        "onset_synced_ms,response_synced_ms,trial_duration_ms,"
        "onset_marker_code,response_marker_code,"
        "response_key,correct,reaction_time_ms\n"
    )
    logger.info("EYNA timing log: %s", eyna_filename)
    logger.info("Behavioral data: %s/", behavioral_dir)

    return exp_info, eyna_data_file, base_dir, behavioral_dir, eyna_dir


def _replace_session_data(base_dir: Path, subject_id: str, start_time_str: str) -> Path:
    """
    "Start new": archive this subject's existing files out of the shared data
    tree into data/replaced_{subject}_{start_time_str}/ so a fresh run starts
    with a clean slate while nothing is lost.

    Moves, when present:
      - data/experiment/session_state_{subject}_*.json
      - data/experiment/subject_{subject}_*_timing.csv
      - data/experiment/{block}_{subject}_{YYYYMMDD_HHMM}.csv (regex-matched so
        another subject whose ID merely contains this one is untouched)
      - data/EYNA/recorded/subject_{subject}/  → replaced dir (as recorded_subject_{subject})

    Returns the replaced_* folder created.
    """
    data_root = base_dir.parent / "data"
    replaced_dir = data_root / f"replaced_{subject_id}_{start_time_str}"
    replaced_dir.mkdir(parents=True, exist_ok=True)

    experiment_dir = data_root / "experiment"
    if experiment_dir.exists():
        block_csv = re.compile(rf".+_{re.escape(subject_id)}_\d{{8}}_\d{{4}}\.csv$")
        for f in sorted(experiment_dir.iterdir()):
            if not f.is_file():
                continue
            if (f.name.startswith(f"session_state_{subject_id}_")
                    or f.name.startswith(f"subject_{subject_id}_")
                    or block_csv.match(f.name)):
                shutil.move(str(f), str(replaced_dir / f.name))

    recorded_subject = data_root / "EYNA" / "recorded" / f"subject_{subject_id}"
    if recorded_subject.exists():
        shutil.move(str(recorded_subject), str(replaced_dir / f"recorded_subject_{subject_id}"))

    return replaced_dir


def _find_existing_session_state(base_dir: Path, subject_id: str) -> Optional[Path]:
    """
    Return the most recent session-state file for `subject_id`, or None.

    Searches data/experiment/session_state_{id}_{YYYYMMDD}.json (dev runs are
    isolated under data/dev/ and never match here).
    """
    experiment_dir = base_dir.parent / "data" / "experiment"
    if not experiment_dir.exists():
        return None
    matches = sorted(experiment_dir.glob(f"session_state_{subject_id}_*.json"))
    return matches[-1] if matches else None


def _read_session_state_file(state_file: Path) -> dict:
    """Read a session_state JSON file, returning {} on any problem."""
    try:
        return json.loads(state_file.read_text())
    except Exception as e:
        logger.warning("Could not read session state from %s: %s", state_file, e)
        return {}


def _update_session_state_file(state_file: Path, **kwargs) -> None:
    """Read-modify-write a session_state JSON file.

    Called from setup_experiment_info() before ExperimentContext exists,
    so TrialBlock._write_session_state() can't be used here.
    """
    state = {}
    if state_file.exists():
        try:
            state = json.loads(state_file.read_text())
        except Exception:
            pass
    state.update(kwargs)
    state_file.write_text(json.dumps(state, indent=2))
    logger.debug("session_state updated: %s → %s", state_file, kwargs)


def _write_session_info(session_dir: Path, exp_info: dict, dev_mode: bool,
                        start_time_str: str, action: str = "fresh_run",
                        reason: str = "") -> None:
    """Write a plain-text summary of this run into data/logs/.

    `session_dir` is the data root (as returned by create_session_directory).
    Filename includes subject and start_time_str so runs never collide in
    the shared folder.
    """
    info_path = session_dir / "logs" / f"session_info_{exp_info['Subject #']}_{start_time_str}.txt"
    info_path.parent.mkdir(parents=True, exist_ok=True)
    with open(info_path, "w") as f:
        f.write(f"Subject:            {exp_info['Subject #']}\n")
        f.write(f"Experimenter:       {exp_info['Experimenter']}\n")
        f.write(f"Group:              {exp_info.get('Group #', 'TBD')}\n")
        f.write(f"Started:            {start_time_str[:8]} {start_time_str[9:].replace('_', ':')}\n")
        f.write(f"Action:             {action}\n")
        if reason:
            f.write(f"Reason:             {reason}\n")
        f.write(f"\n")
        f.write(f"Dev run:            {'yes' if dev_mode else 'no'}\n")
        f.write(f"Debug mode:         {'yes' if DEBUG_CONFIG.enabled else 'no'}\n")
        f.write(f"Skip instructions:  {'yes' if DEBUG_CONFIG.skip_instructions else 'no'}\n")
        f.write(f"Auto keypress:      {'yes' if DEBUG_CONFIG.auto_keypress else 'no'}\n")
        if DEBUG_CONFIG.skip_to_step:
            f.write(f"Skip to step:       {DEBUG_CONFIG.skip_to_step}\n")
    logger.debug("Session info written to %s", info_path)


def draw_welcome_screen(win: visual.Window, base_dir: Path) -> None:
    """Draw the welcome screen with logo and wait for input."""
    _draw_logo_screen(
        win, base_dir,
        "Welcome\nThank you for your participation today!\n\nExperimenter press enter to begin"
    )
    wait_for_input(win)


def draw_goodbye_screen(win: visual.Window, base_dir: Path) -> None:
    """Draw the goodbye screen with logo and wait for input."""
    _draw_logo_screen(
        win, base_dir,
        "You have now completed the study.\n\nThank you for your participation!"
    )
    wait_for_input(win)


def wait_for_input(win: visual.Window) -> None:
    """Simple loop for handling input - participant advancing: space, experimenter advance: enter, interrupt: escape"""
    # Clear any accumulated key presses to prevent double-press issues
    event.clearEvents("keyboard")

    while True:
        keys = event.getKeys()
        if "space" in keys:
            logger.debug("Advanced by participant (space)")
            break
        elif "return" in keys:
            logger.debug("Advanced by experimenter (return)")
            break
        elif "escape" in keys:
            logger.warning("Escape key pressed — stopping experiment")
            raise KeyboardInterrupt("User requested experiment stop")


def handle_experiment_cleanup(
    eyetracker: Optional[Any] = None,
    win_gui: Optional[visual.Window] = None,
    win_stim: Optional[visual.Window] = None,
    dataFile: Optional[TextIO] = None,
    should_quit: bool = False
    ) -> None:
    """Centralized cleanup function for unified approach (handles both modes)."""
    logger.info("Starting cleanup...")

    # Eyetracker cleanup (handles its own mode internally)
    if eyetracker:
        if hasattr(eyetracker, "is_recording") and eyetracker.is_recording:
            logger.info("Stopping ongoing recording...")
            eyetracker.stop_recording()

        # Close eyetracker (handles camera cleanup internally based on mode)
        # This also stops FrameProcessor and re-enables GC
        logger.info("Closing eyetracker...")
        eyetracker.close()

    # Clean up registered PsychoPy objects in main thread (before windows close)
    # This ensures OpenGL texture cleanup happens in the thread that owns the context
    try:
        from eyna.psychopy_registry import PsychoPyObjectRegistry
        logger.debug("Cleaning up registered PsychoPy objects...")
        PsychoPyObjectRegistry.get().cleanup_all()
    except ImportError:
        pass  # Registry not available, skip

    # Run GC now that FrameProcessor is stopped and PsychoPy objects are cleaned up
    import gc
    gc.collect()

    # Suppress harmless PsychoPy timing warnings during window close
    logging.getLogger('psychopy').setLevel(logging.ERROR)

    logger.info("Closing windows and files...")
    if win_stim:
        win_stim.close()
    if win_gui:
        win_gui.close()
    if dataFile:
        dataFile.close()

    logger.info("Cleanup complete.")

    # If quit was requested from calibration interface, exit program
    if should_quit:
        logger.info("Quit requested — exiting")
        core.quit()


################################################################
# UNIVERSAL / QUALITY OF LIFE HELPERS
#################################################################


def show_instructions(text=None, central_image=None, central_size=(300/1080, 300/1080), central_pos=(0, -100/1080),
                      left_image=None, left_size=(200/1080, 200/1080), left_pos=(-400/1080, -100/1080),
                      right_image=None, right_size=(200/1080, 200/1080), right_pos=(400/1080, -100/1080),
                      background_image='None'):

    # Draw background on BOTH windows (but don't flip yet!)
    if background_image is not None:
        background_stim = visual.ImageStim(win_stim, image=background_image, size=(1920/1080, 1.0))
        background_gui = visual.ImageStim(win_gui, image=background_image, size=(1920/1080, 1.0))
        background_stim.draw()
        background_gui.draw()  # ← ADDED: draw on gui too
    else:
        win_stim.color = STIM_BACKGROUND_COLOR
        win_gui.color  = STIM_BACKGROUND_COLOR
        # clearBuffer() runs glClear against win.color — clears the back buffer to the
        # default background without flipping (no flash). Text and images are then drawn
        # on the clean buffer and shown on the single flip at the end of this function.
        win_stim.clearBuffer()
        win_gui.clearBuffer()

    # Handle debug skip
    if DEBUG_CONFIG.enabled and DEBUG_CONFIG.skip_instructions:
        debug_text = visual.TextStim(win_stim, text="DEBUG MODE: Skipping instructions",
                                     color=[1, 1, 1], height=34/1080, pos=(0, 0), wrapWidth=900/1080)
        debug_text.draw()
        win_stim.flip()

        debug_text.win = win_gui
        debug_text.draw()
        win_gui.flip()

        core.wait(0.1)
        logger.debug("Skipping instruction: '%s...'", (text[:40] if text else '(no text)'))
        return

    # Display text on BOTH windows
    if text is not None:
        instructions = visual.TextStim(win_stim, text=text, color=[1, 1, 1],
                                      height=34/1080, pos=(0, 300/1080), wrapWidth=900/1080)
        instructions.draw()

        instructions.win = win_gui
        instructions.draw()

    # Display images (only on stim window)
    if central_image is not None:
        central_img_stim = visual.ImageStim(win_stim, image=central_image,
                                            pos=central_pos, size=central_size)
        central_img_stim.draw()

    if left_image is not None:
        left_img_stim = visual.ImageStim(win_stim, image=left_image,
                                        pos=left_pos, size=left_size)
        left_img_stim.draw()

    if right_image is not None:
        right_img_stim = visual.ImageStim(win_stim, image=right_image,
                                         pos=right_pos, size=right_size)
        right_img_stim.draw()

    win_stim.flip()
    win_gui.flip()

    if not DEBUG_CONFIG.enabled:
        core.wait(1.0)
    event.clearEvents()

    # Wait for spacebar OR escape key
    keys = event.waitKeys(keyList=['space', 'escape'])

    if keys and 'escape' in keys:
        logger.warning("Escape pressed during instructions — exiting")
        win_stim.close()
        win_gui.close()
        core.quit()

    # Space was pressed - continue normally. Restore the experimenter GUI's
    # dark background (the EYNA calibration UI / recalibrations inherit the
    # window color) before the wipe flip.
    win_gui.color = GUI_BACKGROUND_COLOR
    win_gui.clearBuffer()
    win_gui.flip()  # Wipe the screen so the experimenter can tell when instruction page has proceeded


def draw_goodbye_screen(win, base_dir):
    """Draw the goodbye screen with logo and wait for enter key."""
    goodbye_text = visual.TextStim(
        win,
        text="You have now completed the study.\n\nThank you for your participation!",
        height=60/1080,
        wrapWidth=2000/1080,
        alignText="center",
        pos=(0, 180/1080),
        color=[0, 0, 0],
        colorSpace="rgb255",
    )

    # Load CMB and CIC logos
    cmb_logo_path = base_dir / "stimuli" / "static" / "cmb_logo.png"
    cic_logo_path = base_dir / "stimuli" / "static" / "cic_logo.png"
    try:
        cmb_logo = visual.ImageStim(
            win, image=str(cmb_logo_path), pos=(-360/1080, -250/1080), size=(950/1080, None)
        )
        cmb_logo_loaded = True
    except Exception as e:
        logger.warning("Failed to load cmb_logo from %s: %s", cmb_logo_path, e)
        cmb_logo_loaded = False

    try:
        cic_logo = visual.ImageStim(win, image=str(cic_logo_path), pos=(320/1080, -250/1080), size=(240/1080, None))
        cic_logo_loaded = True
        cic_text = visual.TextStim(
        win,
        text=("Cognition in\nContext Lab"),
        height=60/1080,
        wrapWidth=1600/1080,
        alignText="center",
        pos=(640/1080, -250/1080),
        color=[45, 45, 45],
        colorSpace="rgb255",
        bold=False
    )
    except Exception as e:
        logger.warning("Failed to load cic_logo from %s: %s", cic_logo_path, e)
        cic_logo_loaded = False

    # Draw logos and flip window
    win.flip()
    goodbye_text.draw()
    if cmb_logo_loaded:
        cmb_logo.draw()
    if cic_logo_loaded:
        cic_logo.draw()
        cic_text.draw()
    win.flip()

    # Wait for enter key
    wait_for_input(win)


def _draw_logo_screen(
    win: visual.Window,
    base_dir: Path,
    main_text: str,
    text_pos: Tuple[float, float] = (0, 180/1080)
) -> None:
    """
    Internal helper to draw a screen with main text and lab logos.

    Args:
        win: PsychoPy window
        base_dir: Path to experiment directory (for finding stimuli/static/ folder)
        main_text: Text to display above logos
        text_pos: Position for main text (default: centered above logos)
    """
    main_text_stim = visual.TextStim(
        win,
        text=main_text,
        height=60/1080,
        wrapWidth=2000/1080,
        alignText="center",
        pos=text_pos,
        color=[0, 0, 0],
        colorSpace="rgb255",
    )

    # Load lab logos
    cmb_logo_path = base_dir / "stimuli" / "static" / "cmb_logo.png"
    cic_logo_path = base_dir / "stimuli" / "static" / "cic_logo.png"

    cmb_logo = None
    cic_logo = None
    cic_text = None

    try:
        cmb_logo = visual.ImageStim(
            win, image=str(cmb_logo_path), pos=(-360/1080, -250/1080), size=(950/1080, None)
        )
    except Exception as e:
        logger.warning("Failed to load cmb_logo from %s: %s", cmb_logo_path, e)

    try:
        cic_logo = visual.ImageStim(
            win, image=str(cic_logo_path), pos=(320/1080, -250/1080), size=(240/1080, None)
        )
        cic_text = visual.TextStim(
            win,
            text="Cognition in\nContext Lab",
            height=60/1080,
            wrapWidth=1600/1080,
            alignText="center",
            pos=(640/1080, -250/1080),
            color=[45, 45, 45],
            colorSpace="rgb255",
            bold=False
        )
    except Exception as e:
        logger.warning("Failed to load cic_logo from %s: %s", cic_logo_path, e)

    # Draw all elements
    win.flip()
    main_text_stim.draw()
    if cmb_logo:
        cmb_logo.draw()
    if cic_logo:
        cic_logo.draw()
        cic_text.draw()
    win.flip()



