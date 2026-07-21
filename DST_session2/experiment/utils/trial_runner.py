"""
Trial Runner
============

TrialBlock is the base class for all trial phases in the DST experiment.

Each trial phase (practice inhibition, baseline, training, switch practice, …)
is a subclass that implements exactly one method: `run_single_trial()`.
Everything else — loading the CSV, opening the output file, writing rows,
updating the absolute trial counter, flushing on crash — is handled here once.

Usage
-----
    class MyBlock(TrialBlock):
        def run_single_trial(self, row, stage_trial_num):
            # row  — dict from one CSV row (keys = column names)
            # stage_trial_num — 1-based counter that resets each block
            # Return a dict of everything to save to the output CSV
            return {'participant_id': ..., 'response': ..., ...}

    block = MyBlock(ctx)
    results = block.run('stimuli/list/group1/my_trials.csv', 'my_block')
    # results is a list of dicts — one per trial

Practice blocks that must repeat until a pass threshold is met should
use `run_until_passed()` instead of `run()`.
"""

import csv
import json
import logging
from pathlib import Path
from . import general_utils

logger = logging.getLogger(__name__)

# ── Practice pass constants ────────────────────────────────────────────── #
MIN_CORRECT_TO_PASS      = 4    # minimum correct trials to exit practice loop
PRACTICE_RETRY_WAIT_SECS = 2.0  # pause between practice attempts (seconds)

# ── Verify-check retry cap ─────────────────────────────────────────────── #
# Maximum number of consecutive verify-check failures before giving up and
# proceeding without ET verification for that trial.  Without this cap,
# a FrameProcessor-None error (EYNA recalibration bug) causes an infinite loop:
# verify_check.run() catches its own exception internally, returns False, and
# our loop retries forever.  After MAX_VERIFY_RETRIES the trial runs without
# ET gaze verification; behavioral data is unaffected.
MAX_VERIFY_RETRIES = 3


class TrialBlock:
    """
    Base class for all trial blocks.

    Subclasses only need to implement `run_single_trial()`.

    Subclasses that have a choice phase should also set the following class
    attributes so that `_run_choice_loop` knows the screen geometry:

        _box_size  = (width, height)   # highlight Rect dimensions
        _left_pos  = (x, y)            # screen position of the left stimulus
        _right_pos = (x, y)            # screen position of the right stimulus
    """

    # Overridden by InhibitionTrialBlock and SwitchTrialBlock
    _box_size      = None
    _left_pos      = None
    _right_pos     = None
    _task_category = ''     # Overridden by each concrete subclass

    def __init__(self, ctx):
        """
        Parameters
        ----------
        ctx : ExperimentContext
            Shared experiment state (windows, eyetracker, output dirs, debug config).
        """
        self.ctx = ctx

    # ------------------------------------------------------------------ #
    # Public interface                                                     #
    # ------------------------------------------------------------------ #

    def run(self, csv_path, output_name, step_label=None):
        """
        Run all trials from `csv_path` and write results to a CSV in
        `ctx.behavioral_dir`.

        Parameters
        ----------
        csv_path    : str or Path — path to the input trial CSV
        output_name : str — used to build the output filename:
                      ``{output_name}_{subject_id}_{date}.csv``
        step_label  : str or None — experimenter-visible step identifier shown
                      on win_gui (e.g. '10A1 - motion practice').  Defaults to
                      output_name if not provided.

        Returns
        -------
        list of dict — one entry per trial (same dicts returned by run_single_trial)
        """
        self._step_label = step_label or output_name
        trials = self._load_csv(csv_path)
        results = []
        logger.info("Starting block '%s' (%d trials)", output_name, len(trials))

        output = self._open_output(output_name)
        # Write step_label (e.g. "10A3 - baseline free choice") not output_name
        # (e.g. "baseline") so that should_run() comparisons work correctly on
        # resume. step_label parses as (10, 'a', 3, ...) which is comparable to
        # the step IDs passed to should_run() like "10a3" → (10, 'a', 3).
        # NOTE: if a crash happens mid-block, current_step will be set but
        # last_completed_step will not — the resume dialog shows this difference.
        self._write_session_state(current_step=self._step_label)
        try:
            for stage_trial_num, row in enumerate(trials, 1):
                self.ctx.absolute_trial_num += 1
                self._update_gui_status(output_name, stage_trial_num, len(trials))
                self._run_verify_check()
                if self.ctx.eyetracker:
                    self.ctx.eyetracker.update_current_trial(self.ctx.absolute_trial_num)
                result = self.run_single_trial(row, stage_trial_num)
                self._write_row(output, result, write_header=(stage_trial_num == 1))
                results.append(result)
                if self.ctx.eyetracker:
                    self.ctx.eyetracker.add_marker(stage_trial_num, marker_code=2)  # end of trial
            if self.ctx.eyetracker:
                self.ctx.eyetracker.add_marker(len(trials), marker_code=3)  # end of block
        finally:
            output.close()

        self._write_session_state(last_completed_step=self._step_label)
        logger.info("Block '%s' complete — %d trials", output_name, len(results))
        return results

    def run_until_passed(self, csv_path, output_name, correct_key='correct', step_label=None):
        """
        Repeat `run()` until the participant gets at least MIN_CORRECT_TO_PASS
        trials correct in a single pass.

        Between failed attempts a brief retry message is shown.

        Parameters
        ----------
        csv_path     : str or Path — passed through to run()
        output_name  : str — passed through to run(); each attempt appends to the
                       same file (header written on the first row of each attempt)
        correct_key  : str — name of the boolean field in the result dict that
                       indicates a correct response (default: 'correct')
        step_label   : str or None — passed through to run()

        Returns
        -------
        list of dict — results from the final (passing) attempt only
        """
        from psychopy import core, visual

        attempt = 0
        while True:
            attempt += 1
            logger.info("Practice attempt %d (need %d correct)", attempt, MIN_CORRECT_TO_PASS)
            results = self.run(csv_path, output_name, step_label=step_label)
            num_correct = sum(1 for r in results if r.get(correct_key))
            logger.info("Attempt %d: %d / %d correct", attempt, num_correct, len(results))

            if num_correct >= MIN_CORRECT_TO_PASS:
                break

            retry_msg = visual.TextStim(
                self.ctx.win_stim,
                text=(
                    "Let's try that again!\n\n"
                    "You need to get most of the missions right to move on."
                ),
                color='white', height=32/1080, wrapWidth=700/1080,
            )
            retry_msg.draw()
            self.ctx.win_stim.flip()
            core.wait(PRACTICE_RETRY_WAIT_SECS)

        return results

    def run_single_trial(self, row, stage_trial_num):
        """
        Run one trial.  Must be implemented by every subclass.

        Parameters
        ----------
        row             : dict — one row from the trial CSV
        stage_trial_num : int  — 1-based index within this block (resets each block)

        Returns
        -------
        dict — all data to save for this trial (keys become CSV column names)
        """
        raise NotImplementedError("Subclass must implement run_single_trial()")

    # ------------------------------------------------------------------ #
    # Choice-phase helpers (used by inhibition and switch subclasses)     #
    # ------------------------------------------------------------------ #

    def _is_valid_choice(self, key):
        """
        Return True if `key` is an acceptable task choice.

        Default: any 'f' or 'j' keypress is valid.
        Override in subclasses that restrict choice (e.g. ForcedChoiceBlock).
        """
        return key in ('f', 'j')

    def _run_choice_loop(self, left_stim, right_stim, reminders_fn, extra_stim=None):
        """
        Wait for a valid task-choice keypress (f = left, j = right).

        Reads screen geometry from class attributes set by the subclass:
            self._box_size   — (width, height) of the selection-highlight Rect
            self._left_pos   — screen position of the left stimulus
            self._right_pos  — screen position of the right stimulus

        Uses self._is_valid_choice(key) to filter keypresses — override in
        subclasses to restrict which side is selectable.

        Uses self.cfg.left_task_type / right_task_type to build the return value.

        Parameters
        ----------
        left_stim, right_stim : PsychoPy stimuli shown on the choice screen
        reminders_fn          : callable drawn after the highlight, or None
        extra_stim            : optional stimulus drawn first in the highlight
                                redraw (e.g. TrainingBlock background image)

        Returns
        -------
        (chosen_side, chosen_task_type, ship_response, choice_time)
            chosen_side      — 'left' or 'right'
            chosen_task_type — cfg.left_task_type or cfg.right_task_type
            ship_response    — raw key pressed ('f' or 'j')
            choice_time      — seconds from clearEvents() to keypress

        Does NOT wait after the highlight is drawn — caller owns post-choice timing.
        """
        from psychopy import core, event, visual

        win = self.ctx.win_stim
        cfg = self.cfg

        if self.ctx.debug.enabled and self.ctx.debug.auto_keypress:
            core.wait(self.ctx.debug.auto_keypress_delay)
            logger.debug("Auto-respond choice: 'f' → left ('%s')", cfg.left_task_type)
            return 'left', cfg.left_task_type, 'f', 0.0

        event.clearEvents()
        chosen_side = chosen_task_type = ship_response = choice_time = None
        choice_clock = core.Clock()

        while chosen_task_type is None:
            keys = event.getKeys(keyList=['f', 'j', 'escape'], timeStamped=choice_clock)
            if keys:
                key, t = keys[0]
                if key == 'escape':
                    win.close()
                    core.quit()
                elif self._is_valid_choice(key):
                    ship_response    = key
                    chosen_side      = 'left'              if key == 'f' else 'right'
                    chosen_task_type = cfg.left_task_type  if key == 'f' else cfg.right_task_type
                    choice_time      = t
                    pos              = self._left_pos      if key == 'f' else self._right_pos

                    bw, bh = self._box_size
                    highlight = visual.Rect(win, width=bw, height=bh,
                                            lineColor=[1, 1, 1], fillColor=None,
                                            lineWidth=8, pos=pos)
                    if extra_stim:
                        extra_stim.draw()
                    (left_stim if chosen_side == 'left' else right_stim).draw()
                    if reminders_fn:
                        reminders_fn()
                    highlight.draw()
                    win.flip()

        return chosen_side, chosen_task_type, ship_response, choice_time

    # ------------------------------------------------------------------ #
    # Private helpers                                                      #
    # ------------------------------------------------------------------ #

    def _run_verify_check(self):
        """
        Run the pre-trial gaze verify-check before each trial.

        Does nothing if no verify_check is configured (ctx.verify_check is None).

        Two-level retry structure (matches RoSE Pilot design):
          - Inner: verify_check.run() attempts up to 3 gaze checks internally.
          - If all 3 fail, EYNA recalibrates internally and returns False.
          - Outer: this loop retries the full 3-check sequence after recalibration.

        In behavioral mode (eye_tracking_enabled=False):
          - verify_check.run() always returns True immediately.
          - The else branch below is a safety net that should never be reached.

        # TODO: verify_check.run() receives absolute_trial_num. Confirm with Jesse /
        #       EYNA team whether the trial number passed here is used for logging
        #       only (abs is fine) or for data alignment (may need stage num instead).
        #       Related to the abs/stage misalignment issue tracked in WORKING_NOTES.
        """
        if self.ctx.verify_check is None:
            return

        # EYNA's calibrate.py sets win.color = (10, 10, 10) internally and does not
        # restore it. Reset to mid-blue before the calibration target so the dark
        # cross_target.png is visible, then reset again after verify completes so
        # subsequent trial code starts from a known-good background.
        et = self.ctx.eyetracker
        if et and et.eye_tracking_enabled:
            self.ctx.win_stim.color = general_utils.STIM_BACKGROUND_COLOR
            self.ctx.win_stim.flip()

        retries = 0
        while True:
            # If EYNA disabled eye tracking internally (e.g. camera closed during
            # recalibration and FrameProcessor was not re-initialized), bail out
            # cleanly rather than looping forever on a broken verify_check.
            if et and not et.eye_tracking_enabled:
                logger.warning(
                    "Eye tracking disabled mid-session (trial %d) — "
                    "skipping verify check for this trial",
                    self.ctx.absolute_trial_num,
                )
                break

            try:
                # self._update_gui_verify_status("Checking gaze...")
                if self.ctx.verify_check.run(self.ctx.absolute_trial_num):
                    break  # Passed — proceed to trial

                # run() returned False: EYNA did 3 checks, all failed, recalibrated
                # internally.  Increment retry counter and bail if we hit the cap.
                # NOTE: EYNA catches its own FrameProcessor-None errors internally
                # and returns False rather than raising — so the except block below
                # is NOT reached in that failure mode.  The retry cap here is the
                # only guard against an infinite loop.
                retries += 1
                if retries >= MAX_VERIFY_RETRIES:
                    logger.error(
                        "Verify-check failed %d consecutive time(s) on trial %d "
                        "(likely EYNA FrameProcessor not re-initialized after "
                        "recalibration) — disabling verify-check for the rest of "
                        "this session. Behavioral data unaffected.",
                        retries, self.ctx.absolute_trial_num,
                    )
                    self.ctx.verify_check = None   # skip cleanly for all remaining trials
                    break

                if et and et.eye_tracking_enabled:
                    logger.debug(
                        "Verify-check failed — recalibrated, retrying (%d/%d)",
                        retries, MAX_VERIFY_RETRIES,
                    )
                    self._update_gui_verify_status(
                        "RECALIBRATION TRIGGERED\nRetrying gaze check...", error=True
                    )
                    # (loop continues — retries the 3-check sequence after recalibration)
                else:
                    break  # Safety net: behavioral mode should never reach here

            except Exception as e:
                logger.warning("Verify-check error on trial %d: %s — proceeding",
                               self.ctx.absolute_trial_num, e)
                break

        # Restore background after EYNA (calibrate.py leaves win.color near-black).
        if et and et.eye_tracking_enabled:
            self.ctx.win_stim.color = general_utils.STIM_BACKGROUND_COLOR

    def _update_gui_status(self, block_name, stage_trial_num, total_trials):
        """Update win_gui with current block / trial status between trials."""
        from psychopy import visual
        win = self.ctx.win_gui
        if win is None:
            return
        step  = getattr(self, '_step_label', block_name)
        cat   = self._task_category or block_name
        status = (
            f"Step:  {step}\n"
            f"Task:  {cat}\n"
            f"Trial: {stage_trial_num} / {total_trials}\n"
            f"Abs:   {self.ctx.absolute_trial_num}"
        )
        if self.ctx.debug.enabled:
            status += "\n\n[ DEBUG MODE ]"
        win.color = general_utils.GUI_BACKGROUND_COLOR
        visual.TextStim(win, text=status, color='white', height=28/1080, pos=(0, 50/1080),
                        wrapWidth=900/1080, alignText='center').draw()
        win.flip()
        logger.debug("GUI status: %s (%s) trial %d/%d abs %d",
                     step, cat, stage_trial_num, total_trials, self.ctx.absolute_trial_num)

    def _update_gui_verify_status(self, message, error=False):
        """Show a verify-check status message on win_gui so the experimenter knows what's happening."""
        from psychopy import visual
        win = self.ctx.win_gui
        if win is None:
            return
        color = [1, -1, -1] if error else 'white'   # red for recalibration, white otherwise
        win.color = general_utils.GUI_BACKGROUND_COLOR
        visual.TextStim(win, text=message, color=color, height=32/1080, pos=(0, 0),
                        wrapWidth=900/1080, alignText='center').draw()
        win.flip()

    def _load_csv(self, path):
        """Return all rows of the CSV at `path` as a list of dicts."""
        with open(path, newline='') as f:
            rows = list(csv.DictReader(f))
        return [self._normalize_paths(row) for row in rows]

    def _normalize_paths(self, row):
        """Prefix bare 'images/' paths with 'stimuli/' so CSVs written before
        the stimuli/ reorganisation still work without manual edits."""
        return {
            k: ('stimuli/' + v if isinstance(v, str) and v.startswith('images/') else v)
            for k, v in row.items()
        }

    def _open_output(self, name):
        """Open (create) the output CSV file and return the file handle."""
        path = self.ctx.behavioral_dir / f"{name}_{self.ctx.subject_id}_{self.ctx.start_time_str}.csv"
        logger.debug("Output file: %s", path)
        return open(path, 'w', newline='')

    def _write_row(self, output_file, result, write_header=False):
        """Write one result dict to `output_file`, flushing immediately."""
        writer = csv.DictWriter(output_file, fieldnames=result.keys())
        if write_header:
            writer.writeheader()
        writer.writerow(result)
        output_file.flush()   # data on disk even if the experiment crashes mid-block

    def _state_file_path(self):
        """
        Path to this day's session state file.

        Uses date only (not time) so a crash-and-relaunch on the same day
        finds the state written by the crashed run, even though the new run
        has a different start_time_str.
        """
        date = self.ctx.start_time_str[:8]   # YYYYMMDD
        # Lives in data/experiment/ with the subject in the filename (shared
        # folder — no per-participant dirs). Must match general_utils
        # _session_state_path.
        return self.ctx.behavioral_dir / f'session_state_{self.ctx.subject_id}_{date}.json'

    def _write_session_state(self, **kwargs):
        """
        Persist key-value pairs to the day's session_state file.

        Merges with any existing values so multiple callers can each write
        their own keys without clobbering each other.  Used to survive a
        crash/resume — see WORKING_NOTES: Crash recovery design.
        """
        state_file = self._state_file_path()
        state = {}
        if state_file.exists():
            state = json.loads(state_file.read_text())
        state.update(kwargs)
        state_file.write_text(json.dumps(state, indent=2))
        logger.debug("session_state WRITE → %s: %s", state_file, kwargs)

    def _read_session_state(self):
        """Return the day's session_state dict, or {} if the file does not exist."""
        state_file = self._state_file_path()
        if not state_file.exists():
            logger.debug("session_state READ → %s not found, returning {}", state_file)
            return {}
        state = json.loads(state_file.read_text())
        logger.debug("session_state READ → %s: %s", state_file, state)
        return state

