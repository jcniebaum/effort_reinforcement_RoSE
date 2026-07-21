"""
Experiment utilities, organized by concern.

`experiment.py` imports the orchestration functions directly from this package:

    from utils import (
        setup_experiment_info, setup_windows, setup_timing_system,
        load_and_prepare_stimuli, run_instruction_sequence,
        prepare_experiment_warmup, draw_goodbye_screen, handle_experiment_cleanup,
        initialize_calibration_display, setup_eyetracking_system,
        run_experiment_loop, validate_experiment_setup,
    )

Per-experiment values (stimulus background color, CSV header) are passed in
from experiment.py — the modules in this package are experiment-agnostic
except for `stimuli.py`, `instructions.py`, and `trials.py`, which are
customized per task.

Submodules:

    windows       dual-screen setup (stim background passed in by experiment.py)
    timing        clock sync + warm-up
    session_info  experimenter/subject dialog + CSV file (header passed in)
    stimuli       image loader (per-experiment)
    instructions  welcome/goodbye/task instructions (per-experiment)
    responses     mouse + keyboard response handlers
    eyetracking   EYNA calibration + verify-check + validation
    trials        trial loop + single-trial logic (per-experiment)
    cleanup       ordered shutdown
"""

from .session_info import setup_experiment_info
from .windows import setup_windows, setup_monitor
from .timing import setup_timing_system, prepare_experiment_warmup
from .stimuli import load_and_prepare_stimuli
from .instructions import (
    draw_welcome_screen,
    draw_goodbye_screen,
    draw_task_instructions,
    run_instruction_sequence,
    wait_for_input,
)
from .responses import (
    BaseResponseHandler,
    MouseResponseHandler,
    KeyboardResponseHandler,
    create_response_handler,
)
from .cleanup import handle_experiment_cleanup
from .eyetracking import (
    initialize_calibration_display,
    setup_eyetracking_system,
    validate_experiment_setup,
    print_calibration_summary,
)
from .trials import run_experiment_loop, run_single_trial
