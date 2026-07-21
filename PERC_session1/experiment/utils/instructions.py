"""PERC participant-facing screens: welcome, task instructions, goodbye.

CUSTOMIZE THIS FILE for different instructions / wording.

Exposes the public names re-exported by utils/__init__.py:
    draw_welcome_screen, draw_goodbye_screen, draw_task_instructions,
    run_instruction_sequence, wait_for_input

Static screens (welcome, Puzzlemania intro, "press enter to launch
calibration", goodbye) are mirrored on both the stimulus and experimenter
windows so the experimenter can read along with the participant. PERC's
text is black on a light stimulus background (STIM_BG_COLOR in
experiment.py), so during mirrored screens
the GUI window's background is temporarily matched to the stim window's
(the GUI opens dark for the calibration UI / recording-mode logo) and
restored afterward.

Every mirrored screen is CONTINUOUSLY redrawn and flipped on both windows
for as long as it is up. PERC's screens are mouse-driven (clickable Next
button), which requires a draw->flip->poll loop anyway (pyglet only
delivers input events during a window's flip/event dispatch) — and a
window that stops flipping also stops dispatching its events and can go
stale/unresponsive on desktop window managers, which is how a
single-window loop left the other monitor showing an old frame.

The between-phase instruction screens shown mid-experiment (effort and
persistence intros in trials.py) mirror too, via `show_phase_instruction`,
which afterwards hands the GUI window back to EYNA's recording-mode
display.

In SOLO mode `win_stim is win_gui`, so the dedupe in `_each_unique`
collapses the iteration to a single draw + flip per screen.

`show_instruction` (a Next-button instruction screen) is also imported by
trials.py for the between-phase instruction text.
"""

from pathlib import Path
from typing import Iterable, Tuple

from psychopy import core, event, visual

_H = 1080  # height-unit conversion (height units = pixels / _H)

PUZZLEMANIA_INTRO = (
    "Welcome to Puzzlemania!\n\n"
    "Strong puzzle-solving skills are useful for many things.\n\n"
    "They can help you see problems in new ways and be more creative "
    "in solving them too.\n\n"
    "Find out how strong your current puzzle-solving skills are."
)


################################################################
# WINDOW HELPERS
################################################################

def _each_unique(wins: Iterable[visual.Window]) -> Tuple[visual.Window, ...]:
    """Drop duplicate Window objects (same identity).

    In SOLO mode the experiment passes the same Window object as both
    win_stim and win_gui; iterating both would draw twice and flip
    twice for no benefit. Identity-compare since PsychoPy Windows
    aren't hashable.
    """
    seen = []
    for w in wins:
        if w is None:
            continue
        if not any(w is s for s in seen):
            seen.append(w)
    return tuple(seen)


def _flip_all(wins: Iterable[visual.Window]) -> None:
    """Flip every window."""
    for w in wins:
        w.flip()


def _gui_match_stim_bg(win_stim: visual.Window, win_gui: visual.Window):
    """Temporarily switch the GUI window's bg to match the stim window's.

    During mirrored instruction screens we want both windows to look
    identical — same background, same content. The stim window opens
    with the experiment's chosen color (STIM_BG_COLOR in experiment.py)
    but the GUI window opens dark (10, 10, 10) so the calibration UI /
    recording-mode logo stay readable. Saving the GUI's original color
    and restoring it after the instructions sequence keeps both phases
    happy. PERC's instruction text is black, so this match is what makes
    the mirrored text readable on the GUI window at all.

    Skip in SOLO mode where win_gui IS win_stim (no second window to
    re-color).

    Returns a (changed, saved_color, saved_colorspace) tuple so the
    caller can restore via _gui_restore_bg.
    """
    if win_gui is None or win_gui is win_stim:
        return (False, None, None)
    saved_color = win_gui.color
    saved_colorspace = win_gui.colorSpace
    win_gui.colorSpace = win_stim.colorSpace
    win_gui.color = win_stim.color
    win_gui.clearBuffer()
    return (True, saved_color, saved_colorspace)


def _gui_restore_bg(win_gui: visual.Window, saved_color, saved_colorspace) -> None:
    """Restore the GUI window's bg color saved by _gui_match_stim_bg.

    Subsequent EYNA flows (calibration UI, recording-mode logo) draw
    on top of this color and assume the original dark backdrop.
    """
    win_gui.colorSpace = saved_colorspace
    win_gui.color = saved_color
    win_gui.clearBuffer()


################################################################
# INSTRUCTION SCREENS
################################################################

def show_instruction(win_stim, text, next_button_pos=(750/_H, -450/_H),
                     min_time_before_clickable=1.0, win_gui=None):
    """Draw an instruction screen with a Next button (clickable after a delay).

    When `win_gui` is provided (and is a distinct window), the screen is
    mirrored there and both windows are redrawn + flipped every frame so
    neither display goes stale. The Next-button interaction runs on the
    stim window only because the mouse is bound to it.
    """
    wins = _each_unique((win_stim, win_gui))

    screen_stims = []       # (window, [drawables]) per unique window
    stim_next_border = None  # win_stim's Next border, for the mouse hit test
    for win in wins:
        text_stim = visual.TextStim(
            win, text=text, color="black", wrapWidth=1050/_H, height=40/_H,
        )
        next_button = visual.TextStim(
            win, text="Next", pos=next_button_pos, color="black", height=30/_H,
        )
        next_border = visual.Rect(
            win, width=150/_H, height=50/_H, pos=next_button_pos,
            fillColor="darkgray", lineColor="black", lineWidth=3,
        )
        screen_stims.append((win, [text_stim, next_border, next_button]))
        if win is win_stim:
            stim_next_border = next_border

    mouse_obj = event.Mouse(win=win_stim)
    timer = core.Clock()

    while True:
        for _, drawables in screen_stims:
            for d in drawables:
                d.draw()
        _flip_all(wins)

        if timer.getTime() < min_time_before_clickable:
            continue

        if mouse_obj.isPressedIn(stim_next_border):
            while any(mouse_obj.getPressed()):
                core.wait(0.01)
            return

        if "escape" in event.getKeys(keyList=["escape"]):
            raise KeyboardInterrupt("Experimenter pressed escape at instruction screen.")


def show_phase_instruction(win_stim, text, eyetracker=None, verify_check=None):
    """Mirrored between-phase instruction shown mid-experiment (from trials.py).

    Mirrors the instruction on the experimenter (GUI) window — pulled from
    `eyetracker._win_gui`, the same reference EYNA uses internally — with
    the GUI background temporarily matched to the stim window's. Afterwards
    restores the GUI's dark background and repaints EYNA's recording-mode
    display so the experimenter view returns to normal for the next trials.
    """
    win_gui = getattr(eyetracker, "_win_gui", None)
    changed, saved_color, saved_colorspace = _gui_match_stim_bg(win_stim, win_gui)
    try:
        show_instruction(win_stim, text, win_gui=win_gui)
    finally:
        if changed:
            _gui_restore_bg(win_gui, saved_color, saved_colorspace)
        _repaint_recording_display(eyetracker, verify_check)


def _repaint_recording_display(eyetracker, verify_check) -> None:
    """Hand the GUI window back to EYNA's recording-mode logo/status screen.

    The next verify check repaints it anyway (VerifyCheck.run does so in
    every mode), but repainting here returns the experimenter view to
    normal immediately after the instruction is dismissed.
    """
    if eyetracker is None or verify_check is None:
        return
    if getattr(eyetracker, "mouse_mode", False):
        status = "Recording Mouse Position"
    elif getattr(eyetracker, "eye_tracking_enabled", False):
        status = "Recording Eye Movements"
    else:
        status = "Recording Responses"
    try:
        verify_check._update_experimenter_screen(status)
    except Exception as exc:
        print(f"[instructions] could not repaint recording display: {exc}")


def _make_logo_screen_stims(win, base_dir, main_text, text_pos=(0, 180/_H)):
    """Build the drawables for a logo screen (main text + CMB and CIC logos)
    on one window. Returns a list to draw each frame."""
    cmb_logo_path = Path(base_dir) / "static" / "cmb_logo.png"
    cic_logo_path = Path(base_dir) / "static" / "cic_logo.png"

    drawables = [
        visual.TextStim(
            win,
            text=main_text,
            height=60/_H,
            wrapWidth=2000/_H,
            alignText="center",
            pos=text_pos,
            color=[0, 0, 0],
            colorSpace="rgb255",
        )
    ]

    try:
        drawables.append(visual.ImageStim(
            win, image=str(cmb_logo_path), pos=(-360/_H, -250/_H), size=(950/_H, None)
        ))
    except Exception as e:
        print(f"Failed to load cmb_logo from {cmb_logo_path}: {e}")

    try:
        drawables.append(visual.ImageStim(
            win, image=str(cic_logo_path), pos=(+320/_H, -250/_H), size=(240/_H, None)
        ))
        drawables.append(visual.TextStim(
            win,
            text="Cognition in\nContext Lab",
            height=60/_H,
            wrapWidth=1600/_H,
            alignText="center",
            pos=(640/_H, -250/_H),
            color=[45, 45, 45],
            colorSpace="rgb255",
            bold=False,
        ))
    except Exception as e:
        print(f"Failed to load cic_logo from {cic_logo_path}: {e}")

    return drawables


def draw_welcome_screen(win_stim, win_gui, base_dir):
    """Welcome message + lab logos, continuously presented on both windows."""
    wins = _each_unique((win_stim, win_gui))
    screen_stims = [
        (win, _make_logo_screen_stims(
            win, base_dir,
            "Welcome\n\n"
            "Thank you for your participation today!\n\n"
            "Experimenter press Enter to begin.",
        ))
        for win in wins
    ]

    event.clearEvents()
    while True:
        for _, drawables in screen_stims:
            for d in drawables:
                d.draw()
        _flip_all(wins)

        keys = event.getKeys(keyList=["return", "space", "escape"])
        if "escape" in keys:
            raise KeyboardInterrupt("Experimenter pressed escape at welcome screen.")
        if "return" in keys or "space" in keys:
            return


def draw_task_instructions(win_stim, win_gui=None):
    """Show the PERC (Puzzlemania) task intro screen, mirrored when win_gui given."""
    show_instruction(win_stim, text=PUZZLEMANIA_INTRO, win_gui=win_gui)


def run_instruction_sequence(win_stim, win_gui, base_dir):
    """Welcome screen + PERC intro + calibration-ready prompt (framework Step 5).

    Static screens mirror on the stim and GUI windows so the experimenter
    can read along, and every screen keeps flipping both windows while it
    is up. Temporarily switches the GUI window's bg to match the stim
    window's (so the mirrored screens look identical) and restores the
    GUI's dark bg afterward for the calibration UI / recording-mode logo
    phases that follow.

    CUSTOMIZE THIS: Add your own instruction screens here.
    """
    changed, saved_color, saved_colorspace = _gui_match_stim_bg(win_stim, win_gui)
    try:
        print("Showing instruction sequence...")
        draw_welcome_screen(win_stim, win_gui, base_dir)
        draw_task_instructions(win_stim, win_gui)
        print("Instruction sequence completed.")

        # Mirrored "ready" prompt so the experimenter controls when the
        # calibration interface launches (same flow as Rose01/Unity03).
        wins = _each_unique((win_stim, win_gui))
        ready_stims = [
            (win, visual.TextStim(
                win,
                text="Experimenter press enter to launch calibration.",
                color="black", wrapWidth=1200/_H, height=36/_H, pos=(0, 0),
            ))
            for win in wins
        ]

        event.clearEvents()
        while True:
            for _, stim in ready_stims:
                stim.draw()
            _flip_all(wins)

            keys = event.getKeys(keyList=["return", "escape"])
            if "escape" in keys:
                raise KeyboardInterrupt(
                    "Experimenter pressed escape at calibration-ready screen."
                )
            if "return" in keys:
                for win in wins:
                    win.flip(clearBuffer=True)
                break
    finally:
        if changed:
            _gui_restore_bg(win_gui, saved_color, saved_colorspace)


def draw_goodbye_screen(win_stim, win_gui, base_dir):
    """Thank-you message + lab logos, continuously presented on both windows.

    Switches the GUI window to match the stim background color so the
    mirrored screens look identical. Doesn't restore — the experiment
    is ending after this.
    """
    _gui_match_stim_bg(win_stim, win_gui)
    wins = _each_unique((win_stim, win_gui))
    screen_stims = [
        (win, _make_logo_screen_stims(
            win, base_dir,
            "Thank you for participating in Puzzlemania!\n\n"
            "Your puzzle-solving journey is complete.\n\n"
            "Press Enter to finish.",
        ))
        for win in wins
    ]

    event.clearEvents()
    while True:
        for _, drawables in screen_stims:
            for d in drawables:
                d.draw()
        _flip_all(wins)

        if event.getKeys(keyList=["return", "space", "escape"]):
            return


def wait_for_input(keys=("return", "space", "escape")):
    """Block until any of `keys` is pressed. Raises KeyboardInterrupt on escape."""
    event.clearEvents()
    while True:
        pressed = event.getKeys(keyList=list(keys))
        if "escape" in pressed:
            raise KeyboardInterrupt("Experimenter pressed escape.")
        if pressed:
            return pressed[0]
        core.wait(0.01)
