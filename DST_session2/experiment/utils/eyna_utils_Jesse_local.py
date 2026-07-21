import logging
import os
from psychopy import visual, core
from pathlib import Path
from typing import Dict, Any, Optional
from . import general_utils

logger = logging.getLogger(__name__)

# ── Mock mode ─────────────────────────────────────────────────────────── #
# EYNA_MOCK=1 replaces the entire EYNA stack (Calibrate / Eyetracker /
# VerifyCheck) with no-op stand-ins so the experiment runs behavioral-only on
# machines where EYNA cannot load (e.g. macOS dev laptops — eyna_core ships
# compiled binaries built for the lab platform).
#
# Deliberately an env var, NOT automatic fallback: if EYNA breaks on a lab
# machine we want a loud failure, never a silent behavioral-only session.
#
# Usage:  EYNA_MOCK=1 ./run_experiment.bash
MOCK_EYNA = os.environ.get("EYNA_MOCK", "").strip().lower() in ("1", "true", "yes")

# Check if EYNA is available
EYNA_AVAILABLE = True
try:
    from eyna.calibrate import Calibrate
    from eyna.eyetracker import Eyetracker
    from eyna.verify_check import VerifyCheck
    EYNA_AVAILABLE = True
    logger.info("EYNA modules loaded successfully")
except ImportError as e:
    if MOCK_EYNA:
        logger.warning("EYNA modules not available (%s) — EYNA_MOCK=1, continuing with mocks", e)
    else:
        logger.critical("EYNA modules not available: %s", e)
    EYNA_AVAILABLE = False


# ------------------------------------------------------------------ #
# Mock EYNA objects (EYNA_MOCK=1)                                     #
#                                                                      #
# Minimal surface: every attribute/method that experiment.py,          #
# trial_runner.py, dst_trials.py, dst_instructions.py, and             #
# general_utils.handle_experiment_cleanup() touch on the real objects. #
# eye_tracking_enabled=False routes all of that code down its existing #
# behavioral-only branches, so the mocks mostly just need to exist.    #
# ------------------------------------------------------------------ #

class MockCalibrate:
    """Stands in for eyna.calibrate.Calibrate. Never shows a UI."""
    eye_tracking_enabled = False   # show_startup_calibration_prompt() checks this

    def __init__(self, *args, **kwargs):
        logger.info("MockCalibrate created (EYNA_MOCK) — no calibration UI will be shown")

    def run(self):
        return {'mode': 'mock', 'eye_tracking_enabled': False}


class MockEyetracker:
    """Stands in for eyna.eyetracker.Eyetracker in behavioral-only mode."""
    eye_tracking_enabled = False   # gates recording, EYNA writes, verify checks,
                                   # section recalibration, pre-cal prompts
    is_recording         = False   # checked in handle_experiment_cleanup()
    current_trial        = None
    calibration_manager  = None    # run_section_calibration() guard
    camera_manager       = None
    start_time           = 0.0     # only read inside eye_tracking_enabled branches

    def start_recording(self, trial=None):      pass
    def stop_recording(self):                   pass
    def update_current_trial(self, n):          pass   # trial_runner, every trial
    def add_marker(self, *args, **kwargs):      pass   # trial_runner + dst_trials
    def write_recalibration_marker(self, *a):   pass
    def get_current_calibration_data(self):     return None
    def initialize_capture_mode(self, *a):      pass
    def close(self):                            pass   # handle_experiment_cleanup()


class MockVerifyCheck:
    """Stands in for eyna.verify_check.VerifyCheck.

    trial_runner._run_verify_check() breaks out before calling run() when
    eye_tracking_enabled is False, so run() here is a belt-and-braces no-op.
    """
    frame_processor          = None
    current_calibration_data = None

    def run(self, *args, **kwargs):
        return True

    def restore_calibration_settings_from_file(self, *args, **kwargs):
        pass

################################################################
# EYNA EYETRACKER SETUP
################################################################

def initialize_calibration_display(exp_info, win_gui, win_stim):
    """Initialize calibration object and display EYNA logo."""
    if MOCK_EYNA:
        return MockCalibrate(exp_info, win_gui, win_stim)

    if not EYNA_AVAILABLE:
        raise RuntimeError(
            "EYNA not available - cannot initialize calibration display. "
            "For a behavioral-only local run, launch with EYNA_MOCK=1."
        )

    # Create initial calibration object - this displays the logo immediately
    calibrate = Calibrate(exp_info, win_gui, win_stim)
    return calibrate


def setup_eyetracking_system(exp_info, win_gui, win_stim, global_clock, base_dir, calibrate, eyna_dir):
    """Complete the eyetracking system setup using the existing calibration object."""
    logger.debug("Entered setup_eyetracking_system, calibrate = %s", calibrate)

    if MOCK_EYNA:
        logger.info("EYNA_MOCK=1 — skipping calibration; behavioral-only session with mock eyetracker")
        calibration_data = {'mode': 'mock', 'eye_tracking_enabled': False}
        return MockEyetracker(), calibration_data, MockVerifyCheck()

    if not EYNA_AVAILABLE:
        raise RuntimeError(
            "EYNA not available - cannot setup eyetracking system. "
            "For a behavioral-only local run, launch with EYNA_MOCK=1."
        )

    # Raw gaze goes to data/EYNA/recorded/subject_{id}/ (template convention,
    # same as PERC/Rose01/Unity03)
    recorded_dir = eyna_dir / "recorded" / f"subject_{exp_info['Subject #']}"
    recorded_dir.mkdir(parents=True, exist_ok=True)
    logger.debug("Recorded data directory: %s", recorded_dir)

    # Run calibration (shows EYNA calibration GUI)
    logger.info("Starting calibration process...")
    calibration_data = calibrate.run()
    logger.debug("calibrate.run() returned: %s", calibration_data)

    # Check if calibration was successful or if user requested quit
    if calibration_data is None:
        logger.warning("Calibration cancelled or quit requested — shutting down")
        win_stim.close()
        win_gui.close()
        core.quit()

    # Build eyetracker from calibration data
    logger.info("Calibration completed successfully")
    eyetracker = Eyetracker(calibration_data, recorded_dir, global_clock)

    # Initialize capture mode if it was enabled in the calibration UI
    if hasattr(calibrate, 'ui_manager') and hasattr(calibrate.ui_manager, 'capture_mode'):
        if calibrate.ui_manager.capture_mode:
            logger.info("Capture mode detected — initializing frame capture")
            eyetracker.initialize_capture_mode(True)
            if hasattr(calibrate.ui_manager, 'verification_manager'):
                calibrate.ui_manager.verification_manager.set_capture_mode(
                    True, eyetracker.frame_capture_manager
                )

    # Setup verify check positions
    xy = 100/1080  # Distance from center for verify check positions (height units)
    verify_positions = [
        (0, 0), (0, xy), (0, -xy), (xy, 0), (-xy, 0),
        (-xy, -xy), (-xy, xy), (xy, xy), (xy, -xy)
    ]

    # Setup target for verify check
    target_path = base_dir / "stimuli" / "static" / "cross_target.png"
    target = visual.ImageStim(win_stim, image=target_path)

    verify_check = VerifyCheck(win_stim, exp_info, target, verify_positions, eyetracker)

    import time
    time.sleep(0.1)
    win_stim.flip()

    return eyetracker, calibration_data, verify_check


def validate_experiment_setup(eyetracker, verify_check):
    """Validate that all experiment components are ready (unified for both modes)."""
    if eyetracker is None:
        raise RuntimeError("Eyetracker not initialized")

    if verify_check is None:
        raise RuntimeError("VerifyCheck not initialized")

    if eyetracker.eye_tracking_enabled:
        # Additional checks for eye tracking mode
        if hasattr(eyetracker, "camera_manager") and eyetracker.camera_manager and not eyetracker.camera_manager.active:
            raise RuntimeError("Camera is not active in eye tracking mode")
        logger.info("Eye tracking validation passed — ready to run trials with eye tracking")
    else:
        logger.info("Behavioral validation passed — ready to run trials in behavioral mode")



def run_section_calibration(ctx) -> None:
    """Full calibration at a major section boundary (10A→10B, before training, etc.).

    Mirrors verify_check's recalibration flow exactly: pause recording →
    new Calibrate(existing camera/fp) → restore settings from file →
    calibrate.run() → update_calibration() → resume recording.

    Skipped silently in behavioral-only mode.
    """
    et = ctx.eyetracker
    vc = ctx.verify_check

    if et is None or vc is None:
        logger.warning("run_section_calibration: missing eyetracker or verify_check — skipping")
        return

    if not et.eye_tracking_enabled:
        logger.info("Section calibration: behavioral-only mode — skipping")
        return

    if et.calibration_manager is None:
        logger.warning("run_section_calibration: calibration_manager is None (mouse/stub mode?) — skipping")
        return

    was_recording = False
    current_trial = None
    if et.is_recording:
        was_recording = True
        current_trial = et.current_trial
        logger.info("Section calibration: pausing recording...")
        et.stop_recording()

    et.write_recalibration_marker(ctx.absolute_trial_num)

    win1 = et.calibration_manager.win1
    fp = vc.frame_processor
    existing_camera = fp.camera_manager if fp else None

    updated_info = ctx.exp_info.copy()
    updated_info['Trial'] = ctx.absolute_trial_num

    calibrate = Calibrate(
        updated_info, win1, ctx.win_stim,
        existing_camera_manager=existing_camera,
        existing_frame_processor=fp,
    )
    vc.restore_calibration_settings_from_file(calibrate, et.calibration_manager.cal_path)

    logger.info("Section calibration: running GUI...")
    new_calibration_data = calibrate.run()

    if new_calibration_data is None:
        logger.warning("Section calibration cancelled — shutting down")
        if was_recording:
            et.start_recording(current_trial)
        raise SystemExit("User requested quit from section calibration")

    et.update_calibration(new_calibration_data)
    vc.current_calibration_data = et.get_current_calibration_data()

    if was_recording:
        logger.info("Section calibration: resuming recording...")
        core.wait(0.1)
        et.start_recording(current_trial)

    ctx.win_stim.color = general_utils.STIM_BACKGROUND_COLOR
    ctx.win_stim.flip()
    logger.info("Section calibration complete")


def print_calibration_summary(calibration_data: Dict[str, Any], eyetracker) -> None:
    """Log a clean summary of calibration results."""
    logger.info("Calibration Summary:")

    mode = calibration_data.get('mode', 'unknown')
    logger.info("  Mode: %s", mode)

    if not calibration_data.get('eye_tracking_enabled', False):
        logger.info("  Eye tracking: DISABLED (behavioral only)")
        return

    cm = calibration_data.get('camera_manager')
    if cm and hasattr(cm, 'max_width') and hasattr(cm, 'max_height'):
        logger.info("  Camera: %dx%d", cm.max_width, cm.max_height)

    fp = calibration_data.get('frame_processor')
    if fp and hasattr(fp, 'is_running'):
        is_running = fp.is_running() if callable(fp.is_running) else fp.is_running
        if is_running:
            logger.info("  FrameProcessor: running")

    cal_mgr = calibration_data.get('calibration_manager')
    if cal_mgr:
        cal_mode = getattr(cal_mgr, 'calibration_mode', 'unknown')
        logger.info("  Calibration mode: %s", cal_mode)

        if getattr(cal_mgr, 'template_captured', False):
            tmpl = getattr(cal_mgr, 'template_image', None)
            if tmpl is not None:
                logger.info("  Template: captured (%dx%d px)", tmpl.shape[1], tmpl.shape[0])

        completed = len(getattr(cal_mgr, 'points_completed', set()))
        total = getattr(cal_mgr, 'total_points', 0)
        grid_r = getattr(cal_mgr, 'grid_R', None)
        if grid_r is not None:
            logger.info("  Calibration: %d/%d points, Grid-R: %.3f", completed, total, grid_r)
        else:
            logger.info("  Calibration: %d/%d points", completed, total)

        ver_results = cal_mgr.get_verification_results() if hasattr(cal_mgr, 'get_verification_results') else None
        if ver_results:
            passed = ver_results['total_points'] - ver_results['failed_points']
            logger.info("  Verification: %d/%d points, mean error: %.2f°",
                        passed, ver_results['total_points'], ver_results['mean_error'])

    if eyetracker:
        buffer_size = getattr(eyetracker, 'buffer_size', None)
        output_path = getattr(eyetracker, 'output_path', None)
        if buffer_size:
            logger.info("  Buffer: %s samples", buffer_size)
        if output_path:
            logger.info("  Output: %s", output_path)


