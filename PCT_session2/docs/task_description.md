# Puzzle Completion Task — Session 2

A draft description of the task, reconstructed from the code. Edit or replace
it as needed.

## Overview

Participants solve a series of **6 spatial puzzles**. In each puzzle they drag
and rotate tile pieces into a 3×3 grid to reproduce a target image shown in the
corner, under a **45-second time limit** per puzzle. The task is preceded by a
guided instruction sequence (including two hands-on tutorials and a practice
puzzle that must be solved correctly before the main task begins).

## Session flow

1. **Participant ID.** A dialog prompts for a numeric participant ID; it
   re-prompts until a valid integer is entered.
2. **Instructions (10 screens):**
   - Welcome.
   - What a completed puzzle looks like.
   - What the individual pieces look like.
   - **Drag tutorial** — the participant must drag three pieces into a small
     grid before continuing.
   - **Rotation tutorial** — the participant right-clicks a piece to rotate it
     in 90° steps until it matches a reference piece (requires a 180° turn).
   - "Ready to practice?" prompt.
   - **Practice puzzle** — a full puzzle that must be solved *correctly* to
     proceed. Correctness is checked against an answer key, using orientation
     normalization (see below), so a rotated piece counts as correct if it
     visually matches.
   - Countdown-timer introduction (shows a static example of the timer).
   - Skip / Complete button introduction.
   - "Ready to begin" prompt.
3. **Main task — 6 puzzles.** For each puzzle:
   - The target/solution image is shown in the upper-left.
   - A 3×3 grid sits in the center; the scrambled pieces start below it.
   - A live countdown (starting at 45 s) is shown.
   - On **timeout**, a "Too slow!" message appears and the task advances.
   - Between puzzles, a 3-second "Get ready for the next puzzle…" interstitial
     is shown.
4. **End screen.** A "You're finished!" message is shown and the data file is
   written.

## Controls

- **Left mouse button** — drag a piece. Releasing a piece over a free grid cell
  snaps it into place.
- **Right mouse button** — rotate the piece under the cursor by 90° (clockwise).
- **"I completed this puzzle"** button — active only once all nine cells are
  filled; ends the puzzle as a completion.
- **"Skip this puzzle and move on"** button — ends the puzzle as a skip.
- **Esc** — quit the task early. Any data collected so far is saved before
  exiting (see below); the participant is never trapped on a screen.

## Orientation normalization

Corner pieces (e.g. `green_top_left`) look identical to another corner piece
once rotated. A normalization map converts a `(piece, orientation)` pair to the
piece it visually matches — for example, `green_top_left` rotated 90° is
recorded as `green_top_right`. This is used both to score the practice puzzle
and to record the effective identity of each placed piece.

## Grid slots

Cells are numbered row-major, top row first, left to right:

```
 slot 0 | slot 1 | slot 2      (top row)
 slot 3 | slot 4 | slot 5      (middle row)
 slot 6 | slot 7 | slot 8      (bottom row)
```

slot 0 = top-left, slot 4 = center, slot 8 = bottom-right.

## Providing an answer key (optional)

To have the task score correctness for you, add these columns to `puzzles.csv`:

- `slot_0_answer` … `slot_8_answer` — the target **normalized name** for each
  cell, using the slot numbering above. Valid values: `green_square`,
  `white_square`, `green_top_left`, `green_top_right`, `green_bottom_left`,
  `green_bottom_right`. Give the appearance the finished cell should have; any
  piece rotated to that appearance counts as correct, so duplicate pieces and
  rotations are handled automatically.
- `solvable` (optional) — `true` / `false`, marking puzzles that can't be solved
  with the pieces provided. It's passed straight through to the output so you
  can filter those trials. Even for impossible puzzles you can still fill in the
  intended answer key; `solved` will just come out `False`.

Both are optional. If the answer columns are absent, the correctness columns in
the output are left blank and the task runs exactly as before.

## Data output

A CSV is written automatically to the project's `data/` folder, with **one row
per puzzle**. Naming:

- A full run: `pct_<participantID>_<YYYYMMDD>.csv`
- An early quit (Esc): `pct_<participantID>_<YYYYMMDD>_partial.csv`
- If a file of that name already exists, a `_run2`, `_run3`, … suffix is added
  so an earlier file is **never overwritten** — a repeated participant ID on the
  same day produces additional files rather than clobbering the first.

On an early quit, all completed puzzles are saved; if the participant was
mid-puzzle, that puzzle is also captured with `end_reason = 'quit'`.

Columns:

| Column | Meaning |
| --- | --- |
| `participant_id` | Numeric ID entered at the start. |
| `date` | Session date (YYYY-MM-DD). |
| `puzzle_index` | 0-based index of the puzzle. |
| `end_reason` | `complete`, `skip`, `timeout`, or `quit` (quit mid-puzzle via Esc). |
| `solvable` | Pass-through of the `solvable` CSV flag (blank if not provided). |
| `solved` | `True` if every answered cell matches the answer key (blank if no key given). |
| `n_correct` | Number of cells matching the answer key (blank if no key given). |
| `n_filled` | Number of grid cells occupied at the end (0–9). |
| `duration` | Seconds spent on the puzzle. |
| `time_to_first_click` | Seconds from onset to first mouse click. |
| `time_to_first_placement` | Seconds from onset to first successful placement. |
| `time_last_placement` | Seconds from onset to the *last* placement. |
| `time_last_placement_to_end` | Seconds between the last placement and the trial ending (button press / timeout / quit). |
| `click_order` | Piece IDs in the order first grabbed. |
| `placement_order` | Piece IDs in the order first placed. |
| `slot_0` … `slot_8` | Piece ID occupying each cell (row-major), or blank. |
| `slot_0_ori` … `slot_8_ori` | Orientation (degrees) of the piece in each cell. |
| `slot_0_key` … `slot_8_key` | Normalized identity of the piece in each cell, given its orientation. |
| `slot_0_answer` … `slot_8_answer` | Target normalized name for each cell (echoed from the key; blank if none). |
| `slot_0_correct` … `slot_8_correct` | Whether each cell matches its answer (blank if no key given). |

## Requirements & how to run

- Python 3, plus two packages: `pygame` and `pandas`
  (`tkinter`, used for the ID dialog, ships with Python).
- Install once: `python3 -m pip install pygame pandas`
- Launch via `run_experiment.bash` in the project root (see the project README
  / the comments in that file).

This task originally ran under PsychoPy. It now runs on a small compatibility
layer (`experiment/psychopy_compat.py`) that reimplements the handful of
PsychoPy calls the task uses on top of pygame, so PsychoPy itself is no longer
required. The experiment logic is otherwise unchanged.

## Showing the task on both monitors

The tower runs two monitors in **extended** mode (the same setup DST uses), and
this task shows on both using **two independent windows** — the same technique
DST uses, and the only one that works on both macOS and Linux (a single window
cannot span two displays on macOS):

- the **participant monitor** shows the full task (a fullscreen window pinned to
  that display);
- the **experimenter monitor** shows the instruction **text** only (a second
  window), mirrored during the instruction phase — no puzzles or images.

Configure this in the DUAL-MONITOR CONFIG block at the top of
`experiment/psychopy_compat.py`:

- `PARTICIPANT_DISPLAY_INDEX` — which display the task appears on (top priority).
  If it opens on the wrong monitor, change this (try `0`, `1`, `2`, …).
- `SHOW_EXPERIMENTER_INSTRUCTIONS` — set `False` to run participant-only (a
  guaranteed-participant-display fallback; the task still runs fully).
- `EXPERIMENTER_DISPLAY_INDEX`, `EXPERIMENTER_WINDOW_SIZE`, `EXPERIMENTER_WINDOW_POS`
  — which monitor the experimenter window goes on, its size, and an optional
  explicit top-left position (leave `POS = None` to auto-place).

The experimenter window is created independently and fully guarded: if it can't
be created, the participant task is unaffected. No OS display settings are
changed, so running this task does not disturb DST in the same session.

## Directory layout

```
PCT_session2/
├── run_experiment.bash     # launcher (right-click → Run as a Program)
├── data/                   # output CSVs land here automatically
├── docs/
│   └── task_description.md  # this file
└── experiment/
    ├── pct_session_2.py     # the task
    ├── psychopy_compat.py   # PsychoPy-compatibility layer (pygame-backed)
    ├── lists/
    │   └── puzzles.csv       # trial list
    └── stimuli/
        ├── puzzle_pieces/    # piece images
        └── puzzles/          # solution / demo / practice images
```
