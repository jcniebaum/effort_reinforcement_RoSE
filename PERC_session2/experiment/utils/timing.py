"""Clock synchronization and display timing warm-up."""

from typing import Any, Dict, Optional, Tuple

from psychopy import core, visual

from .windows import MONITOR_REFRESH_RATE


def setup_timing_system(
    win_stim: visual.Window,
    trial_duration_ms: Optional[int] = None,
    monitor_refresh_rate: int = MONITOR_REFRESH_RATE,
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
    print(
        f"Timing sync - Window: {win_time_initial:.3f}, Global: {global_time_initial:.3f}"
    )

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
            print(
                f"WARNING: Timing adjusted: requested {trial_duration_ms}ms, actual {actual_duration:.1f}ms"
            )
    else:
        timing_params["frames_per_trial"] = None  # Self-paced trials

    if trial_duration_ms is not None:
        print(
            f"Timing configured - {timing_params['frames_per_trial']} frames at {monitor_refresh_rate}Hz"
        )
    else:
        print(f"Timing configured - self-paced trials at {monitor_refresh_rate}Hz")

    return global_clock, timing_params


def prepare_experiment_warmup(win_stim: visual.Window, timing_params: Dict[str, Any]) -> None:
    """Run warm-up period to improve timing accuracy for first trial."""
    print("Running timing warm-up...")
    warm_up_frames = timing_params["warm_up_frames"]
    for frame in range(warm_up_frames):
        win_stim.flip()
    print("SUCCESS: Timing system warmed up")
