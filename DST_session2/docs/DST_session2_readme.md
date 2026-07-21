# DST session 2 readme

## Project Overview

DST session 2 uses the EYNA Helix eye tracker to study effort-based
decision-making in children: a random-dot-motion response-inhibition task
and a task-switching task, joined by a reward-training manipulation, all
wrapped in a space-explorer narrative (ships, missions, treasure).

## Experiment Design

- **Task:** Two paradigms, session-2 phase order (returning participants;
  differs from session 1 — no forced-choice blocks, no familiarization,
  no switch baseline):
  1. *Inhibition practice* — motion then color dot judgments, each with a
     ≥4-correct gate.
  2. *Baseline free choice* (inhibition, `baseline_two.csv`) — computes
     the participant's median correct RT.
  3. *Training:* rewarded trials ("space treasure"). **Group 1
     (performance):** high reward for correct responses faster than the
     baseline median RT. **Group 2 (effort):** reward contingent on which
     task is chosen.
  4. *Inhibition post-training test* (free choice).
  5. *Task switching:* mission intro → color / shape / mixed practice
     (≥4-correct gates) → mission explanations (replaces session 1's
     familiarization) → switch post-training test (free choice).
- **Responses:** keyboard only — `f` = left, `j` = right, `escape` = quit.
  Self-paced.
- **Stimuli:** `experiment/stimuli/images/` (ships, cues, treasure, dots
  example); trial lists in `experiment/stimuli/list/group{1,2}/` (16 CSVs
  per group; groups differ in the reward-contingency column).
- **Conditions:** Group auto-assigned `(subject % 2) + 1`;
  side/ship counterbalancing `iteration = ((subject - 1) % 4) + 1`;
  `random.seed(subject)` makes each session fully replicable.
- **Timing constants:** fixation jitter 0.75–1.0 s, task cue 1.0 s,
  feedback 0.75 s, reward display 1.25 s.
- **Subjects:** X

## Development

Developed in PsychoPy + EYNA. Migrated 2026-07-14 from the flat
project-root layout onto the template project structure; unlike
PERC/Rose01/Unity03 (shared functional utils), DST keeps its own proven
architecture inside `experiment/utils/`: an object-oriented `TrialBlock`
runner, dataclass configs, and a resume/recovery system.

### Directory layout

```
DST_session2/
├── run_experiment.bash / .cmd    # Launchers (uv sync + run, tee'd session log)
├── analysis/results/             # models/, plots/, tables/
├── config/pyproject.toml         # uv-managed dependencies (Python 3.11)
├── data/
│   ├── experiment/               # per-block CSVs + timing CSV + session state
│   ├── EYNA/
│   │   ├── calibration/          # EYNA calibration output
│   │   └── recorded/subject_{id}/  # raw gaze
│   └── logs/                     # launcher logs + session_info summaries
├── develop/                      # EYNA develop wheel + README (laptop/mouse mode)
├── docs/DST_session2_readme.md   # This file
└── experiment/
    ├── experiment.py             # session-2 orchestration (no forced-choice/familiarization/switch-baseline)
    ├── stimuli/{images,list,static}
    └── utils/
        ├── general_utils.py      # windows/timing/session-info/resume/cleanup
        ├── eyna_utils.py         # calibration, eyetracker, verify check, section recalibration
        ├── context.py            # ExperimentContext / DebugConfig
        ├── dst_config.py         # group/iteration counterbalancing, colors, image paths
        ├── display_utils.py      # visual constants, key reminders
        ├── dst_instructions.py   # instruction screens
        ├── trial_runner.py       # TrialBlock base (lists, output, session state, verify)
        └── dst_trials.py         # the 9 concrete block classes
```

### Running the experiment

```bash
./run_experiment.bash        # Mac / Linux
.\run_experiment.cmd         # Windows
```

The launcher runs `uv sync` in `config/` (uv provisions Python 3.11) and
starts the experiment; console output is saved to `data/logs/`. Eye
tracking on/off is chosen at runtime in the EYNA calibration interface.
On the rig, `config/pyproject.toml` points `eyna` at `/opt/eyna`; on a
laptop, switch `[tool.uv.sources]` to the wheel in `develop/` for mouse
mode (see `develop/README.md`).

The session-info dialog includes **Developer options** (dry run, skip to
step, skip instructions, auto keypress) and a **resume system**: if a
session directory already exists for the subject, choose Resume (continues
from the last completed step via `session_state_*.json`) or Start new
(archives the prior data into `replaced_*/`). Experimenter names
containing "DEV" write to `data/dev/` instead.

## Deployment

The DST study is deployed in X.

## Data Backup

Data is backed up at the end of each day using rsync to X.

---

# Reference

## Data files produced (shared folders; every filename embeds subject + start time)

### Behavioral CSVs (`data/experiment/`) — one file per block

`{block_name}_{subject}_{YYYYMMDD_HHMM}.csv`; columns are block-specific:

- Inhibition choice/training blocks: participant/trial/group ids, task
  phase, chosen ship + choice RT, dot-field parameters (counts, colors,
  directions, coherence, congruence), correct answers, response +
  accuracy + RT, counterbalancing fields, jitter; training adds
  `reward_amount`, `total_reward_earned`.
- Switch blocks: rule/switch structure (high/low rule, switch, stim,
  correct dimension), chosen task, response, accuracy, RT,
  counterbalancing fields.
- Practice blocks: trial parameters + response/accuracy/RT + running
  correct count.

### EYNA timing CSV (`data/experiment/subject_{id}_{start}_timing.csv`)

One row per trial, all blocks — the unified view for gaze linking:

```
absolute_trial_num, stage_name, stage_trial_num, trial_type,
onset_synced_ms, response_synced_ms, trial_duration_ms,
onset_marker_code, response_marker_code, response_key, correct,
reaction_time_ms
```

### Raw gaze (`data/EYNA/recorded/subject_{id}/raw_data.csv`)

Written by EYNA: `trial,time,dx,dy,pupil,markers,code`. Link behavioral ↔
gaze on `absolute_trial_num` (increments across the whole session;
`stage_trial_num` resets per block).

### Session bookkeeping

`data/logs/session_info_{subject}_{start}.txt` (summary) and
`data/experiment/session_state_{subject}_{date}.json` (resume state, incl.
baseline median RT). "Start new" archives the subject's previous files into
`data/replaced_{subject}_{start}/`.

## Marker convention

Via `eyetracker.add_marker(stage_trial_num, marker_code=…)`:

| Marker | Event |
|:---:|---|
| 1 | Stimulus onset |
| 2 | Response (and end-of-trial) |
| 3 | End of block |

A recalibration marker is written at section boundaries
(`write_recalibration_marker`). Between-trial verify checks run before
every trial (max 3 retries, self-disabling on repeated hardware failure);
full section recalibrations run at Part B start, before training, and
before the post-training tests.

## Counterbalancing

- `Group # = (subject % 2) + 1` → list folder `stimuli/list/group{N}/` and
  reward rule (1 = performance/RT, 2 = effort/task-choice).
- `iteration = ((subject - 1) % 4) + 1` → which ship image/side carries
  the motion vs color task (inhibition) and high vs low demand (switch).
- Forced-choice / familiarization orders drawn from the subject-seeded RNG.
