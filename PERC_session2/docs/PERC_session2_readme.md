# PERC session 2 readme

## Project Overview

PERC (Puzzle Effort, Response & Choice) session 2 uses the EYNA Helix eye
tracker to measure persistence, effort, and challenge-seeking in a
matrix-puzzle task, adapted from T. Porter's paradigm. Session 2 is the
second visit of the PERC study (see the sibling PERC_session1 project);
it runs the same four-phase task with a new puzzle set. Original task:
jcniebaum@ucdavis.edu.

## Experiment Design

- **Task:** Matrix puzzles in four phases, run in order:
  1. *Baseline* — 4 fixed-difficulty puzzles, no feedback. Establishes a performance baseline.
  2. *Choice* — participant chooses between an easier follow-up set and a harder one. Measures preference for challenge.
  3. *Effort* — 4 puzzles with trial-level accuracy feedback and an optional "See Solution" tips screen. Measures engagement with feedback.
  4. *Persistence* — up to 8 harder puzzles the participant may quit at any time. Measures persistence.
- **Stimuli:** 16 matrix puzzles (tf1 set, 4 answer options each) defined in
  `experiment/stimuli/puzzles.xlsx` (puzzle, answer-option, solution, and
  feedback images under `experiment/stimuli/{puzzles,answers,images}/`)
- **Stimulus duration:** Self-paced (participant responds at own pace)
- **Design:** Puzzles presented in spreadsheet order; persistence phase ends
  early if the participant quits
- **Conditions:** None
- **Subjects:** X

## Development

The experiment was developed in PsychoPy and EYNA, on the shared
Rose01/Unity03 `utils/` architecture (migrated 2026-07-14 from the original
Poetry/`general_utils` version).

### Directory layout

```
PERC_session2/
├── run_experiment.bash / .cmd   # Launchers (uv sync + run, tee'd session log)
├── analysis/
│   └── results/                 # models/, plots/, tables/ (empty at start)
├── config/
│   └── pyproject.toml           # uv-managed dependencies (Python 3.11)
├── data/
│   ├── EYNA/
│   │   ├── calibration/         # EYNA calibration output (eye-tracking mode)
│   │   └── recorded/            # EYNA gaze recordings (eye-tracking mode)
│   ├── experiment/              # Behavioral CSV (all modes)
│   └── logs/                    # Session logs from the launchers
├── develop/                     # EYNA develop wheel + README (laptop/mouse mode)
├── docs/
│   └── PERC_session2_readme.md  # This file
└── experiment/
    ├── experiment.py            # 9-step main script (no code toggles)
    ├── static/                  # cmb_logo.png, cic_logo.png (welcome/goodbye)
    ├── stimuli/
    │   ├── puzzles.xlsx         # Trial definitions
    │   └── puzzles/ answers/ images/
    └── utils/                   # Shared framework + PERC-specific modules
```

`utils/` follows the Rose01/Unity03 convention: `windows`, `timing`,
`session_info`, `responses`, `eyetracking`, `instructions`, and `cleanup`
are shared with PERC_session1 (byte-identical); `stimuli.py` and
`trials.py` are the session-2-customized modules (4-option 2x2 answer
grids, visible puzzle/option borders).

### Running the experiment

The experiment is managed with [uv](https://docs.astral.sh/uv/), which
provisions Python 3.11 automatically:

```bash
./run_experiment.bash        # Mac / Linux
.\run_experiment.cmd         # Windows
```

The launcher runs `uv sync` in `config/` and starts the experiment; each
session's console output is saved to `data/logs/subject_<#>_<timestamp>.txt`.

Eye tracking on/off (and SOLO / DEVELOP modes) are chosen at runtime in the
EYNA calibration interface — there is no code toggle. On the rig,
`config/pyproject.toml` points `eyna` at `/opt/eyna`; on a laptop, switch
`[tool.uv.sources]` to the wheel in `develop/` and EYNA falls back to mouse
mode (see `develop/README.md`).

## Deployment

The PERC study is deployed in X.

## Data Backup

Data is backed up at the end of each day using rsync to X.

---

# Reference

## Data files produced

### Experiment CSV (all modes) — `data/experiment/subject_<#>_<experimenter>.csv`

One wide CSV, one row per matrix trial (27 columns — identical schema to
PERC_session1, so the two sessions' files concatenate directly). Required
EYNA analysis columns first, then PERC-specific fields. The choice /
feedback / persistence measures live in per-trial columns; there are no
auxiliary CSVs.

| Column | Meaning |
|---|---|
| `trial` | Session-wide trial number (1, 2, 3, ...). Links to the gaze CSV. |
| `stimulus` | Puzzle image path from `puzzles.xlsx`. |
| `onset` | Puzzle-onset timestamp (ms). Relative to recording start in eye-tracking mode; absolute PsychoPy time otherwise. |
| `offset` | Response-submit timestamp (ms). |
| `duration` | offset − onset (ms). |
| `mode` | `"EYE_TRACKING"`, `"MOUSE"` (develop build), or `"BEHAVIORAL"`. |
| `phase` | `"baseline"`, `"effort"`, or `"persistence"`. |
| `trial_id`, `puzzle_id`, `puzzle_difficulty`, `label` | From the spreadsheet. |
| `num_answers`, `correct_answer` | From the spreadsheet. |
| `participant_response` | Selected option, 1-based. |
| `accuracy` | 0 / 1. |
| `response_time`, `time_to_first_click` | Seconds (wall clock). |
| `total_clicks`, `unique_responses_clicked` | Click statistics. |
| `selected_choice`, `choice_decision_time_s` | Easy-vs-hard choice, stamped on every row written after the choice screen (blank on baseline rows). Session-level: `groupby('participant_id').first()` when pooling. |
| `feedback_decision`, `feedback_decision_time_s`, `solution_view_time_s` | Effort rows only: See Solution / Skip, decision time, time on the solution screen. |
| `persistence_action` | Persistence rows only: Continue / Quit. |
| `participant_id`, `experimenter` | From the info dialog. |

Effort rows are written after the feedback screen (so the feedback columns
are known); baseline and persistence rows are written at trial end.

### Eye-tracking output (eye-tracking mode only) — `data/EYNA/`

Generated by EYNA itself:

- `calibration/subject_<#>/calibration_<N>/` — calibration results and settings.
- `recorded/subject_<#>/` — raw gaze samples with trial numbers and marker codes.

Link between behavioral and gaze data: the `trial` column.

## Marker convention

Markers are written in `utils/trials.py` via `eyetracker.add_marker()`,
following the Rose01 tutorial convention, so the analysis side can use:

```python
marker_key = helix.define_marker_key(
    (1, 3),                                     # trial boundaries
    [('stimulus', 1, 2), ('response', 2, 3)],   # phase definitions
)
```

| Marker | Event |
|:---:|---|
| 1 | Trial start — puzzle / matrix onset |
| 2 | Response phase start — first click on any answer option |
| 3 | Trial end — Next button submitted |
| 4 | Feedback screen onset (effort phase only) |
| 5 | Solution / tips screen onset (effort phase only) |

Markers 4 and 5 are outside the (1, 3) trial boundary and are optional — use
them to analyze gaze during feedback/solution viewing as a separate phase.

## Stimulus geometry (for AOI definitions)

Every matrix screen uses the same layout, designed on a 1920×1080 display.
(The code positions stimuli in PsychoPy `height` units — pixel values below
divided by 1080 — so the layout scales with the stimulus screen; the pixel
values are exact on a 1080p display, origin at screen centre, +x right, +y up.)

| Region | Centre (px) | Size (px) |
|---|---|---|
| Matrix image (with visible border) | (0, 175) | 500 × 420 (border 510 × 430) |
| 4-option grid (2 × 2) | cells at x ∈ {−150, 150}, y ∈ {−150, −350} | 150 × 125 each |
| 6-option grid (3 × 2) | cells at x ∈ {−200, 50, 300}, y ∈ {−175, −325} | 150 × 125 each |
| 8-option grid (4 × 2) | cells at x ∈ {−300, −100, 100, 300}, y ∈ {−175, −325} | 150 × 125 each |
| 5th "non-answer" option (persistence only) | (525, −170) | 150 × 125 |
| Next button | (750, −450) | 150 × 50 |
| Quit button (persistence) | (180, −475) | 270 × 50 |
| Continue button (persistence) | (−180, −475) | 270 × 50 |

To convert to the coordinate system EYNA's AOI helper expects (upper-left
origin, 1920×1080 pixels), flip y and shift:

```
x_aoi = x_pix + 960 − width/2
y_aoi = 540 − y_pix − height/2
```
