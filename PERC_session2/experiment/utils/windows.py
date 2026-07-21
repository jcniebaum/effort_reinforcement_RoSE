"""Dual-screen PsychoPy window setup for the EYNA tutorial experiments.

Thin wrapper around `eyna.windowing` — the helper there does all the
detection (rig vs laptop vs single-screen-laptop) and env-var override
plumbing. This file only carries the per-experiment design choices:
stim/GUI split, monitor cm, viewing distance, and the printed mode line.

Env-var overrides (set before launching the experiment):
    DEVELOP=1     → forces laptop mode regardless of EYNA capabilities.
    SCREENS=1|2   → forces a screen count regardless of detection.
    SPLIT=0.5     → fraction of screen width given to stim window in
                    single-screen-laptop mode (kwarg below wins if set).
    SOLO=1        → on the rig with /opt/eyna, collapses to a single
                    fullscreen window on the stim screen for solo
                    self-testing.
"""

from typing import Tuple

from psychopy import visual

from eyna.windowing import compute_layout, create_windows
# Re-export under the old `setup_monitor` name so utils/__init__.py
# (and any other lingering callers) keep working without edits.
from eyna.windowing import _make_monitor as setup_monitor  # noqa: F401


# Per-experiment design constants. Override transiently via env vars
# (DEVELOP=1, SCREENS=1, SPLIT=0.7).
STIM_FRACTION = 0.50              # GUI/stim split for single-screen laptop
MONITOR_REFRESH_RATE = 60         # Hz; rig + laptop both 60
MONITOR_WIDTH_CM_RIG = 52.5
MONITOR_WIDTH_CM_LAPTOP = 33.0
VIEWING_DISTANCE_CM_RIG = 68.0
VIEWING_DISTANCE_CM_LAPTOP = 50.0
# SOLO background. None = inherit stim_bg_color from the setup_windows()
# caller (the natural default — SOLO single-window matches what the
# participant sees in normal rig mode). Set to an explicit tuple to
# override per-experiment, e.g., SOLO_BG_COLOR = (220, 220, 220) for a
# slightly off-white when participant view is pure white.
SOLO_BG_COLOR = None


def setup_windows(
    stim_bg_color: Tuple[int, int, int] = (255, 255, 255),
) -> Tuple[visual.Window, visual.Window]:
    """Create the (gui, stim) PsychoPy Windows for the experiment.

    Args:
        stim_bg_color: RGB 0-255 background for the participant window.
            Default white; pass (127, 127, 127) for neutral gray.
    """
    layout = compute_layout(stim_fraction=STIM_FRACTION)

    is_rig = layout.mode_label == "RIG"
    width_cm = MONITOR_WIDTH_CM_RIG if is_rig else MONITOR_WIDTH_CM_LAPTOP
    distance_cm = VIEWING_DISTANCE_CM_RIG if is_rig else VIEWING_DISTANCE_CM_LAPTOP

    # SOLO mode collapses to a single window for the researcher to dogfood
    # their own experiment. By default SOLO inherits the participant's
    # stim_bg_color so the single-window view matches what the participant
    # sees in normal rig mode. Set SOLO_BG_COLOR above to an explicit
    # tuple to override.
    if layout.solo_mode and SOLO_BG_COLOR is not None:
        effective_bg = SOLO_BG_COLOR
    else:
        effective_bg = stim_bg_color

    win_gui, win_stim = create_windows(
        layout,
        stim_bg_color=effective_bg,
        monitor_width_cm=width_cm,
        viewing_distance_cm=distance_cm,
    )

    print(
        f"Windows created [{layout.mode_label}, "
        f"{layout.n_screens_detected} screens, "
        f"detected {layout.screen_resolution[0]}x{layout.screen_resolution[1]}] - "
        f"GUI: {win_gui.size}, Stimulus: {win_stim.size}"
    )
    return win_gui, win_stim
