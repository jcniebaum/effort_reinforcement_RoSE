"""PERC session 2 trial loop and per-trial logic (baseline / choice / effort / persistence).

CUSTOMIZE THIS FILE when changing experiment flow or per-trial behavior.

This is the large per-task module for PERC session 2. It holds the whole
4-phase task:
    baseline (matrix puzzles, no feedback)
    choice   (harder-vs-easier decision)
    effort   (matrix puzzles + feedback + optional solution/tips)
    persistence (matrix puzzles + quit/continue, up to 8)

Session-2 visual differences from PERC_session1's trials.py: puzzles use
smaller answer sets (4-option 2x2 grids; 6/8 also supported), answer options
carry an always-visible thin black border, the puzzle image has a visible
border rect, and the persistence Quit/Continue buttons sit at x = +/-180.

All data goes to ONE wide experiment CSV (27 columns, schema shared with
PERC_session1): one row per matrix trial, with the choice / feedback /
persistence measures as per-trial columns. The session-level easy-vs-hard
choice is stamped onto every row written after the choice screen (blank on
baseline rows, which are written before it). Effort rows are written after
the feedback screen so their feedback columns can be filled; baseline and
persistence rows are written at trial end as before.

Eye-tracking marker convention (via eyetracker.add_marker):
    1 = puzzle onset      2 = first answer click   3 = Next submitted
    4 = feedback onset    5 = solution screen onset

Calibration policy (2026-11-19): calibrate ONCE, before the first trial.
    The EYNA calibration GUI runs at session start (setup_eyetracking_system
    in eyetracking.py) and is never reopened. Before each puzzle a single
    between-trial drift-check target is still shown and scored, but the
    result is only printed to the session log — a failed check never pauses
    recording, never shows "Camera recalibration needed", and never opens the
    recalibration GUI. EYNA's VerifyCheck.run() is deliberately NOT called
    (it recalibrates on failure); see _run_drift_check below.
"""

from __future__ import annotations

import random
import statistics
import time

import pandas as pd
from psychopy import core, event, visual

from .instructions import show_phase_instruction

_H = 1080  # height-unit conversion (height units = pixels / _H)

# Between-trial drift check (log-only; never recalibrates). Each check shows
# one fixation target at a random VERIFY_CHECK_POSITIONS location for EYNA's
# verify-check presentation time (1.25 s on the rig = config.json
# calibration.presentation_time − 500 ms; 2 s in mouse mode), scores it, and
# moves on. With 1 attempt the pre-puzzle timing is identical on every trial
# whether the check passes or fails. Raising this re-shows the target after a
# failed attempt (each extra attempt adds ~presentation time + 0.5 s, on
# failing trials only).
_DRIFT_CHECK_ATTEMPTS = 1

# PERC timing constants. The shared timing.py produces a different timing_params
# dict (trial_duration / warm_up_frames / frames_per_trial), so these PERC-specific
# durations live here rather than being read from timing_params.
_FIXATION_DURATION_S = 1.0
_INTERTRIAL_INTERVAL_S = 0.5


# =============================================================================
# Main experiment loop
# =============================================================================

def run_experiment_loop(stimuli, eyetracker, verify_check, win_stim,
                        timing_params, data_file, exp_info, base_dir):
    """Run the full PERC session 2 task.

    One row per matrix trial goes to `data_file` (the single wide CSV).
    `base_dir` is accepted for framework signature parity.
    """
    resolve_path = stimuli.resolve_path
    starting_trial = int(exp_info.get("Trial", 1))

    mouse_obj = event.Mouse(win=win_stim)

    # Session-level easy-vs-hard choice; blank until the choice screen runs.
    selected_choice = ""
    choice_decision_time_s = None

    # Canonical stimulus background, captured before any verify-check so it can be
    # restored afterward (was general_utils.STIM_BACKGROUND_COLOR).
    stim_bg = tuple(win_stim.color)

    # Between-trial drift-check results, summarized in the session log at the end.
    drift_log = []

    # --- Begin continuous recording (eye-tracking mode only) -----------------
    if eyetracker.eye_tracking_enabled:
        eyetracker.start_recording(trial=starting_trial)

    try:
        # ---- Baseline phase --------------------------------------------------
        trial_counter = starting_trial
        baseline_puzzles = [r for r in stimuli if r["phase"] == "baseline"]
        for row in baseline_puzzles:
            drift_log.append(_between_trial(win_stim, verify_check, trial_counter, stim_bg))
            _, record = run_single_trial(
                trial=trial_counter, row=row, phase="baseline",
                win_stim=win_stim, mouse_obj=mouse_obj, resolve_path=resolve_path,
                eyetracker=eyetracker, exp_info=exp_info,
            )
            _write_trial_row(data_file, record)
            trial_counter += 1
            core.wait(_INTERTRIAL_INTERVAL_S)

        # ---- Choice phase ----------------------------------------------------
        selected_choice, choice_decision_time_s = show_choice_screen(
            win_stim, mouse_obj, exp_info, eyetracker=eyetracker,
        )

        # ---- Effort phase ----------------------------------------------------
        show_phase_instruction(
            win_stim,
            eyetracker=eyetracker,
            verify_check=verify_check,
            text=(
                "Okay. Let's do a mix of harder and easier puzzles for now.\n\n"
                "On this set, we will tell you whether you get the answer right "
                "or wrong. Then, if you want, you will have a chance to read "
                "some tips for solving the ones you missed, and the ones you "
                "got right.\n\n"
                "After you are finished with this set, you will advance to the "
                "final set."
            ),
        )
        effort_puzzles = [r for r in stimuli if r["phase"] == "effort"]
        for row in effort_puzzles:
            drift_log.append(_between_trial(win_stim, verify_check, trial_counter, stim_bg))
            selected_answer, record = run_single_trial(
                trial=trial_counter, row=row, phase="effort",
                win_stim=win_stim, mouse_obj=mouse_obj, resolve_path=resolve_path,
                eyetracker=eyetracker, exp_info=exp_info,
            )
            is_correct = (selected_answer == row["correct_answer"])
            feedback = show_feedback(
                win_stim, mouse_obj, row, is_correct, selected_answer,
                resolve_path, exp_info, eyetracker=eyetracker, trial=trial_counter,
            )
            # Written after the feedback screen so the feedback columns are known.
            _write_trial_row(
                data_file, record,
                selected_choice=selected_choice,
                choice_decision_time_s=choice_decision_time_s,
                **feedback,
            )
            trial_counter += 1
            core.wait(_INTERTRIAL_INTERVAL_S)

        # ---- Persistence phase ----------------------------------------------
        show_phase_instruction(
            win_stim,
            eyetracker=eyetracker,
            verify_check=verify_check,
            text="You are about to start the final set of Puzzlemania!",
        )
        show_phase_instruction(
            win_stim,
            eyetracker=eyetracker,
            verify_check=verify_check,
            text=(
                "Welcome to the final set. It has 8 puzzles.\n\n"
                "You may do as many puzzles as you choose. To keep doing "
                "puzzles, select the 'Do the next puzzle' button. To quit "
                "the puzzles, select the 'Quit this set' button.\n\n"
                "If you choose to quit this set, you will move on to the "
                "next task. You will not be able to go back to the "
                "puzzles.\n\nClick Next to begin."
            ),
        )
        persistence_puzzles = [r for r in stimuli if r["phase"] == "persistence"]
        for row in persistence_puzzles:
            drift_log.append(_between_trial(win_stim, verify_check, trial_counter, stim_bg))
            action, record = run_single_trial_persistence(
                trial=trial_counter, row=row,
                win_stim=win_stim, mouse_obj=mouse_obj, resolve_path=resolve_path,
                eyetracker=eyetracker, exp_info=exp_info,
            )
            _write_trial_row(
                data_file, record,
                selected_choice=selected_choice,
                choice_decision_time_s=choice_decision_time_s,
                persistence_action=action,
            )
            trial_counter += 1
            core.wait(_INTERTRIAL_INTERVAL_S)
            if action == "Quit":
                break

    finally:
        # Always stop recording, even on abort. (Trial rows are flushed as
        # they are written, so there is nothing else to save here.)
        if eyetracker.eye_tracking_enabled:
            try:
                eyetracker.stop_recording()
            except Exception as exc:
                print(f"[run_experiment_loop] stop_recording raised: {exc}")
        _print_drift_summary(drift_log)


# =============================================================================
# Single trial (matrix puzzle; used by baseline and effort)
# =============================================================================

def run_single_trial(trial, row, phase, win_stim, mouse_obj, resolve_path,
                     eyetracker, exp_info):
    """Present one matrix puzzle and collect the response.

    Returns (selected_option_1based, trial_record); the caller writes the CSV
    row (immediately for baseline; after the feedback screen for effort).
    """
    eyetracker.update_current_trial(trial)
    _pin_arrow_cursor(win_stim)

    # Pre-puzzle fixation
    _show_fixation(win_stim, _FIXATION_DURATION_S)

    # Build stimuli for this trial
    stim = _build_puzzle_stim(win_stim, row, resolve_path)
    text_stim = stim["text_stim"]
    puzzle_img = stim["puzzle"]
    puzzle_border = stim["puzzle_border"]
    options = stim["options"]
    borders = stim["borders"]
    next_button = stim["next_button"]
    next_border = stim["next_border"]

    # ---- Marker 1: puzzle onset ---------------------------------------------
    text_stim.draw()
    puzzle_img.draw()
    puzzle_border.draw()
    for b, o in zip(borders, options):
        b.draw()
        o.draw()
    next_border.draw()
    next_button.draw()
    onset_time = win_stim.flip()
    eyetracker.add_marker(trial, marker_code=1)

    # ---- Response loop -------------------------------------------------------
    selected_option = None
    offset_time = None
    response_time = None
    num_clicks = 0
    clicked_options = set()
    time_to_first_click = None
    start_wall = time.time()
    prev_pressed = False  # count one click per physical press

    while True:
        text_stim.draw()
        puzzle_img.draw()
        puzzle_border.draw()
        for i, (b, o) in enumerate(zip(borders, options)):
            if selected_option == i:
                b.lineWidth = 25
                b.lineColor = "green"
            else:
                b.lineWidth = 2
                b.lineColor = "black"
            b.draw()
            o.draw()
        next_border.draw()
        next_button.draw()
        win_stim.flip()

        is_pressed = bool(mouse_obj.getPressed()[0])
        click_edge = is_pressed and not prev_pressed
        prev_pressed = is_pressed

        if click_edge:
            # Count one click per physical press (screen-refresh debounce).
            for i, o in enumerate(options):
                if mouse_obj.isPressedIn(o):
                    if time_to_first_click is None:
                        time_to_first_click = time.time() - start_wall
                        eyetracker.add_marker(trial, marker_code=2)  # response begins
                    num_clicks += 1
                    clicked_options.add(i)
                    selected_option = i
                    break

            if mouse_obj.isPressedIn(next_border) and selected_option is not None:
                offset_time = win_stim.flip()
                eyetracker.add_marker(trial, marker_code=3)  # trial end
                response_time = time.time() - start_wall
                while any(mouse_obj.getPressed()):
                    core.wait(0.01)
                break

        if "escape" in event.getKeys(keyList=["escape"]):
            raise KeyboardInterrupt("Experimenter pressed escape.")

    record = _make_trial_record(
        trial=trial, row=row, phase=phase, exp_info=exp_info,
        eyetracker=eyetracker, onset_time=onset_time, offset_time=offset_time,
        participant_response=selected_option + 1,
        accuracy=int((selected_option + 1) == row["correct_answer"]),
        response_time=response_time, time_to_first_click=time_to_first_click,
        total_clicks=num_clicks, unique_responses_clicked=len(clicked_options),
    )
    return selected_option + 1, record


# =============================================================================
# Single trial (persistence phase — adds quit/continue choice + 5th option)
# =============================================================================

def run_single_trial_persistence(trial, row, win_stim, mouse_obj, resolve_path,
                                 eyetracker, exp_info):
    """Persistence-phase trial: matrix puzzle plus a Quit/Continue decision.

    Returns ("Quit" or "Continue", trial_record); the caller writes the CSV row.
    """
    eyetracker.update_current_trial(trial)
    _pin_arrow_cursor(win_stim)
    _show_fixation(win_stim, _FIXATION_DURATION_S)

    # Puzzle image, text, and visible black border
    text_stim = visual.TextStim(
        win_stim, text=row.get("puzzle_text", "") or "", color="black",
        wrapWidth=900/_H, height=30/_H, pos=(0/_H, 465/_H),
    )
    puzzle = visual.ImageStim(
        win_stim, image=resolve_path(row["puzzle_image"]),
        pos=(0/_H, 175/_H), size=(500/_H, 420/_H),
    )
    puzzle_border = visual.Rect(
        win_stim, width=510/_H, height=430/_H, pos=(0/_H, 175/_H),
        lineColor="black", lineWidth=2, fillColor=None,
    )

    # 4 options on a 2x2 grid, plus an optional 5th "non-answer" option.
    option_paths = [resolve_path(row[f"answer_{i + 1}"]) for i in range(4)]
    if pd.notna(row.get("non_answer")) and row.get("non_answer"):
        option_paths.append(resolve_path(row["non_answer"]))

    options, borders = [], []
    for i, img in enumerate(option_paths):
        pos = (((-150 + (i % 2) * 300) / _H, (-150 - (i // 2) * 200) / _H)
               if i < 4 else (525/_H, -170/_H))
        options.append(visual.ImageStim(win_stim, image=img, pos=pos, size=(150/_H, 125/_H)))
        borders.append(visual.Rect(
            win_stim, width=155/_H, height=130/_H, pos=pos,
            lineColor="black", lineWidth=2,
        ))

    continue_btn = visual.TextStim(
        win_stim, text="Do the next puzzle", pos=(-180/_H, -475/_H),
        color="black", height=30/_H,
    )
    continue_border = visual.Rect(
        win_stim, width=270/_H, height=50/_H, pos=(-180/_H, -475/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )
    quit_btn = visual.TextStim(
        win_stim, text="Quit this set", pos=(180/_H, -475/_H), color="black", height=30/_H,
    )
    quit_border = visual.Rect(
        win_stim, width=270/_H, height=50/_H, pos=(180/_H, -475/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )
    next_btn = visual.TextStim(
        win_stim, text="Next", pos=(750/_H, -450/_H), color="black", height=30/_H,
    )
    next_border = visual.Rect(
        win_stim, width=150/_H, height=50/_H, pos=(750/_H, -450/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )

    # Marker 1: puzzle onset
    text_stim.draw()
    puzzle.draw()
    puzzle_border.draw()
    for b, o in zip(borders, options):
        b.draw()
        o.draw()
    for d in (continue_border, continue_btn, quit_border, quit_btn,
              next_border, next_btn):
        d.draw()
    onset_time = win_stim.flip()
    eyetracker.add_marker(trial, marker_code=1)

    selected_option = None
    additional_button_clicked = None
    offset_time = None
    response_time = None
    total_clicks = 0
    responses_clicked = set()
    time_to_first_click = None
    start_wall = time.time()
    prev_pressed = False  # count one click per physical press

    while True:
        text_stim.draw()
        puzzle.draw()
        puzzle_border.draw()
        for i, (b, o) in enumerate(zip(borders, options)):
            if selected_option == i:
                b.lineWidth = 10
                b.lineColor = "green"
            else:
                b.lineWidth = 2
                b.lineColor = "black"
            b.draw()
            o.draw()

        # Highlight the selected quit/continue button
        for border, label in ((quit_border, "Quit"), (continue_border, "Continue")):
            if additional_button_clicked == label:
                border.lineColor = "green"
                border.lineWidth = 10
            else:
                border.lineColor = "black"
                border.lineWidth = 3
        for d in (quit_border, quit_btn, continue_border, continue_btn,
                  next_border, next_btn):
            d.draw()
        win_stim.flip()

        is_pressed = bool(mouse_obj.getPressed()[0])
        click_edge = is_pressed and not prev_pressed
        prev_pressed = is_pressed

        if click_edge:
            for i, o in enumerate(options):
                if mouse_obj.isPressedIn(o):
                    if time_to_first_click is None:
                        time_to_first_click = time.time() - start_wall
                        eyetracker.add_marker(trial, marker_code=2)
                    total_clicks += 1
                    selected_option = i
                    responses_clicked.add(i + 1)
            if mouse_obj.isPressedIn(quit_border):
                additional_button_clicked = "Quit"
            if mouse_obj.isPressedIn(continue_border):
                additional_button_clicked = "Continue"

            if (mouse_obj.isPressedIn(next_border)
                    and selected_option is not None
                    and additional_button_clicked is not None):
                offset_time = win_stim.flip()
                eyetracker.add_marker(trial, marker_code=3)
                response_time = time.time() - start_wall
                while any(mouse_obj.getPressed()):
                    core.wait(0.01)
                break

        if "escape" in event.getKeys(keyList=["escape"]):
            raise KeyboardInterrupt("Experimenter pressed escape.")

    record = _make_trial_record(
        trial=trial, row=row, phase="persistence", exp_info=exp_info,
        eyetracker=eyetracker, onset_time=onset_time, offset_time=offset_time,
        participant_response=selected_option + 1,
        accuracy=int((selected_option + 1) == row["correct_answer"]),
        response_time=response_time, time_to_first_click=time_to_first_click,
        total_clicks=total_clicks, unique_responses_clicked=len(responses_clicked),
    )
    return additional_button_clicked, record


# =============================================================================
# Non-matrix screens: choice, feedback
# =============================================================================

def show_choice_screen(win_stim, mouse_obj, exp_info, eyetracker=None):
    """Harder-vs-easier choice screen.

    Returns (selected_choice, decision_time_s); the trial loop stamps these
    onto every subsequent CSV row.
    """
    selected_choice = None
    start_wall = time.time()

    choice_text = visual.TextStim(
        win_stim,
        text="For the next set of puzzles, which kind would you like to do?",
        color="black", wrapWidth=700/_H, height=40/_H, pos=(0/_H, 200/_H),
    )
    easy_button = visual.TextStim(
        win_stim, text="Puzzles that are the same level\nas the first set (Kind of Easy)",
        pos=(-230/_H, -50/_H), color="black", height=25/_H, alignHoriz="center",
    )
    easy_border = visual.Rect(
        win_stim, width=400/_H, height=100/_H, pos=(-230/_H, -50/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )
    hard_button = visual.TextStim(
        win_stim, text="Puzzles that are more\nchallenging (Harder)",
        pos=(230/_H, -50/_H), color="black", height=25/_H, alignHoriz="center",
    )
    hard_border = visual.Rect(
        win_stim, width=400/_H, height=100/_H, pos=(230/_H, -50/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )
    next_button = visual.TextStim(
        win_stim, text="Next", pos=(750/_H, -450/_H), color="black", height=30/_H,
    )
    next_border = visual.Rect(
        win_stim, width=150/_H, height=50/_H, pos=(750/_H, -450/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )

    while True:
        choice_text.draw()
        for border, label, choice_value in (
            (easy_border, easy_button, "easy"),
            (hard_border, hard_button, "hard"),
        ):
            if selected_choice == choice_value:
                border.lineWidth = 10
                border.lineColor = "green"
            else:
                border.lineWidth = 3
                border.lineColor = "black"
            border.draw()
            label.draw()
        next_border.draw()
        next_button.draw()
        win_stim.flip()

        if mouse_obj.getPressed()[0]:
            if mouse_obj.isPressedIn(easy_border):
                selected_choice = "easy"
            elif mouse_obj.isPressedIn(hard_border):
                selected_choice = "hard"
            elif mouse_obj.isPressedIn(next_border) and selected_choice is not None:
                decision_time = time.time() - start_wall
                while any(mouse_obj.getPressed()):
                    core.wait(0.01)
                return selected_choice, decision_time

        if "escape" in event.getKeys(keyList=["escape"]):
            raise KeyboardInterrupt("Experimenter pressed escape at choice screen.")


def show_feedback(win_stim, mouse_obj, row, is_correct, selected_answer,
                  resolve_path, exp_info, eyetracker=None, trial=None):
    """Post-trial feedback + optional solution/tips screen (effort phase only).

    Returns a dict of the feedback CSV columns for this trial:
    feedback_decision, feedback_decision_time_s, solution_view_time_s.
    """
    # Marker 4: feedback screen onset
    if eyetracker is not None and trial is not None:
        eyetracker.add_marker(trial, marker_code=4)

    feedback_image_path = (
        "images/correct_feedback.png" if is_correct
        else "images/incorrect_feedback.png"
    )
    resolved = resolve_path(feedback_image_path) or feedback_image_path

    feedback_image = visual.ImageStim(
        win_stim, image=resolved, pos=(0/_H, 100/_H), size=(100/_H, 100/_H),
    )
    feedback_text = visual.TextStim(
        win_stim,
        text=(
            "That's correct. Would you like to see how we solved this puzzle?"
            if is_correct else
            "That's incorrect. Would you like to see how we solved this puzzle?"
        ),
        pos=(0/_H, -50/_H), color="black", wrapWidth=700/_H, height=30/_H,
    )
    solution_button = visual.TextStim(
        win_stim, text="See Solution", pos=(-200/_H, -150/_H), color="black", height=20/_H,
    )
    solution_border = visual.Rect(
        win_stim, width=300/_H, height=50/_H, pos=(-200/_H, -150/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )
    skip_button = visual.TextStim(
        win_stim, text="No, I would like to move on", pos=(200/_H, -150/_H),
        color="black", height=20/_H,
    )
    skip_border = visual.Rect(
        win_stim, width=300/_H, height=50/_H, pos=(200/_H, -150/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )
    next_button = visual.TextStim(
        win_stim, text="Next", pos=(750/_H, -450/_H), color="black", height=30/_H,
    )
    next_border = visual.Rect(
        win_stim, width=150/_H, height=50/_H, pos=(750/_H, -450/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )

    start_wall = time.time()
    selected_solution = None
    solution_view_time = None

    while True:
        feedback_image.draw()
        feedback_text.draw()
        solution_border.draw()
        solution_button.draw()
        skip_border.draw()
        skip_button.draw()
        win_stim.flip()

        if mouse_obj.getPressed()[0]:
            if mouse_obj.isPressedIn(solution_border):
                selected_solution = "See Solution"
                solution_view_start = time.time()
                if eyetracker is not None and trial is not None:
                    eyetracker.add_marker(trial, marker_code=5)  # solution screen onset

                selected_text = visual.TextStim(
                    win_stim, text="Okay. You answered:", pos=(-250/_H, 425/_H),
                    color="black", height=30/_H,
                )
                selected_answer_img = visual.ImageStim(
                    win_stim, image=resolve_path(row[f"answer_{selected_answer}"]),
                    pos=(-250/_H, 325/_H), size=(150/_H, 125/_H),
                )
                correct_text = visual.TextStim(
                    win_stim, text="The solution is:", pos=(250/_H, 425/_H),
                    color="black", height=30/_H,
                )
                correct_answer_img = visual.ImageStim(
                    win_stim, image=resolve_path(row[f"answer_{row['correct_answer']}"]),
                    pos=(250/_H, 325/_H), size=(150/_H, 125/_H),
                )
                solution_image = visual.ImageStim(
                    win_stim, image=resolve_path(row["solution_image"]),
                    pos=(0/_H, -150/_H), size=(1920/_H, 1080/_H),
                )
                while True:
                    solution_image.draw()
                    selected_text.draw()
                    selected_answer_img.draw()
                    correct_text.draw()
                    correct_answer_img.draw()
                    next_border.draw()
                    next_button.draw()
                    win_stim.flip()

                    if mouse_obj.getPressed()[0] and mouse_obj.isPressedIn(next_border):
                        solution_view_time = time.time() - solution_view_start
                        while any(mouse_obj.getPressed()):
                            core.wait(0.01)
                        break
                break

            elif mouse_obj.isPressedIn(skip_border):
                selected_solution = "Skip"
                while any(mouse_obj.getPressed()):
                    core.wait(0.01)
                break

        if "escape" in event.getKeys(keyList=["escape"]):
            raise KeyboardInterrupt("Experimenter pressed escape at feedback screen.")

    decision_time = time.time() - start_wall
    return {
        "feedback_decision": selected_solution,
        "feedback_decision_time_s": decision_time,
        "solution_view_time_s": (
            solution_view_time if selected_solution == "See Solution" else None
        ),
    }


# =============================================================================
# Helpers
# =============================================================================

def _show_fixation(win_stim, duration):
    win_stim.flip()
    core.wait(duration)


def _pin_arrow_cursor(win):
    """Pin the stim window's cursor to the OS arrow (keeps it from disappearing)."""
    try:
        handle = getattr(win, "winHandle", None)
        if handle is None:
            return
        cursor = handle.get_system_mouse_cursor(handle.CURSOR_DEFAULT)
        handle.set_mouse_cursor(cursor)
    except Exception as exc:
        if not getattr(_pin_arrow_cursor, "_warned", False):
            print(f"[cursor] failed to pin arrow cursor: {type(exc).__name__}: {exc}")
            _pin_arrow_cursor._warned = True


def _between_trial(win_stim, verify_check, trial, stim_bg):
    """Between-trial drift check: measured and logged, NEVER recalibrates.

    Eye-tracking and mouse modes show one fixation target and log the gaze
    error; behavioral mode skips the check (nothing to measure). Always
    returns after a fixed, short time: there is no wait for fixation and no
    experimenter keypress, whatever the gaze data look like.

    Returns the drift-check result dict (see _run_drift_check), or None.
    """
    et = getattr(verify_check, "eyetracker", None)
    if not (et and getattr(et, "eye_tracking_enabled", False)):
        return None  # Behavioral mode: nothing to verify.

    win_stim.color = stim_bg
    win_stim.flip()

    try:
        result = _run_drift_check(verify_check, trial)
    except Exception as exc:
        print(f"[drift-check] error on trial {trial}: {exc} — proceeding")
        result = None

    win_stim.color = stim_bg
    win_stim.flip()
    return result


def _run_drift_check(verify_check, trial):
    """Show one drift-check target, score it with EYNA, and log it — no recalibration.

    Uses the experiment's own EYNA VerifyCheck object (same target image,
    positions, timing, and error calculation) but runs only the measurement
    half of VerifyCheck.run() (eyna 5.3.8). The failure half of run() — pause
    recording, write a -1 recalibration marker, show "Camera recalibration
    needed", wait for Enter, reopen the calibration GUI — is never reached, so
    recording runs continuously from the first trial to the last.

    Returns {"trial", "target_px", "error_deg", "threshold_deg", "passed"},
    or None if the check could not run.
    """
    vc = verify_check
    et = vc.eyetracker
    mouse_mode = getattr(vc, "mouse_mode", False)
    status = "Recording Mouse Position" if mouse_mode else "Recording Eye Movements"

    # Same preamble as VerifyCheck.run(): repaint a clean background, then
    # flush the gaze buffer to disk during this non-critical period.
    vc.win_stim.clearBuffer()
    vc.win_stim.flip()
    if hasattr(et, "flush_buffer"):
        et.flush_buffer()
    vc._update_experimenter_screen(status, trial)

    if mouse_mode:
        if hasattr(et, "set_cursor_visible"):
            et.set_cursor_visible(True)
    else:
        cal = et.calibration_manager
        if not cal.calibration_complete or cal.coef_x is None or cal.coef_y is None:
            print(f"[drift-check] trial {trial}: skipped (no calibration model)")
            return None

    # One target at a random position, scored by EYNA's own routine.
    target_pos = random.choice(vc.all_target_positions)
    vc.target_positions = [target_pos]
    vc.max_attempts = _DRIFT_CHECK_ATTEMPTS
    vc.initialize_verification()
    passed = bool(vc.run_verification())

    point = vc.verification_data.get(0)
    error = float(point["error"]) if point else None
    threshold = float(getattr(vc, "error_threshold", float("nan")))
    target_px = (round(target_pos[0] * _H), round(target_pos[1] * _H))

    if error is None:
        verdict = "no valid gaze samples (blink / track loss)"
        short = "no gaze data"
    elif passed:
        verdict = f"{error:.2f} deg — OK"
        short = f"{error:.2f} deg OK"
    else:
        verdict = f"{error:.2f} deg — over {threshold:.1f} deg threshold"
        short = f"{error:.2f} deg (over {threshold:.1f})"
    print(
        f"[drift-check] trial {trial}: target {target_px} px, {verdict}. "
        "Continuing (no recalibration)."
    )
    vc._update_experimenter_screen(f"{status}  |  drift check: {short}", trial)

    return {
        "trial": trial,
        "target_px": target_px,
        "error_deg": error,
        "threshold_deg": threshold,
        "passed": passed,
    }


def _print_drift_summary(drift_log):
    """Print an end-of-session drift-check summary to the session log."""
    try:
        results = [r for r in drift_log if r is not None]
        if not results:
            return
        errors = [r["error_deg"] for r in results if r["error_deg"] is not None]
        n_ok = sum(1 for r in results if r["passed"])
        n_no_data = len(results) - len(errors)
        line = f"[drift-check] summary: {n_ok}/{len(results)} checks within threshold"
        if errors:
            line += (
                f"; error median {statistics.median(errors):.2f} deg, "
                f"max {max(errors):.2f} deg"
            )
        if n_no_data:
            line += f"; {n_no_data} with no valid gaze samples"
        print(line + ". Calibrated once at session start; no recalibrations.")
    except Exception as exc:
        print(f"[drift-check] could not summarize drift checks: {exc}")


def _build_puzzle_stim(win_stim, row, resolve_path):
    """Construct the PsychoPy stimuli for one matrix puzzle (4-, 6-, or 8-option grid)."""
    num_answers = int(row.get("num_answers", 8))
    if num_answers == 4:
        grid_positions = [
            ((-150 + (i % 2) * 300) / _H, (-150 - (i // 2) * 200) / _H) for i in range(4)
        ]
    elif num_answers == 6:
        grid_positions = [
            ((-200 + (i % 3) * 250) / _H, (-175 - (i // 3) * 150) / _H) for i in range(6)
        ]
    elif num_answers == 8:
        grid_positions = [
            ((-300 + (i % 4) * 200) / _H, (-175 - (i // 4) * 150) / _H) for i in range(8)
        ]
    else:
        raise ValueError(f"Unsupported num_answers={num_answers}; use 4, 6, or 8.")

    text_stim = visual.TextStim(
        win_stim, text=row.get("puzzle_text", "") or "", color="black",
        wrapWidth=1200/_H, height=30/_H, pos=(0/_H, 425/_H),
    )
    puzzle = visual.ImageStim(
        win_stim, image=resolve_path(row["puzzle_image"]),
        pos=(0/_H, 175/_H), size=(500/_H, 420/_H),
    )
    puzzle_border = visual.Rect(
        win_stim, width=510/_H, height=430/_H, pos=(0/_H, 175/_H),
        lineColor="black", lineWidth=2, fillColor=None,
    )
    options, borders = [], []
    for i in range(num_answers):
        img = resolve_path(row[f"answer_{i + 1}"])
        pos = grid_positions[i]
        options.append(visual.ImageStim(win_stim, image=img, pos=pos, size=(150/_H, 125/_H)))
        borders.append(visual.Rect(
            win_stim, width=155/_H, height=130/_H, pos=pos,
            lineColor="black", lineWidth=2,
        ))
    next_button = visual.TextStim(
        win_stim, text="Next", pos=(750/_H, -450/_H), color="black", height=30/_H,
    )
    next_border = visual.Rect(
        win_stim, width=150/_H, height=50/_H, pos=(750/_H, -450/_H),
        fillColor="darkgray", lineColor="black", lineWidth=3,
    )
    return {
        "text_stim": text_stim,
        "puzzle": puzzle,
        "puzzle_border": puzzle_border,
        "options": options,
        "borders": borders,
        "next_button": next_button,
        "next_border": next_border,
    }


def _sync_time_ms(psychopy_time, eyetracker):
    """Convert a PsychoPy flip timestamp to ms on the eyetracker's time base.

    Eye-tracking mode: ms since recording started. Behavioral mode (no recording,
    start_time == 0): absolute PsychoPy ms — matching the reference trials.py.
    """
    if psychopy_time is None:
        return float("nan")
    start = getattr(eyetracker, "start_time", 0.0) or 0.0
    return (psychopy_time - start) * 1000.0


def _mode_label(eyetracker):
    """Return the CSV `mode` label for the current run."""
    if getattr(eyetracker, "mouse_mode", False):
        return "MOUSE"
    if getattr(eyetracker, "eye_tracking_enabled", False):
        return "EYE_TRACKING"
    return "BEHAVIORAL"


def _make_trial_record(trial, row, phase, exp_info, eyetracker, onset_time,
                       offset_time, participant_response, accuracy,
                       response_time, time_to_first_click, total_clicks,
                       unique_responses_clicked):
    """Assemble the per-trial (non-choice/feedback/persistence) CSV fields."""
    onset_ms = _sync_time_ms(onset_time, eyetracker)
    offset_ms = _sync_time_ms(offset_time, eyetracker)
    duration_ms = (
        offset_ms - onset_ms
        if (onset_time is not None and offset_time is not None) else float("nan")
    )
    return {
        "trial": trial,
        "stimulus": row["puzzle_image"],
        "onset_ms": onset_ms,
        "offset_ms": offset_ms,
        "duration_ms": duration_ms,
        "mode": _mode_label(eyetracker),
        "phase": phase,
        "trial_id": row.get("trial_id", ""),
        "puzzle_id": row.get("puzzle_id", ""),
        "puzzle_difficulty": row.get("puzzle_difficulty", ""),
        "label": row.get("label", ""),
        "num_answers": int(row.get("num_answers", 8)),
        "correct_answer": int(row["correct_answer"]),
        "participant_response": participant_response,
        "accuracy": accuracy,
        "response_time": response_time,
        "time_to_first_click": time_to_first_click,
        "total_clicks": total_clicks,
        "unique_responses_clicked": unique_responses_clicked,
        "participant_id": exp_info["Subject #"],
        "experimenter": exp_info["Experimenter"],
    }


def _csv(v):
    """Sanitize a value for a comma-separated field ('' for None)."""
    if v is None:
        return ""
    return str(v).replace(",", ";")


def _fmt_s(v):
    """Format a seconds value to 4 decimals ('' for None/blank)."""
    if v is None or v == "":
        return ""
    return f"{float(v):.4f}"


def _write_trial_row(data_file, record, selected_choice="",
                     choice_decision_time_s=None, feedback_decision="",
                     feedback_decision_time_s=None, solution_view_time_s=None,
                     persistence_action=""):
    """Append one trial's row to the single wide experiment CSV (27 columns).

    Column order must match CSV_HEADER in experiment.py. The choice / feedback /
    persistence kwargs default to blank for phases where they don't apply.
    """
    fields = [
        str(record["trial"]),
        _csv(record["stimulus"]),
        f"{record['onset_ms']:.3f}",
        f"{record['offset_ms']:.3f}",
        f"{record['duration_ms']:.3f}",
        record["mode"],
        record["phase"],
        _csv(record["trial_id"]),
        _csv(record["puzzle_id"]),
        _csv(record["puzzle_difficulty"]),
        _csv(record["label"]),
        str(record["num_answers"]),
        str(record["correct_answer"]),
        str(record["participant_response"]),
        str(record["accuracy"]),
        _fmt_s(record["response_time"]),
        _fmt_s(record["time_to_first_click"]),
        str(record["total_clicks"]),
        str(record["unique_responses_clicked"]),
        _csv(selected_choice),
        _fmt_s(choice_decision_time_s),
        _csv(feedback_decision),
        _fmt_s(feedback_decision_time_s),
        _fmt_s(solution_view_time_s),
        _csv(persistence_action),
        _csv(record["participant_id"]),
        _csv(record["experimenter"]),
    ]
    data_file.write(",".join(fields) + "\n")
    data_file.flush()
