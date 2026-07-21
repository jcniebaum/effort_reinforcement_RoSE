# PERC_session1 develop/

Holds the EYNA development version for working on experiments outside
the rig (Mac / Windows / Linux-no-camera) and for self-testing on the
rig.

## What's here

`eyna-5.3.8-py3-none-any.whl` — the EYNA development version.
Contains no native components; on a laptop or any machine without
the EYNA camera and native eye-tracking installed, EYNA falls back
to mouse mode automatically (the mouse cursor stands in for the
participant's gaze).

## Switching between rig and remote development

The experiment is managed with [uv](https://docs.astral.sh/uv/).
`config/pyproject.toml` toggles between the rig install and the
development version via `[tool.uv.sources]`:

```toml
[tool.uv.sources]
# Rig (full eye tracking):
eyna = { path = "/opt/eyna" }

# Laptop / remote dev (mouse mode):
# eyna = { path = "../develop/eyna-5.3.8-py3-none-any.whl" }
```

The laptop path is relative to `config/` (one level up, then into
`develop/`), so the same toml works on any machine where PERC_session1
is checked out.

After changing the line:

```bash
cd config
uv sync
```

Then run the experiment as normal:

```bash
./run_experiment.bash       # Mac / Linux
.\run_experiment.cmd        # Windows
```

The launcher scripts call `uv run` under the hood, so `uv sync` is the
only setup step you need.

## How the layout adapts

EYNA picks the right window layout automatically:

| Setup | Layout |
|---|---|
| Rig (with `/opt/eyna`) | Dual fullscreen — GUI on screen 0, stim on screen 1. Real eye tracking. |
| Laptop with external monitor | Same dual-fullscreen layout as the rig. Mouse mode. |
| Laptop alone | Side-by-side windowed panels at 50/50 split. Mouse mode. |

No configuration needed for the common cases. (The internal layout
labels were renamed in EYNA 5.3.1 — `EYETRACKER`, `DEVELOP-2SCREEN`,
`DEVELOP-1SCREEN`, `SOLO-EYETRACKER` — but they appear in logs only and
the behavior above is unchanged.)

## Layout overrides for ad-hoc testing

Three settings can be added to the launch command:

- `DEVELOP=1` — force the develop layout regardless of detected hardware.
- `SCREENS=1` or `SCREENS=2` — force a specific screen count.
- `SPLIT=0.7` — adjust how the GUI/stim space is divided in
  single-screen mode (default 0.5).

Example:
```bash
DEVELOP=1 SCREENS=1 SPLIT=0.5 ./run_experiment.bash
```

## SOLO mode (self-test on rig)

When the toml is pointed at `/opt/eyna` (real rig install with
camera), `SOLO=1` collapses the calibration interface onto the
stimulus monitor so a single person can run themselves through the
experiment:

```bash
SOLO=1 ./run_experiment.bash
```

The interface appears on the stimulus screen at the camera position.
Calibrate / verify yourself, click CONTINUE EXPERIMENT, the
experiment runs on the same monitor.

`SOLO=1` is silently ignored on a laptop install (it requires the
camera and native eye-tracking components that only the rig has).

## Python 3.11 and the dependency stack

EYNA runs on **Python 3.11** with **PsychoPy 2025.2.x** (see the EYNA
`CHANGELOG.md`, 5.2.0). uv reads the `requires-python = ">=3.11,<3.12"`
pin in `config/pyproject.toml` and provisions a matching interpreter
automatically, so you do not need to install Python 3.11 by hand.

### wxPython pin

wxPython is a transitive dependency of PsychoPy. Under Python 3.11 the
toml uses a single flat pin:

```toml
"wxpython>=4.2.5",
```

4.2.5 is the first wxPython release with prebuilt cp311 wheels on all
platforms (Linux, macOS arm64 + x86_64, Windows). Because every
platform has a usable wheel under 3.11, **no per-OS split is needed** —
do not reintroduce the old per-marker (`sys_platform`) constraint that
earlier, Python-3.10-era configs used.

If you hit a wxPython build failure on a fresh install, remove the
environment and re-sync:

```bash
cd config
rm -rf .venv uv.lock
uv sync
```

### Apple Silicon (M1/M2/M3/M4)

Under Python 3.11 + PsychoPy 2025.2.x + wxPython 4.2.5 (which ships
native arm64 wheels), no Rosetta / x86 workaround is required — install
natively. If the calibration window does not render after a clean
`uv sync`, confirm PyQt6 installed correctly and that you are on the
2025.2.x PsychoPy line.

## Updating the development version

When a new development wheel is built:

1. Copy the new `.whl` into this directory (or replace the existing
   one).
2. Update the filename in the `[tool.uv.sources]` `eyna` path in
   `config/pyproject.toml` to match (the version is part of the wheel
   filename).
3. `uv sync` in `config/`.

Old development wheels can be deleted once no one references them.
