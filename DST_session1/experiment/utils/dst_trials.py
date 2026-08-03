"""
DST Trial Blocks
================

Concrete TrialBlock subclasses for each phase of the DST experiment.

Each class implements run_single_trial() and gets all shared state
(windows, eyetracker, output dirs, debug settings) through ctx.
Phase-specific parameters (inhibition_config, image_paths, etc.) are
passed to __init__ and stored as instance variables.

Inhibition task phases
-----------------------
PracticeInhibitionBlock  — one pass of practice; use run_until_passed() to repeat
InhibitionTrialBlock     — base class for the three choice-based inhibition phases
  ForcedChoiceBlock      — participant must choose the required_task key
  FreeChoiceBlock        — participant freely picks; records median RT on ctx
  TrainingBlock          — reward training with group-based reward logic

Switch task phases
-------------------
SwitchPracticeBlock — one pass of switch practice; use run_until_passed() to repeat
SwitchTrialBlock    — base class for choice-based switch phases
  AutoSwitchBlock   — experiment auto-selects required task (familiarization)
  FreeSwitchBlock   — participant freely picks high/low demand task

Module-level helpers
---------------------
_response_loop      — unified response polling loop (replaces former _dot_task_loop
                      and _switch_task_loop; caller provides a draw_fn closure)
"""

import random
import logging
from psychopy import visual, core, event

from .trial_runner import TrialBlock, MARKERS
from .dst_config import get_color, get_direction, calculate_median_correct_response_time
from . import general_utils
from .display_utils import (
    DOT_SPEED, DOT_SIZE, DOT_FIELD_SIZE,
    SHIP_SIZE, SHIP_LEFT_POS, SHIP_RIGHT_POS, FEEDBACK_HEIGHT,
    SWITCH_ITEM_SIZE, SWITCH_SHIP_LEFT_POS, SWITCH_SHIP_RIGHT_POS,
    draw_key_reminders, draw_key_reminders_switch,
)

logger = logging.getLogger(__name__)

# ── Timing constants ───────────────────────────────────────────────────── #
# Random pause before each stimulus so participants can't predict onset.
FIXATION_JITTER_MIN = 0.75   # seconds
FIXATION_JITTER_MAX = 1.0    # seconds
# How long the task-cue image is shown before the dot stimulus appears.
TASK_CUE_SECS       = 1.0
# How long the ✓ / X feedback is shown after each response.
FEEDBACK_SECS       = 0.75
# How long the reward image is shown after each training trial (longer so participants
# can read their total). Original was 1.75 s; Jesse confirmed 1.25 s.
REWARD_DISPLAY_SECS = 1.25

# ── Crash-recovery constants ────────────────────────────────────────────── #
# Fallback median RT used in debug mode when baseline data cannot be loaded.
# Only affects Group 1 reward logic (RT vs baseline comparison).
# Set to a typical mid-range value; replace with a real run's median before
# any data-collection sessions.
DEBUG_BASELINE_RT_FALLBACK = 0.5   # seconds


# ------------------------------------------------------------------ #
# Module-level helpers shared by multiple blocks                       #
# ------------------------------------------------------------------ #

def _make_dots(win, n_dots, direction, color, coherence):
    """Create a DotStim with the experiment-standard display parameters."""
    return visual.DotStim(
        win, nDots=n_dots, dotSize=DOT_SIZE, fieldShape='circle', fieldSize=DOT_FIELD_SIZE,
        dir=direction, color=color, colorSpace='rgb', speed=DOT_SPEED,
        coherence=coherence, dotLife=-1, signalDots='same',
    )


def _make_dot_background(win):
    """mid luminance blue circular disc drawn beneath dot stimuli so dots stay visible on blue background."""
    return visual.Circle(
        win, radius=DOT_FIELD_SIZE / 2, pos=(0, 0),
        fillColor=(-1, -1, -1), lineColor=(-1, -1, -1),
    )


def _make_ships(win, inhibition_config):
    """Return (left_ship, right_ship) ImageStim objects for the inhibition task."""
    left  = visual.ImageStim(win, image=inhibition_config.left_task_image,  pos=SHIP_LEFT_POS,  size=SHIP_SIZE)
    right = visual.ImageStim(win, image=inhibition_config.right_task_image, pos=SHIP_RIGHT_POS, size=SHIP_SIZE)
    return left, right


def _response_loop(win, draw_fn, debug_config, correct_answer):
    """
    Run the response loop for one trial.

    draw_fn() is called each frame to redraw stimuli.  Polls until 'f' or 'j'
    is pressed.  In debug auto_keypress mode, returns immediately with the
    correct answer after a short delay.
    Returns (response_key, response_time_in_seconds).
    Quits cleanly on 'escape'.

    Replaces the former _dot_task_loop and _switch_task_loop — both had
    identical polling logic differing only in what they drew each frame.
    """
    if debug_config.enabled and debug_config.auto_keypress:
        core.wait(debug_config.auto_keypress_delay)
        logger.debug("Auto-respond: '%s'", correct_answer)
        return correct_answer, debug_config.auto_keypress_delay

    event.clearEvents()
    clock = core.Clock()
    response = None
    while response is None:
        draw_fn()
        win.flip()
        keys = event.getKeys(keyList=['f', 'j', 'escape'], timeStamped=clock)
        if keys:
            key, rt = keys[0]
            if key == 'escape':
                win.close()
                core.quit()
            else:
                response = key
    return response, rt


def _show_dot_feedback(win, correct):
    """Draw the ✓ / X feedback text (does not flip)."""
    text  = '✓' if correct else 'X'
    color = 'green' if correct else 'red'
    visual.TextStim(win, text=text, color=color, pos=(0, 0), height=FEEDBACK_HEIGHT).draw()


def _write_eyna(ctx, stage_trial_num, phase_label, trial_type,
                onset_time, response_time, response, correct,
                onset_marker_code=1, response_marker_code=2):
    """
    Append one timing row to the EYNA data file if eye tracking is active.

    Columns (match header written by general_utils.setup_experiment_info):
      absolute_trial_num, stage_name, stage_trial_num, trial_type,
      onset_synced_ms, response_synced_ms, trial_duration_ms,
      onset_marker_code, response_marker_code,
      response_key, correct, reaction_time_ms
    """
    if not (ctx.eyetracker and ctx.eyetracker.eye_tracking_enabled and ctx.eyna_data_file):
        return
    onset_ms    = (onset_time - ctx.eyetracker.start_time) * 1000
    response_ms = (onset_time + response_time - ctx.eyetracker.start_time) * 1000
    duration_ms = response_ms - onset_ms
    ctx.eyna_data_file.write(
        f"{ctx.absolute_trial_num},{phase_label},{stage_trial_num},{trial_type},"
        f"{onset_ms:.3f},{response_ms:.3f},{duration_ms:.3f},"
        f"{onset_marker_code},{response_marker_code},"
        f"{response},{correct},{response_time * 1000:.3f}\n"
    )
    ctx.eyna_data_file.flush()


def _make_dots_from_row(win, row):
    """Create (dots1, dots2) from the standard CSV columns for a dot-motion trial."""
    coherence = float(row['coherence'])
    dots1 = _make_dots(win, int(row['count_color1']),
                       get_direction(row['direction1']), get_color(row['color1']), coherence)
    dots2 = _make_dots(win, int(row['count_color2']),
                       get_direction(row['direction2']), get_color(row['color2']), coherence)
    return dots1, dots2


def _show_fixation(win, reminders_fn=None):
    """
    Reset to default background and flip, with optional reminders drawn.

    Does NOT wait — caller is responsible for the subsequent core.wait().
    Setting win.color here clears any background left from a prior stimulus
    (e.g. reward image in TrainingBlock).

    Note: '+' TextStim commented out — verify_check already shows cross_target.png
    (also a '+') before each trial, making the dst fixation redundant.
    """
    from psychopy import visual  # noqa: F401 — kept in case '+' is re-enabled below
    win.color = general_utils.STIM_BACKGROUND_COLOR
    # visual.TextStim(win, text='+', color=[1, 1, 1], height=75, pos=(0, 0)).draw()
    if reminders_fn:
        reminders_fn()
    win.flip()


# ------------------------------------------------------------------ #
# PracticeInhibitionBlock                                              #
# ------------------------------------------------------------------ #

class PracticeInhibitionBlock(TrialBlock):
    """
    One pass of inhibition practice trials.

    Call run_until_passed(csv_path, output_name) to repeat the block
    until MIN_CORRECT_TO_PASS trials are answered correctly.

    Supports EYNA eye-tracking markers (marker 1 = stimulus onset,
    marker 2 = response).
    """

    _task_category = 'inhibition – practice'

    def __init__(self, ctx, inhibition_config):
        super().__init__(ctx)
        self.inhibition_config = inhibition_config

    def run_single_trial(self, row, stage_trial_num):
        win = self.ctx.win_stim
        cfg = self.inhibition_config

        win.color = general_utils.STIM_BACKGROUND_COLOR

        # Parse trial parameters
        count_color1   = int(row['count_color1'])
        count_color2   = int(row['count_color2'])
        color1         = get_color(row['color1'])
        color2         = get_color(row['color2'])
        direction1     = get_direction(row['direction1'])
        direction2     = get_direction(row['direction2'])
        coherence      = float(row['coherence'])
        trial_type     = row['trial_type']
        motion_correct = row['motion_correct_answer']
        color_correct  = row['color_correct_answer']

        if trial_type == 'motion':
            task_img       = visual.ImageStim(win, image=cfg.direction_task_image, pos=(0, 0), size=SHIP_SIZE)
            correct_answer = motion_correct
        else:
            task_img       = visual.ImageStim(win, image=cfg.color_task_image, pos=(0, 0), size=SHIP_SIZE)
            correct_answer = color_correct

        # Task cue
        task_img.draw()
        draw_key_reminders()
        win.flip()
        self._mark(MARKERS['trial_onset'])   # trial-boundary: open
        self._mark(MARKERS['cue'])
        core.wait(TASK_CUE_SECS)

        # Dot stimuli
        dots1  = _make_dots(win, count_color1, direction1, color1, coherence)
        dots2  = _make_dots(win, count_color2, direction2, color2, coherence)
        dot_bg = _make_dot_background(win)

        onset_time = win.flip()   # blank flip — timestamp used for EYNA sync
        self._mark(MARKERS['stimulus'])

        def _draw():
            draw_key_reminders()
            dot_bg.draw()
            dots1.draw()
            dots2.draw()
        response, response_time = _response_loop(win, _draw, self.ctx.debug, correct_answer)
        correct = (response == correct_answer)

        self._mark(MARKERS['response'])

        # Feedback
        draw_key_reminders()
        _show_dot_feedback(win, correct)
        win.flip()
        self._mark(MARKERS['feedback'])
        core.wait(FEEDBACK_SECS)

        _write_eyna(self.ctx, stage_trial_num, 'practice', trial_type,
                    onset_time, response_time, response, correct)

        return {
            'participant_id':        cfg.participant_id,
            'trial_type':            trial_type,
            'trial_id':              row['trial_id'],
            'group_id':              row['group_id'],
            'count_color1':          count_color1,
            'count_color2':          count_color2,
            'color1':                row['color1'],
            'color2':                row['color2'],
            'direction1':            row['direction1'],
            'direction2':            row['direction2'],
            'majority_direction':    row['majority_direction'],
            'coherence':             coherence,
            'congruence':            row['congruency'],
            'motion_correct_answer': motion_correct,
            'color_correct_answer':  color_correct,
            'response':              response,
            'correct':               correct,
            'response_time':         response_time,
            'iteration_inhibition':  cfg.iteration,
        }


# ------------------------------------------------------------------ #
# InhibitionTrialBlock — base class for choice-based inhibition phases #
# ------------------------------------------------------------------ #

class InhibitionTrialBlock(TrialBlock):
    """
    Base class for the three choice-based inhibition phases:
    ForcedChoiceBlock, FreeChoiceBlock, TrainingBlock.

    PracticeInhibitionBlock is NOT a subclass — it has no choice phase.

    Subclasses must set _phase_label and implement _post_choice_timing().
    Subclasses may also override _get_background(), _is_valid_choice(),
    and _show_feedback() for block-specific behaviour.

    Class attributes
    ----------------
    _phase_label      : str  — written to the EYNA timing CSV
    _box_size         : (w, h) — highlight Rect dimensions (pixels)
    _left_pos         : (x, y) — ship positions (from display_utils)
    _right_pos        : (x, y)
    _choice_reminders : callable or None
        Function drawn after ships on the choice screen and after the
        selection highlight.  Set to None in TrainingBlock (no reminders
        shown during training; see temp_devlog/experimental_design_todos.md).
    """

    _phase_label      = None
    _box_size         = (260/1080, 260/1080)
    _left_pos         = SHIP_LEFT_POS
    _right_pos        = SHIP_RIGHT_POS
    _choice_reminders = staticmethod(draw_key_reminders)

    def __init__(self, ctx, inhibition_config):
        super().__init__(ctx)
        self.cfg = inhibition_config   # self.cfg is required by TrialBlock._run_choice_loop

    # ── Subclass hooks ──────────────────────────────────────────────

    def _get_background(self, row):
        """
        Return a full-screen ImageStim to draw behind ships on the choice screen.

        Default: standard_background (space background).
        Override in TrainingBlock for reward-specific backgrounds.
        """
        return visual.ImageStim(
            self.ctx.win_stim,
            image=self.ctx.image_paths['standard_background'],
            size=(1920/1080, 1.0),
        )

    def _post_choice_timing(self, win):
        """
        Post-choice wait + fixation + fixation wait.  Called after _run_choice_loop().

        Must draw and flip the fixation cross.
        Returns the jitter value to record in the output CSV.
        Override in every subclass — timing differs between blocks.
        """
        raise NotImplementedError("Subclasses must implement _post_choice_timing()")

    def _show_feedback(self, win, correct, chosen_task_type, response_time, row):
        """
        Display post-response feedback.  Returns a dict of extra CSV fields.

        Default: ✓/X + FEEDBACK_SECS wait.  Override in TrainingBlock (reward logic).
        """
        draw_key_reminders()
        _show_dot_feedback(win, correct)
        win.flip()
        core.wait(FEEDBACK_SECS)
        return {}

    # ── Shared trial template ───────────────────────────────────────

    def run_single_trial(self, row, stage_trial_num):
        win = self.ctx.win_stim
        cfg = self.cfg
        win.color = general_utils.STIM_BACKGROUND_COLOR

        # 1. Choice screen
        background = self._get_background(row)
        left_ship, right_ship = _make_ships(win, cfg)
        if background:
            background.draw()
        left_ship.draw()
        right_ship.draw()
        if self._choice_reminders:
            self._choice_reminders()
        event.clearEvents()
        win.flip()
        self._mark(MARKERS['trial_onset'])      # trial-boundary: open
        self._mark(MARKERS['choice_options'])

        # 2. Choice loop (self._is_valid_choice filters keys; override in ForcedChoiceBlock)
        chosen_side, chosen_task_type, ship_response, choice_time = \
            self._run_choice_loop(left_ship, right_ship,
                                  reminders_fn=self._choice_reminders,
                                  extra_stim=background)
        self._mark(MARKERS['selection'])        # highlight drawn on the chosen ship

        # 3. Post-choice timing + fixation (block-specific timing preserved).
        # The 'fixation' marker is emitted inside _post_choice_timing at the
        # fixation flip itself, so it lands on fixation ONSET not offset.
        jitter = self._post_choice_timing(win)

        # 4. Dot-task + EYNA markers
        correct_answer = row['motion_correct_answer'] if chosen_task_type == 'motion' \
                         else row['color_correct_answer']
        dots1, dots2 = _make_dots_from_row(win, row)
        dot_bg = _make_dot_background(win)
        onset_time = win.flip()   # blank onset flip — timestamp for EYNA sync
        self._mark(MARKERS['stimulus'])
        def _draw():
            draw_key_reminders()
            dot_bg.draw()
            dots1.draw()
            dots2.draw()
        response, response_time = _response_loop(win, _draw, self.ctx.debug, correct_answer)
        correct = (response == correct_answer)
        self._mark(MARKERS['response'])
        _write_eyna(self.ctx, stage_trial_num, self._phase_label, chosen_task_type,
                    onset_time, response_time, response, correct)

        # 5. Feedback (block-specific; extra fields merged into result)
        extra_fields = self._show_feedback(win, correct, chosen_task_type, response_time, row)

        return {
            'participant_id':             cfg.participant_id,
            'trial_id':                   row['trial_id'],
            'group_id':                   row['group_id'],
            'task_phase':                 row.get('task_phase'),
            'task_selected':              chosen_task_type,
            'chosen_ship':                chosen_side,
            'ship_response':              ship_response,
            'choice_time':                choice_time,
            'count_color1':               row['count_color1'],
            'count_color2':               row['count_color2'],
            'color1':                     row['color1'],
            'color2':                     row['color2'],
            'direction1':                 row['direction1'],
            'direction2':                 row['direction2'],
            'coherence':                  row['coherence'],
            'congruence':                 row['congruency'],
            'motion_correct_answer':      row['motion_correct_answer'],
            'color_correct_answer':       row['color_correct_answer'],
            'dot_task_response':          response,
            'dot_task_correct':           correct,
            'dot_task_response_time':     response_time,
            'iteration_inhibition':       cfg.iteration,
            'left_task_type_inhibition':  cfg.left_task_type,
            'right_task_type_inhibition': cfg.right_task_type,
            'jitter':                     jitter,
            **extra_fields,
        }


# ------------------------------------------------------------------ #
# ForcedChoiceBlock                                                    #
# ------------------------------------------------------------------ #

class ForcedChoiceBlock(InhibitionTrialBlock):
    """
    Inhibition forced-choice phase.

    The participant must press the key that selects required_task.
    Pressing the wrong key is silently ignored until the correct key is pressed.

    Trial structure: choice screen → [highlight + jitter A] → fixation + jitter B → dots → feedback
    Note: jitter A and jitter B are independent random draws (see devlog for Jesse's review).
    """

    _phase_label   = 'forced_choice'
    _task_category = 'inhibition – forced'

    def __init__(self, ctx, required_task, inhibition_config):
        """
        Parameters
        ----------
        required_task : str — 'motion' or 'color'; the task the participant must select
        """
        super().__init__(ctx, inhibition_config)
        self.required_task = required_task

    def _is_valid_choice(self, key):
        """Only accept the key that maps to required_task."""
        return (key == 'f' and self.cfg.left_task_type  == self.required_task) or \
               (key == 'j' and self.cfg.right_task_type == self.required_task)

    def _run_choice_loop(self, left_stim, right_stim, reminders_fn, extra_stim=None):
        """Override so debug auto-respond picks the forced side, not always left."""
        if self.ctx.debug.enabled and self.ctx.debug.auto_keypress:
            core.wait(self.ctx.debug.auto_keypress_delay)
            cfg = self.cfg
            if cfg.left_task_type == self.required_task:
                logger.debug("Auto-respond forced choice: 'f' → left ('%s')", self.required_task)
                return 'left', cfg.left_task_type, 'f', 0.0
            else:
                logger.debug("Auto-respond forced choice: 'j' → right ('%s')", self.required_task)
                return 'right', cfg.right_task_type, 'j', 0.0
        return super()._run_choice_loop(left_stim, right_stim, reminders_fn, extra_stim)

    def _post_choice_timing(self, win):
        """
        Two independent random jitter waits (preserved from original).
        In normal mode: [jitter A post-highlight] + fixation + [jitter B].
        In debug mode:  no post-highlight wait (no highlight was drawn) + fixation + [jitter B].
        See temp_devlog/experimental_design_todos.md for Jesse's review question.
        """
        if not (self.ctx.debug.enabled and self.ctx.debug.auto_keypress):
            # Jitter A: post-highlight wait (random draw, value not stored/recorded)
            core.wait(random.uniform(FIXATION_JITTER_MIN, FIXATION_JITTER_MAX))
        _show_fixation(win, draw_key_reminders)
        self._mark(MARKERS['fixation'])
        # Jitter B: independent random draw, stored and recorded in CSV
        jitter = random.uniform(FIXATION_JITTER_MIN, FIXATION_JITTER_MAX)
        core.wait(jitter)
        return jitter


# ------------------------------------------------------------------ #
# FreeChoiceBlock                                                      #
# ------------------------------------------------------------------ #

class FreeChoiceBlock(InhibitionTrialBlock):
    """
    Inhibition free-choice phase.

    The participant freely selects either task.  After all trials,
    the median correct-response time is stored in ctx.median_response_time_baseline
    for use by TrainingBlock.

    Trial structure: choice screen → [FEEDBACK_SECS post-highlight] → fixation + jitter
                     → dots → feedback
    Note: post-highlight uses fixed FEEDBACK_SECS (not jitter), not a random jitter.
    """

    _task_category = 'inhibition – free choice'

    def __init__(self, ctx, inhibition_config, phase_type):
        """
        Parameters
        ----------
        phase_type : str — 'baseline' or 'test'; used as the EYNA phase label
        """
        super().__init__(ctx, inhibition_config)
        self._phase_label = phase_type

    def run(self, csv_path, output_name, step_label=None):
        """Run all trials, compute median correct RT, persist it to session_state.json."""
        results = super().run(csv_path, output_name, step_label=step_label)
        self.ctx.median_response_time_baseline = calculate_median_correct_response_time(results)
        if self.ctx.median_response_time_baseline is not None:
            logger.info("Median RT baseline (phase=%s): %.3f s",
                        self._phase_label, self.ctx.median_response_time_baseline)
            self._write_session_state(
                median_response_time_baseline=self.ctx.median_response_time_baseline)
        else:
            logger.warning("No correct trials in phase=%s — median RT is None",
                           self._phase_label)
        return results

    def _post_choice_timing(self, win):
        """
        Fixed FEEDBACK_SECS post-highlight wait (not jitter), then fixation + jitter.
        In debug mode: no post-highlight wait; fixation uses FIXATION_JITTER_MIN.
        See devlog for Jesse's review question on why this differs from other blocks.
        """
        if self.ctx.debug.enabled and self.ctx.debug.auto_keypress:
            jitter = FIXATION_JITTER_MIN
        else:
            core.wait(FEEDBACK_SECS)   # post-highlight: fixed duration (not jitter)
            jitter = random.uniform(FIXATION_JITTER_MIN, FIXATION_JITTER_MAX)
        _show_fixation(win, draw_key_reminders)
        core.wait(jitter)
        return jitter

# ------------------------------------------------------------------ #
# TrainingBlock                                                        #
# ------------------------------------------------------------------ #

class TrainingBlock(InhibitionTrialBlock):
    """
    Reward training phase.

    Group 1: reward based on response time vs. median baseline.
    Group 2: reward based on which task was selected (color = high reward).

    Reads ctx.median_response_time_baseline (set by FreeChoiceBlock).
    Accumulates total_reward_earned across all trials in the block.

    Key differences from other inhibition blocks:
    - Background image shown (reward aliens or standard) — set by _get_background()
    - Key reminders NOT drawn during choice phase (_choice_reminders = None)
    - Single jitter value used twice: once post-highlight, once at fixation
    - Reward logic in _show_feedback() — unchanged from original; see devlog for review
    """

    _phase_label      = 'training'
    _task_category    = 'inhibition – rewarded'
    _choice_reminders = None   # Training does not show key reminders during the choice phase
                               # (see temp_devlog/experimental_design_todos.md for Jesse's question)

    def __init__(self, ctx, inhibition_config, image_paths):
        super().__init__(ctx, inhibition_config)
        self.image_paths         = image_paths
        self.total_reward_earned = 0.0

    def run(self, csv_path, output_name, step_label=None):
        """Ensure baseline RT is in memory, then run training trials."""
        self._ensure_baseline_rt()
        return super().run(csv_path, output_name, step_label=step_label)

    def _ensure_baseline_rt(self):
        """
        Guarantee ctx.median_response_time_baseline is set before training runs.

        Normal flow (10A3 ran this session):
            FreeChoiceBlock already set the value in memory — this is a no-op.

        Crash-recovery flow (session resumed after 10A3 completed):
            ctx.median_response_time_baseline is None, but FreeChoiceBlock wrote
            the computed value to session_state.json — read it from there.

        If session_state.json is missing or has no entry:
            - Log a visible ERROR.
            - In debug mode: use DEBUG_BASELINE_RT_FALLBACK so training can run.
            - In real mode: leave as None (Group 1 rewards will all be low).
        """
        if self.ctx.median_response_time_baseline is not None:
            return  # Normal flow

        state = self._read_session_state()
        value = state.get('median_response_time_baseline')
        if value is not None:
            self.ctx.median_response_time_baseline = float(value)
            logger.warning("RECOVERY: loaded median RT %.3f s from session_state.json",
                           self.ctx.median_response_time_baseline)
            return

        # Still None — no state file or no entry in it
        if self.ctx.debug.enabled:
            logger.warning("DEBUG: median RT not found — using fallback %.2f s",
                           DEBUG_BASELINE_RT_FALLBACK)
            self.ctx.median_response_time_baseline = DEBUG_BASELINE_RT_FALLBACK
        else:
            logger.error(
                "MISSING DATA: median_response_time_baseline not found in memory "
                "or session_state.json.  Group 1 reward logic will treat all "
                "correct trials as slow (low reward).  "
                "Consider re-running step 10A3 (baseline free choice)."
            )

    def _get_background(self, row):
        """Return a full-screen ImageStim: reward aliens if rewarded, standard background if not."""
        key = 'reward_aliens' if row['rewarded_trial'].lower() == 'yes' \
              else 'standard_background'
        return visual.ImageStim(self.ctx.win_stim, image=self.image_paths[key],
                                size=(1920/1080, 1.0))

    def _post_choice_timing(self, win):
        """
        Single jitter value used twice: first after the highlight, then at fixation.
        In debug mode: no post-highlight wait; fixation uses FIXATION_JITTER_MIN.
        _show_fixation() resets win.color to STIM_BACKGROUND_COLOR (mid-blue, rgb255).
        See devlog for Jesse's review question on the double-jitter design.
        """
        if self.ctx.debug.enabled and self.ctx.debug.auto_keypress:
            jitter = FIXATION_JITTER_MIN
        else:
            jitter = random.uniform(FIXATION_JITTER_MIN, FIXATION_JITTER_MAX)
            core.wait(jitter)   # post-highlight wait (first use of jitter)
        _show_fixation(win)     # no reminders; sets win.color (bug fix vs original)
        core.wait(jitter)       # fixation wait (same jitter value, second use)
        return jitter

    def _show_feedback(self, win, correct, chosen_task_type, response_time, row):
        """
        Reward calculation and display.

        Logic is UNCHANGED from the original — see
        temp_devlog/experimental_design_todos.md for Jesse's review questions
        before any changes are made here.
        """
        is_rewarded        = row['rewarded_trial'].lower() == 'yes'
        high_reward_image  = row['high_reward_image']
        low_reward_image   = row['low_reward_image']
        high_reward_amount = float(row['high_reward_amount'])
        low_reward_amount  = float(row['low_reward_amount'])

        reward_amount = 0
        if is_rewarded:
            if correct:
                group_id = self.ctx.group_id
                if group_id == 1:
                    logger.debug("Group 1 reward rule: performance (RT vs baseline)")
                    median_rt = self.ctx.median_response_time_baseline
                    if median_rt is not None and response_time < median_rt:
                        reward_image_displayed = high_reward_image
                        reward_amount = round(high_reward_amount)
                    else:
                        reward_image_displayed = low_reward_image
                        reward_amount = round(low_reward_amount)
                else:
                    logger.debug("Group 2 reward rule: task selection (color = high)")
                    if chosen_task_type == 'color':
                        reward_image_displayed = high_reward_image
                        reward_amount = round(high_reward_amount)
                    else:
                        reward_image_displayed = low_reward_image
                        reward_amount = round(low_reward_amount)
            else:
                reward_image_displayed = self.image_paths['incorrect']
                reward_amount = 0
            self.total_reward_earned += reward_amount
        else:
            reward_image_displayed = self.image_paths['standard_background']

        self.total_reward_earned = round(self.total_reward_earned)

        reward_img = visual.ImageStim(win, image=reward_image_displayed, size=(1920/1080, 1.0))
        if is_rewarded:
            reward_text = visual.TextStim(
                win,
                text=f"You've earned {self.total_reward_earned} treasure so far!",
                color=[1, 1, 1], height=60/1080, pos=(0, -400/1080), wrapWidth=700/1080,
            )
        else:
            reward_text = visual.TextStim(win, text='', color=[1, 1, 1], height=45/1080, pos=(0, -300/1080))

        reward_img.draw()
        reward_text.draw()
        win.flip()
        self._mark(MARKERS['reward'])
        core.wait(REWARD_DISPLAY_SECS)
        return {
            'reward_amount':       reward_amount,
            'total_reward_earned': self.total_reward_earned,
        }


# ------------------------------------------------------------------ #
# SwitchPracticeBlock                                                  #
# ------------------------------------------------------------------ #

class SwitchPracticeBlock(TrialBlock):
    """
    One pass of switch-task practice trials.

    Call run_until_passed(csv_path, output_name) to repeat the block
    until MIN_CORRECT_TO_PASS trials are answered correctly.

    Supports both rule types: 'color' (respond to colour) and 'shape'
    (respond to shape).  The trial CSV's rule_type column selects which
    stimulus and correct-answer columns to use.
    """

    _task_category = 'switch – practice'

    def __init__(self, ctx, switch_config):
        super().__init__(ctx)
        self.switch_config = switch_config
        self._num_correct  = 0

    def run(self, csv_path, output_name, step_label=None):
        """Reset running-correct counter, then run."""
        self._num_correct = 0
        return super().run(csv_path, output_name, step_label=step_label)

    def run_single_trial(self, row, stage_trial_num):
        win = self.ctx.win_stim
        cfg = self.switch_config
        win.color = general_utils.STIM_BACKGROUND_COLOR

        if row['rule_type'] == 'color':
            trial_stim    = visual.ImageStim(win, image=row['color_stim'], pos=(0, 0), size=SWITCH_ITEM_SIZE)
            correct_answer = row['color_answer']
        else:
            trial_stim    = visual.ImageStim(win, image=row['shape_stim'], pos=(0, 0), size=SWITCH_ITEM_SIZE)
            correct_answer = row['shape_answer']

        # Fixation + key reminders — '+' commented out; verify_check already shows cross_target.png
        # visual.TextStim(win, text='+', color=[1, 1, 1], height=75, pos=(0, 0)).draw()
        draw_key_reminders_switch()
        win.flip()
        self._mark(MARKERS['trial_onset'])   # trial-boundary: open
        self._mark(MARKERS['fixation'])
        jitter = random.uniform(FIXATION_JITTER_MIN, FIXATION_JITTER_MAX)
        core.wait(jitter)

        # Response loop
        onset_time = win.flip()   # blank onset flip — timestamp for EYNA sync
        self._mark(MARKERS['stimulus'])

        def _draw():
            draw_key_reminders_switch()
            trial_stim.draw()
        response, response_time = _response_loop(win, _draw, self.ctx.debug, correct_answer)
        correct = (response == correct_answer)

        self._mark(MARKERS['response'])
        _write_eyna(self.ctx, stage_trial_num, 'switch_practice', row['rule_type'],
                    onset_time, response_time, response, correct)

        if correct:
            self._num_correct += 1

        # Feedback
        visual.TextStim(
            win, text='✓' if correct else 'X',
            color='green' if correct else 'red', pos=(0, 0), height=200/1080,
        ).draw()
        draw_key_reminders_switch()
        win.flip()
        self._mark(MARKERS['feedback'])
        core.wait(FEEDBACK_SECS)

        return {
            'participant_id':  cfg.participant_id,
            'group_id':        row['group_id'],
            'jitter':          jitter,
            'rule_type':       row['rule_type'],
            'trial_id':        row['trial_id'],
            'shape':           row['shape'],
            'color':           row['color'],
            'color_answer':    row['color_answer'],
            'shape_answer':    row['shape_answer'],
            'response':        response,
            'correct':         correct,
            'response_time':   response_time,
            'total_correct':   self._num_correct,
            'iteration_switch': cfg.iteration,
        }


# ------------------------------------------------------------------ #
# SwitchTrialBlock — base class for choice-based switch phases        #
# ------------------------------------------------------------------ #

class SwitchTrialBlock(TrialBlock):
    """
    Base class for AutoSwitchBlock and FreeSwitchBlock.

    SwitchPracticeBlock is NOT a subclass — task type comes from the CSV.

    Subclasses implement _pick_task() to handle pre-stimulus display and
    task selection, and _build_result() to build the output CSV row.

    Class attributes
    ----------------
    _phase_label : str  — written to the EYNA timing CSV
    _box_size    : (w, h) — highlight Rect dimensions (pixels)
    _left_pos    : (x, y) — task positions (from display_utils)
    _right_pos   : (x, y)
    """

    _phase_label = None
    _box_size    = (315/1080, 315/1080)
    _left_pos    = SWITCH_SHIP_LEFT_POS
    _right_pos   = SWITCH_SHIP_RIGHT_POS

    def __init__(self, ctx, switch_config):
        super().__init__(ctx)
        self.cfg = switch_config   # self.cfg required by TrialBlock._run_choice_loop

    # ── Shared helpers ──────────────────────────────────────────────

    def _build_base_result(self, cfg, row, response, correct, response_time, jitter):
        """Fields common to AutoSwitchBlock and FreeSwitchBlock output rows."""
        return {
            'participant_id':         cfg.participant_id,
            'group_id':               row['group_id'],
            'trial_id':               row['trial_id'],
            'high_rule':              row['high_rule'],
            'low_rule':               row['low_rule'],
            'high_switch':            row['high_switch'],
            'low_switch':             row['low_switch'],
            'high_stim':              row['high_stim'],
            'low_stim':               row['low_stim'],
            'high_correct_dimension': row['high_correct_dimension'],
            'low_correct_dimension':  row['low_correct_dimension'],
            'color':                  row['color'],
            'shape':                  row['shape'],
            'response':               response,
            'correct':                correct,
            'response_time':          response_time,
            'jitter':                 jitter,
            'iteration_switch':       cfg.iteration,
            'left_task_type_switch':  cfg.left_task_type,
            'right_task_type_switch': cfg.right_task_type,
        }

    # ── Subclass hooks ──────────────────────────────────────────────

    def _pick_task(self, win, left_task, right_task):
        """
        Drive the pre-stimulus display and return the selected task.

        Returns (chosen_task_type, chosen_task_pos, ship_response, choice_time, jitter).
        ship_response and choice_time are None for AutoSwitchBlock (auto-selected).
        """
        raise NotImplementedError("Subclasses must implement _pick_task()")

    def _build_result(self, cfg, row, chosen_task_type, ship_response, choice_time,
                      jitter, response, correct, response_time):
        """Build the output dict.  Override for block-specific fields."""
        raise NotImplementedError("Subclasses must implement _build_result()")

    # ── Shared trial template ───────────────────────────────────────

    def run_single_trial(self, row, stage_trial_num):
        win = self.ctx.win_stim
        cfg = self.cfg
        win.color = general_utils.STIM_BACKGROUND_COLOR

        left_task  = visual.ImageStim(win, image=cfg.left_image_cue,
                                      pos=SWITCH_SHIP_LEFT_POS, size=SWITCH_ITEM_SIZE)
        right_task = visual.ImageStim(win, image=cfg.right_image_cue,
                                      pos=SWITCH_SHIP_RIGHT_POS, size=SWITCH_ITEM_SIZE)

        # Pre-stimulus display + task selection (block-specific).
        # trial_onset is marked here, just before _pick_task's first flip
        # (mark-then-flip); choice_options / selection are marked inside
        # _pick_task at their own flips.
        self._mark(MARKERS['trial_onset'])   # trial-boundary: open
        chosen_task_type, chosen_task_pos, ship_response, choice_time, jitter = \
            self._pick_task(win, left_task, right_task)

        # Stimulus and correct answer
        if chosen_task_type == 'high_demand':
            correct_answer = row['high_correct']
            trial_stim = visual.ImageStim(win, image=row['high_stim'],
                                          pos=chosen_task_pos, size=SWITCH_ITEM_SIZE)
        else:
            correct_answer = row['low_correct']
            trial_stim = visual.ImageStim(win, image=row['low_stim'],
                                          pos=chosen_task_pos, size=SWITCH_ITEM_SIZE)

        # Response + EYNA markers
        onset_time = win.flip()   # blank onset flip — timestamp for EYNA sync
        self._mark(MARKERS['stimulus'])
        def _draw():
            draw_key_reminders_switch()
            trial_stim.draw()
        response, response_time = _response_loop(win, _draw, self.ctx.debug, correct_answer)
        correct = (response == correct_answer)
        self._mark(MARKERS['response'])
        _write_eyna(self.ctx, stage_trial_num, self._phase_label, chosen_task_type,
                    onset_time, response_time, response, correct)

        # Feedback at chosen task position
        visual.TextStim(win, text='✓' if correct else 'X',
                        color='green' if correct else 'red',
                        pos=chosen_task_pos, height=200/1080).draw()
        draw_key_reminders_switch()
        win.flip()
        self._mark(MARKERS['feedback'])
        core.wait(FEEDBACK_SECS)

        return self._build_result(cfg, row, chosen_task_type, ship_response, choice_time,
                                  jitter, response, correct, response_time)


# ------------------------------------------------------------------ #
# AutoSwitchBlock                                                      #
# ------------------------------------------------------------------ #

class AutoSwitchBlock(SwitchTrialBlock):
    """
    Switch-task familiarization phase.

    The experiment automatically selects required_task on each trial;
    the participant only responds to the shown stimulus.

    Trial structure: fixation + task icons → [jitter] → auto-selection highlight
                     → [same jitter] → stimulus → response → feedback.
    Note: same jitter value used twice (preserved from original; see devlog).
    """

    _phase_label   = 'auto_switch'
    _task_category = 'switch – auto'

    def __init__(self, ctx, block, forced_order, required_task, switch_config):
        """
        Parameters
        ----------
        block         : str — 'block1' or 'block2'; recorded in output
        forced_order  : int — 1 or 2; recorded in output
        required_task : str — 'high_demand' or 'low_demand'
        """
        super().__init__(ctx, switch_config)
        self.block         = block
        self.forced_order  = forced_order
        self.required_task = required_task

    def _pick_task(self, win, left_task, right_task):
        cfg = self.cfg

        # Fixation + task icons + first jitter wait
        visual.TextStim(win, text='+', color=[1, 1, 1], height=75/1080, pos=(0, 0)).draw()
        left_task.draw()
        right_task.draw()
        draw_key_reminders_switch()
        win.flip()
        self._mark(MARKERS['choice_options'])   # both task icons shown (auto-selected next)
        jitter = random.uniform(FIXATION_JITTER_MIN, FIXATION_JITTER_MAX)
        core.wait(jitter)

        # Auto-select required task
        if cfg.left_task_type == self.required_task:
            chosen_type, chosen_pos, chosen_stim = cfg.left_task_type, SWITCH_SHIP_LEFT_POS, left_task
        else:
            chosen_type, chosen_pos, chosen_stim = cfg.right_task_type, SWITCH_SHIP_RIGHT_POS, right_task

        # Selection highlight + second wait (same jitter — see devlog)
        highlight = visual.Rect(win, width=315/1080, height=315/1080,
                                lineColor=[1, 1, 1], fillColor=None, lineWidth=8, pos=chosen_pos)
        chosen_stim.draw()
        draw_key_reminders_switch()
        highlight.draw()
        win.flip()
        self._mark(MARKERS['selection'])   # auto-selection highlight shown
        core.wait(jitter)   # second wait — same jitter duration (preserved; see devlog)

        return chosen_type, chosen_pos, None, None, jitter

    def _build_result(self, cfg, row, chosen_task_type, ship_response, choice_time,
                      jitter, response, correct, response_time):
        return {
            **self._build_base_result(cfg, row, response, correct, response_time, jitter),
            'required_task':       self.required_task,
            'ship_response':       None,   # auto-selected; no participant keypress
            'choice_time':         None,
            'familiarization_set': row['familiarization_set'],
            'left_image_cue':      cfg.left_image_cue,
            'right_image_cue':     cfg.right_image_cue,
            'block':               self.block,
        }


# ------------------------------------------------------------------ #
# FreeSwitchBlock                                                    #
# ------------------------------------------------------------------ #

class FreeSwitchBlock(SwitchTrialBlock):
    """
    Switch-task free-choice phase.

    The participant selects either task by pressing 'f' (left) or 'j' (right),
    then responds to the chosen stimulus.

    Trial structure: fixation + task icons → choice + highlight + [jitter]
                     → stimulus → response → feedback.
    """

    _task_category = 'switch – free choice'

    def __init__(self, ctx, switch_config, phase_type):
        """
        Parameters
        ----------
        phase_type : str — e.g. 'test'; appended with '_switch' for the EYNA label
        """
        super().__init__(ctx, switch_config)
        self._phase_label = phase_type + '_switch'

    def _pick_task(self, win, left_task, right_task):
        cfg = self.cfg

        # Fixation + task icons shown before the choice
        visual.TextStim(win, text='+', color=[1, 1, 1], height=75/1080, pos=(0, 0)).draw()
        left_task.draw()
        right_task.draw()
        draw_key_reminders_switch()
        event.clearEvents()
        win.flip()
        self._mark(MARKERS['choice_options'])   # task icons shown, awaiting choice

        # Choice loop (uses self._run_choice_loop from TrialBlock)
        chosen_side, chosen_task_type, ship_response, choice_time = \
            self._run_choice_loop(left_task, right_task,
                                  reminders_fn=draw_key_reminders_switch)
        self._mark(MARKERS['selection'])   # highlight drawn on the chosen task

        chosen_task_pos = SWITCH_SHIP_LEFT_POS if chosen_side == 'left' else SWITCH_SHIP_RIGHT_POS

        # Post-choice jitter wait
        if self.ctx.debug.enabled and self.ctx.debug.auto_keypress:
            jitter = FIXATION_JITTER_MIN   # no wait in debug mode (no highlight was drawn)
        else:
            jitter = random.uniform(FIXATION_JITTER_MIN, FIXATION_JITTER_MAX)
            core.wait(jitter)

        return chosen_task_type, chosen_task_pos, ship_response, choice_time, jitter

    def _build_result(self, cfg, row, chosen_task_type, ship_response, choice_time,
                      jitter, response, correct, response_time):
        return {
            **self._build_base_result(cfg, row, response, correct, response_time, jitter),
            'task_phase':       row.get('task_phase'),
            'ship_response':    ship_response,
            'choice_time':      choice_time,
            'chosen_task_type': chosen_task_type,
        }
