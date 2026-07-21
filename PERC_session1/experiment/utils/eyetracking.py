"""EYNA eyetracker calibration, verification setup, and readiness checks."""

import time
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

from psychopy import core, visual

EYNA_AVAILABLE = True
try:
    from eyna.calibrate import Calibrate
    from eyna.eyetracker import Eyetracker
    from eyna.verify_check import VerifyCheck
    from eyna.protocols import EyetrackerProtocol
    from eyna.utils_public import create_target_image
    print("EYNA modules loaded successfully")
except ImportError as e:
    print(f"CRITICAL ERROR: EYNA modules not available: {e}")
    EYNA_AVAILABLE = False

# Verify-check positions in 'height' units (fractions of stim window height).
# Center + 4 cardinal + 4 diagonal points at 100 design-px from center.
VERIFY_CHECK_DISTANCE = 100/1080
VERIFY_CHECK_POSITIONS = [
    (0, 0),
    (0, VERIFY_CHECK_DISTANCE), (0, -VERIFY_CHECK_DISTANCE),
    (VERIFY_CHECK_DISTANCE, 0), (-VERIFY_CHECK_DISTANCE, 0),
    (-VERIFY_CHECK_DISTANCE, -VERIFY_CHECK_DISTANCE),
    (-VERIFY_CHECK_DISTANCE, VERIFY_CHECK_DISTANCE),
    (VERIFY_CHECK_DISTANCE, VERIFY_CHECK_DISTANCE),
    (VERIFY_CHECK_DISTANCE, -VERIFY_CHECK_DISTANCE),
]

# Verify-check fixation target size in visual degrees. Matches EYNA's default
# calibration `target_size` so the between-trial target is identical to the
# calibration/verification target. Keep in sync if EYNA's target_size changes.
VERIFY_CHECK_TARGET_DEG = 0.6

# Timing defaults used by the trial loop
CLEANUP_DELAY = 0.2          # seconds
INTER_TRIAL_INTERVAL = 0.05  # seconds


def initialize_calibration_display(exp_info, win_gui, win_stim):
    """Initialize calibration object and display EYNA logo."""
    if not EYNA_AVAILABLE:
        raise RuntimeError(
            "EYNA not available - cannot initialize calibration display"
        )

    # Creating the Calibrate object displays the EYNA logo immediately. The window
    # uses units='height', so EYNA's UI literals (also in height units) render
    # proportionally on any window size automatically — no display_scale plumbing.
    calibrate = Calibrate(exp_info, win_gui, win_stim)
    return calibrate


def setup_eyetracking_system(
    exp_info: Dict[str, Any],
    win_gui,
    win_stim,
    global_clock,
    base_dir: Path,
    calibrate: 'Calibrate',
) -> Tuple['EyetrackerProtocol', Dict[str, Any], 'VerifyCheck']:
    """
    Complete the eyetracking system setup using the existing calibration object.

    Returns:
        Tuple of (eyetracker, calibration_data, verify_check)
    """
    if not EYNA_AVAILABLE:
        raise RuntimeError(
            "EYNA not available - cannot setup eyetracking system"
        )

    recorded_dir = base_dir.parent / "data" / "EYNA" / "recorded" / f"subject_{exp_info['Subject #']}"
    recorded_dir.mkdir(parents=True, exist_ok=True)

    print("Starting calibration process...")
    calibration_data = calibrate.run()

    # User-initiated quit path
    if calibration_data is None:
        print("Calibration was cancelled or quit was requested.")
        print("Closing windows")
        win_stim.close()
        win_gui.close()
        print("Cleanup complete. Exiting experiment.")
        core.quit()

    print("Calibration completed successfully.")
    eyetracker = Eyetracker(calibration_data, recorded_dir, global_clock)

    print_calibration_summary(calibration_data, eyetracker)

    # Initialize capture mode if enabled in UI
    if hasattr(calibrate, 'ui_manager') and hasattr(calibrate.ui_manager, 'capture_mode'):
        if calibrate.ui_manager.capture_mode:
            print("CAPTURE MODE detected from calibration UI - initializing frame capture")
            eyetracker.initialize_capture_mode(True)

            if hasattr(calibrate, 'ui_manager') and hasattr(calibrate.ui_manager, 'verification_manager'):
                calibrate.ui_manager.verification_manager.set_capture_mode(
                    True,
                    eyetracker.frame_capture_manager,
                )

    # Build the verify-check fixation target dynamically via EYNA so it is
    # IDENTICAL to the calibration/verification target and luminance-matches
    # THIS experiment's window background. Reading the background from
    # win_stim.color (rgb255) keeps this file identical across experiments
    # while adapting automatically to each one's background (and to develop /
    # solo modes, since EYNA never repaints the participant window).
    back_color = tuple(int(c) for c in win_stim.color)
    target_img, target_px = create_target_image(
        VERIFY_CHECK_TARGET_DEG, back_color, win_stim.monitor
    )
    target_h = target_px / win_stim.monitor.getSizePix()[1]  # px -> height units
    target_png = Path(tempfile.gettempdir()) / "eyna_verify_target.png"
    target_img.save(target_png)
    target = visual.ImageStim(
        win_stim,
        image=target_png,
        size=(target_h, target_h),
    )

    verify_check = VerifyCheck(win_stim, exp_info, target, VERIFY_CHECK_POSITIONS, eyetracker)

    # Small sync delay prevents sporadic pypylon/PsychoPy thread-race segfaults
    # after initialization.
    time.sleep(0.1)
    win_stim.flip()

    return eyetracker, calibration_data, verify_check


def validate_experiment_setup(
    eyetracker: 'EyetrackerProtocol',
    preloaded_images: List[visual.ImageStim],
    verify_check: 'VerifyCheck',
) -> None:
    """Validate that all experiment components are ready."""
    if eyetracker is None:
        raise RuntimeError("Eyetracker not initialized")

    if not preloaded_images:
        raise RuntimeError("No stimulus images loaded")

    if verify_check is None:
        raise RuntimeError("VerifyCheck not initialized")

    if getattr(eyetracker, 'mouse_mode', False):
        print(f"Mouse debug validation passed. Ready to run {len(preloaded_images)} trials with mouse input.")
    elif eyetracker.eye_tracking_enabled:
        if hasattr(eyetracker, "camera_manager") and eyetracker.camera_manager and not eyetracker.camera_manager.active:
            raise RuntimeError("Camera is not active in eye tracking mode")

        print(f"Eye tracking validation passed. Ready to run {len(preloaded_images)} trials with eye tracking.")
    else:
        print(f"Behavioral validation passed. Ready to run {len(preloaded_images)} trials in behavioral mode.")


def print_calibration_summary(calibration_data: Dict[str, Any], eyetracker) -> None:
    """Print a clean summary of calibration results for the log."""
    print("\nCalibration Summary:")

    mode = calibration_data.get('mode', 'unknown')
    print(f"  Mode: {mode}")

    if not calibration_data.get('eye_tracking_enabled', False):
        print("  Eye tracking: DISABLED (behavioral only)")
        return

    cm = calibration_data.get('camera_manager')
    if cm and hasattr(cm, 'max_width') and hasattr(cm, 'max_height'):
        print(f"  Camera: {cm.max_width}x{cm.max_height}")

    fp = calibration_data.get('frame_processor')
    if fp and hasattr(fp, 'is_running'):
        is_running = fp.is_running() if callable(fp.is_running) else fp.is_running
        if is_running:
            print(f"  FrameProcessor: running")

    cal_mgr = calibration_data.get('calibration_manager')
    if cal_mgr:
        cal_mode = getattr(cal_mgr, 'calibration_mode', 'unknown')
        print(f"  Calibration mode: {cal_mode}")

        if getattr(cal_mgr, 'template_captured', False):
            tmpl = getattr(cal_mgr, 'template_image', None)
            if tmpl is not None:
                print(f"  Template: captured ({tmpl.shape[1]}x{tmpl.shape[0]} px)")

        completed = len(getattr(cal_mgr, 'points_completed', set()))
        total = getattr(cal_mgr, 'total_points', 0)
        grid_r = getattr(cal_mgr, 'grid_R', None)
        if grid_r is not None:
            print(f"  Calibration: {completed}/{total} points, Grid-R: {grid_r:.3f}")
        else:
            print(f"  Calibration: {completed}/{total} points")

        ver_results = cal_mgr.get_verification_results() if hasattr(cal_mgr, 'get_verification_results') else None
        if ver_results:
            print(f"  Verification: {ver_results['total_points'] - ver_results['failed_points']}/{ver_results['total_points']} points, "
                  f"mean error: {ver_results['mean_error']:.2f}°")

    if eyetracker:
        buffer_size = getattr(eyetracker, 'buffer_size', None)
        output_path = getattr(eyetracker, 'output_path', None)
        if buffer_size:
            print(f"  Buffer: {buffer_size} samples")
        if output_path:
            print(f"  Output: {output_path}")
