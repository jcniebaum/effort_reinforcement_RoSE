#!/usr/bin/env bash
#
# run_experiment.bash — launcher for the PCT session-2 puzzle task.
#
# To run it:
#   * In a terminal:  ./run_experiment.bash
#   * From the file manager: right-click -> "Run as a Program"
#     (the file must be marked executable first — see docs/task_description.md)
#
# The task shows on both monitors on its own (participant monitor = the task,
# experimenter monitor = instruction text), using your existing EXTENDED display
# setup. No display/monitor reconfiguration is done here. If the task opens on
# the wrong monitor, or the dual-screen layout needs adjusting, edit the
# DUAL-MONITOR CONFIG block at the top of experiment/psychopy_compat.py.
#
# A GUI launch has no attached terminal, so all output is also appended to
# run_experiment.log next to this script. If a click-launch seems to do
# nothing, that log is the first place to look.

set -euo pipefail

# Resolve this script's own folder (PCT_session2/) so it works no matter what
# the working directory is when it's launched.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

LOG="$HERE/run_experiment.log"
echo "=== launch $(date) ===" >> "$LOG"

# Choose an interpreter: a local virtualenv if you made one, else system python3.
if [[ -x "$HERE/experiment/venv/bin/python" ]]; then
    PY="$HERE/experiment/venv/bin/python"
elif [[ -x "$HERE/venv/bin/python" ]]; then
    PY="$HERE/venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    PY="python3"
else
    MSG="python3 was not found on this system."
    echo "ERROR: $MSG" | tee -a "$LOG" >&2
    command -v zenity >/dev/null 2>&1 && zenity --error --text="$MSG" 2>/dev/null || true
    exit 1
fi

# Verify runtime dependencies before launching, with a visible error either way.
if ! "$PY" -c "import pygame, pandas" >/dev/null 2>&1; then
    MSG="Missing Python packages. Install them with:
    $PY -m pip install pygame pandas"
    echo "$MSG" | tee -a "$LOG" >&2
    command -v zenity >/dev/null 2>&1 && zenity --error --text="$MSG" 2>/dev/null || true
    exit 1
fi

# Launch. Output goes to the terminal (if any) and is appended to the log.
"$PY" experiment/pct_session_2.py 2>&1 | tee -a "$LOG"
