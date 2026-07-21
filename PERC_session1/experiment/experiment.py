"""
PERC — Puzzle Effort, Response & Choice task (PsychoPy + EYNA eyetracker)

Original task: jcniebaum@ucdavis.edu
Migrated to the shared Unity03/Rose01 utils architecture.

To run:
    cd PERC/config        # first time only
    uv sync               # first time only (or after editing pyproject.toml)
    cd ../experiment
    uv run python experiment.py

Eye tracking on/off (and SOLO / DEVELOP modes) are chosen at runtime in the EYNA
calibration interface — there is no code toggle.

Change log:
    2026-07-14: TRH migrate PERC onto the shared utils/ framework
    2026-07-14: TRH single wide CSV (27 cols, shared schema with PERC_session2);
                auxiliary choice/feedback/persistence CSVs removed
"""

################################################################
# IMPORTS
################################################################

# Enable faulthandler for segfault diagnostics (useful for debug)
import faulthandler
import sys
faulthandler.enable(file=sys.stderr, all_threads=True)
print("Faulthandler enabled - will print traceback on segfault")

from psychopy import core

try:
    from utils import (
        setup_experiment_info,
        setup_windows,
        setup_timing_system,
        load_and_prepare_stimuli,
        run_instruction_sequence,
        prepare_experiment_warmup,
        draw_goodbye_screen,
        handle_experiment_cleanup,
        initialize_calibration_display,
        setup_eyetracking_system,
        run_experiment_loop,
        validate_experiment_setup,
    )
    print("EYNA modules loaded successfully - unified eye tracking control enabled")
except ImportError as e:
    print(f"CRITICAL ERROR: EYNA modules not available: {e}")
    print("Please install EYNA package for this experiment (uv sync in PERC/config)")
    core.quit()

################################################################
# MAIN EXPERIMENT
################################################################

print("=" * 60)
print("PERC — PUZZLEMANIA (PsychoPy + EYNA)")
print("Eye tracking can be controlled via the calibration interface")
print("=" * 60)

print("Setting up experiment components...")

# Per-experiment configuration (passed to shared utils modules)
STIM_BG_COLOR = (195, 195, 195)  # light gray stimulus background
CSV_HEADER = (
    # Required by the EYNA analysis pipeline
    "trial,stimulus,onset,offset,duration,mode,"
    # PERC-specific fields. Single wide CSV (shared with PERC_session2):
    # choice/feedback/persistence data live in per-trial columns, so there
    # are no auxiliary CSVs.
    "phase,trial_id,puzzle_id,puzzle_difficulty,label,num_answers,correct_answer,"
    "participant_response,accuracy,response_time,time_to_first_click,"
    "total_clicks,unique_responses_clicked,"
    "selected_choice,choice_decision_time_s,"
    "feedback_decision,feedback_decision_time_s,solution_view_time_s,"
    "persistence_action,participant_id,experimenter\n"
)

# Initialize variables for cleanup (important for error handling)
should_quit = False
eyetracker = None
win_gui = None
win_stim = None
dataFile = None

################################################################
# EXPERIMENT EXECUTION
################################################################

try:
    # STEP 1: Get experiment information (experimenter, subject)
    print("\n[1/9] Collecting experiment information...")
    exp_info, dataFile, base_dir = setup_experiment_info(csv_header=CSV_HEADER)
    print(f"SUCCESS: Experiment: {exp_info['Experiment']}, Subject: {exp_info['Subject #']}")

    # STEP 2: Create display windows
    print("\n[2/9] Setting up display windows...")
    win_gui, win_stim = setup_windows(stim_bg_color=STIM_BG_COLOR)
    print("SUCCESS: Display windows created and initialized")

    # STEP 3: Configure timing system
    print("\n[3/9] Configuring timing system...")
    global_clock, timing_params = setup_timing_system(
        win_stim,
        trial_duration_ms=None,   # Self-paced (participant responds at own pace)
        monitor_refresh_rate=60,  # 60 Hz monitor
    )
    print("SUCCESS: Timing synchronized (self-paced)")

    # STEP 4: Initialize calibration interface
    print("\n[4/9] Initializing calibration interface...")
    calibrate_obj = initialize_calibration_display(exp_info, win_gui, win_stim)
    print("SUCCESS: EYNA calibration interface ready")

    # STEP 5: Show task instructions to participant
    print("\n[5/9] Showing participant instructions...")
    run_instruction_sequence(win_stim, win_gui, base_dir)
    print("SUCCESS: Instructions completed")

    # STEP 6: Complete eyetracker setup and run calibration
    print("\n[6/9] Setting up eyetracker system...")
    eyetracker, calibration_data, verify_check = setup_eyetracking_system(
        exp_info, win_gui, win_stim, global_clock, base_dir, calibrate_obj
    )
    if eyetracker.eye_tracking_enabled:
        print("SUCCESS: Eyetracker calibrated and ready")
    else:
        print("SUCCESS: Behavioral-only mode enabled (no eye tracking)")

    # STEP 7: Load and prepare puzzle stimuli
    print("\n[7/9] Loading puzzle stimuli...")
    stimuli = load_and_prepare_stimuli(base_dir, win_stim, exp_info)
    print(f"SUCCESS: {len(stimuli)} puzzles loaded and ready")

    # STEP 8: Validate that all components are working
    print("\n[8/9] Validating experiment setup...")
    validate_experiment_setup(eyetracker, stimuli, verify_check)
    print("SUCCESS: All systems validated and ready")

    # STEP 9: Timing warm-up for accurate stimulus presentation
    print("\n[9/9] Running timing warm-up...")
    prepare_experiment_warmup(win_stim, timing_params)
    print("SUCCESS: Timing system warmed up")

    ################################################################
    # MAIN EXPERIMENT
    ################################################################
    print("\n[MAIN] STARTING EXPERIMENT")
    print("-" * 40)

    run_experiment_loop(
        stimuli,
        eyetracker,
        verify_check,
        win_stim,
        timing_params,
        dataFile,
        exp_info,
        base_dir,
    )

    print("-" * 40)
    print("SUCCESS: Main experiment completed successfully!")

    # Show completion screen to participant
    print("\nShowing completion screen...")
    if eyetracker and getattr(eyetracker, 'mouse_mode', False):
        eyetracker.set_cursor_visible(False)
    draw_goodbye_screen(win_stim, win_gui, base_dir)
    print("SUCCESS: Experiment finished!")

################################################################
# ERROR HANDLING AND CLEANUP
################################################################

except SystemExit as e:
    # User clicked "Quit and Shutdown" in calibration interface
    print(f"\nWARNING: Shutdown requested: {e}")
    should_quit = True

except KeyboardInterrupt:
    # User pressed Escape key during experiment
    print("\nWARNING: Experiment interrupted by user (Escape key)")

except Exception as e:
    # Unexpected error occurred
    print(f"\nERROR: Experiment error: {e}")
    print("CHECK: troubleshooting section in README.md")
    raise  # Re-raise to see full error traceback

finally:
    # ALWAYS run cleanup, even if errors occurred
    print("\n" + "=" * 60)
    print("CLEANING UP...")
    print("=" * 60)

    handle_experiment_cleanup(
        eyetracker=eyetracker,
        win_gui=win_gui,
        win_stim=win_stim,
        dataFile=dataFile,
        should_quit=should_quit,
    )

    print("\nExperiment session complete!")
    print("Experiment data saved to: ../data/experiment/")

    if eyetracker and eyetracker.eye_tracking_enabled:
        print("Eye data saved to: ../data/EYNA/recorded/")
    else:
        print("No eye data recorded - behavioral mode was used")
