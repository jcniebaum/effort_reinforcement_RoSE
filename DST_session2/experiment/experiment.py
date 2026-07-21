#####################################################################
###### DST Session 2 — EYNA Eye Tracking Version               ######
#####################################################################
# Session 2 phase order (differs from Session 1):
#
#   10A1  Motion practice       (repeat until pass)
#   10A2  Color practice        (repeat until pass)
#   10A3  Baseline free choice  (inhibition) — uses baseline_two.csv
#
#   NOTE: No forced-choice block in Session 2.
#   The original S2 script defines run_forced_choice_trials() but never
#   calls it. Session 2 goes directly from practice to free choice.
#   (S1 phase_order_analysis.md §3 was wrong on this point.)
#
#   11a   Reward training
#   11b   Inhibition post-training test
#   10B0  Switch-task intro (after training, unlike S1)
#   10B1  Switch color practice
#   10B2  Switch shape practice
#   10B3  Switch mixed practice
#   10B4  Switch mission explanations (replaces familiarization)
#   11c   Switch post-training test
#
#   Omitted vs S1: forced choice, familiarization, switch baseline.
#
# Architecture: shared infrastructure (trial_runner, context, display_utils,
# eyna_utils, general_utils, dst_config, dst_trials) is imported directly
# Run via ./run_experiment.bash (uv run from config/).
#####################################################################

import csv, os, random, faulthandler, sys, logging
from pathlib import Path

# All stimulus paths in this experiment are relative to the experiment/
# directory (e.g. 'stimuli/images/...'); the launcher runs this script from
# config/, so anchor the working directory before anything loads assets.
EXPERIMENT_DIR = Path(__file__).resolve().parent
os.chdir(EXPERIMENT_DIR)

from psychopy import visual, core, event, gui
from utils import general_utils
from utils.dst_trials import (
    PracticeInhibitionBlock, FreeChoiceBlock, TrainingBlock,
    SwitchPracticeBlock, FreeSwitchBlock,
)
from utils.dst_config import get_image_paths, get_inhibition_config, get_switch_config
from utils.display_utils import init_key_reminders, init_key_reminders_switch
from utils.general_utils import (
    setup_windows, setup_experiment_info, setup_timing_system,
    handle_experiment_cleanup, prepare_experiment_warmup,
    DEBUG_CONFIG,
)
from utils import dst_instructions as instruct
from utils.eyna_utils import initialize_calibration_display, setup_eyetracking_system, print_calibration_summary, validate_experiment_setup, run_section_calibration
from utils.context import ExperimentContext, DebugConfig

# ── Debug configuration ─────────────────────────────────────────────────── #
DEBUG_CONFIG.enabled           = True
DEBUG_CONFIG.skip_instructions = False
DEBUG_CONFIG.auto_keypress     = False
DEBUG_CONFIG.auto_keypress_delay = 0.1
DEBUG_CONFIG.skip_to_step      = ''

logging.basicConfig(
    level=logging.DEBUG,
    format='%(levelname)-8s [%(name)s] %(message)s'
)
logger = logging.getLogger('dst_main_experiment_s2')

logging.getLogger('PIL').setLevel(logging.WARNING)
logging.getLogger('eyna').propagate = False

faulthandler.enable(file=sys.stderr, all_threads=True)
logger.debug("Faulthandler enabled")

logger.info("=" * 60)
logger.info("DST SESSION 2 — PSYCHOPY + EYNA EYETRACKER")
logger.info("=" * 60)

should_quit = False
eyetracker = None
win_gui, win_stim = None, None
eyna_data_file, behavioral_dir = None, None
ctx = None

try:

    # STEP 1: Experiment info
    logger.info("\n[1/9] Collecting experiment information...")
    exp_info, eyna_data_file, base_dir, behavioral_dir, eyna_dir = setup_experiment_info(session="2")
    # Keep bookkeeping out of exp_info: EYNA's calibration UI renders every
    # entry (except the final one, reserved for Path), and the start
    # timestamp shouldn't appear next to CONTINUE EXPERIMENT.
    start_time_str = exp_info.pop("start_time_str")
    if not DEBUG_CONFIG.enabled:
        logging.getLogger().setLevel(logging.INFO)
    logger.info("Experimenter: %s | Subject: %s | Group: %s",
                exp_info["Experimenter"], exp_info["Subject #"], exp_info["Group #"])
    random.seed(int(exp_info["Subject #"]))

    # STEP 2: Display windows
    logger.info("\n[2/9] Setting up display windows...")
    win_gui, win_stim = setup_windows()
    general_utils.win_gui = win_gui
    general_utils.win_stim = win_stim

    # STEP 3: Timing system
    logger.info("\n[3/9] Configuring timing system...")
    global_clock, timing_params = setup_timing_system(win_stim, trial_duration_ms=None, monitor_refresh_rate=60)

    # STEP 4: Load images and build configs
    logger.info("\n[4/9] Loading stimulus images...")
    image_paths = get_image_paths()
    inhibition_config = get_inhibition_config(exp_info["Subject #"], image_paths)
    switch_config = get_switch_config(exp_info["Subject #"], image_paths)
    init_key_reminders(image_paths=image_paths)
    init_key_reminders_switch(image_paths=image_paths)

    if exp_info["Group #"] == 1:
        list_prefix = "stimuli/list/group1/"
    else:
        list_prefix = "stimuli/list/group2/"

    # STEP 5: Calibration interface
    logger.info("\n[5/9] Initializing calibration interface...")
    calibrate_obj = initialize_calibration_display(exp_info, win_gui, win_stim)

    instruct.show_s2_opening_screen(image_paths)
    instruct.show_startup_calibration_prompt(calibrate_obj)

    # STEP 6: Eyetracker + ExperimentContext
    logger.info("\n[6/9] Setting up eyetracker system...")
    eyetracker, calibration_data, verify_check = setup_eyetracking_system(
        exp_info, win_gui, win_stim, global_clock, base_dir, calibrate_obj, eyna_dir
    )
    if eyetracker.eye_tracking_enabled:
        logger.info("SUCCESS: Eyetracker calibrated and ready")
        print_calibration_summary(calibration_data, eyetracker)
    else:
        logger.info("SUCCESS: Behavioral-only mode")

    ctx = ExperimentContext(
        win_stim=win_stim,
        win_gui=win_gui,
        eyetracker=eyetracker,
        eyna_data_file=eyna_data_file,
        behavioral_dir=behavioral_dir,
        start_time_str=start_time_str,
        exp_info=exp_info,
        list_prefix=list_prefix,
        image_paths=image_paths,
        debug=DEBUG_CONFIG,
        verify_check=verify_check,
    )

    # STEP 7: Validate
    logger.info("\n[7/9] Validating experiment setup...")
    validate_experiment_setup(eyetracker, verify_check)

    # STEP 8: Timing warm-up
    logger.info("\n[8/9] Running timing warm-up...")
    prepare_experiment_warmup(win_stim, timing_params)

    # STEP 9: Start recording
    if eyetracker and eyetracker.eye_tracking_enabled:
        logger.info("\n[9/9] Starting eye tracking recording...")
        eyetracker.start_recording(trial=1)
        core.wait(0.1)
    else:
        logger.info("\n[9/9] Behavioral-only mode — no eye tracking recording")

    ################################################################
    # PART A: Response Inhibition
    ################################################################
    logger.info("\n" + "=" * 60)
    logger.info("PART A: Response Inhibition")
    logger.info("=" * 60)

    # STEP 10A1: Motion practice
    logger.info("\nSTEP 10A1: Motion practice")
    if ctx.should_run("10a"):
        instruct.show_direction_instructions(inhibition_config, image_paths)
        logger.info("  Running motion practice...")
        PracticeInhibitionBlock(ctx, inhibition_config).run_until_passed(
            list_prefix + "dots_motion_practice.csv", "motion_practice",
            step_label="10A1 - motion practice")
        logger.info("  Motion practice complete")

        instruct.show_color_instructions(inhibition_config, image_paths)
        logger.info("  Running color practice...")
        PracticeInhibitionBlock(ctx, inhibition_config).run_until_passed(
            list_prefix + "dots_color_practice.csv", "color_practice",
            step_label="10A1 - color practice")
        logger.info("  Color practice complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10A3: Baseline free choice (no forced choice in S2)
    logger.info("\nSTEP 10A3: Baseline free choice")
    if ctx.should_run("10a3"):
        instruct.show_s2_baseline_free_choice_instructions(inhibition_config, image_paths)
        FreeChoiceBlock(ctx, inhibition_config, 'baseline').run(
            list_prefix + "baseline_two.csv", "baseline",
            step_label="10A3 - baseline free choice")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    ################################################################
    # TRAINING PHASE
    ################################################################
    logger.info("\n" + "=" * 60)
    logger.info("TRAINING PHASE")
    logger.info("=" * 60)

    # STEP 11a: Reward training
    logger.info("\nSTEP 11a: Reward Training")
    if ctx.should_run("11a"):
        instruct.show_s2_reward_training_instructions(inhibition_config, image_paths)
        instruct.show_pre_calibration_prompt(ctx)
        run_section_calibration(ctx)
        TrainingBlock(ctx, inhibition_config, image_paths).run(
            list_prefix + "training.csv", "training",
            step_label="11a - reward training")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    ################################################################
    # POST-TRAINING: Inhibition test
    ################################################################
    logger.info("\n" + "=" * 60)
    logger.info("POST-TRAINING TEST — Inhibition")
    logger.info("=" * 60)

    # STEP 11b: Inhibition post-training test
    logger.info("\nSTEP 11b: Inhibition post-training test")
    if ctx.should_run("11b"):
        instruct.show_test_instructions(image_paths)
        instruct.show_pre_calibration_prompt(ctx)
        run_section_calibration(ctx)
        FreeChoiceBlock(ctx, inhibition_config, 'test').run(
            list_prefix + "test.csv", "test",
            step_label="11b - inhibition test")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    ################################################################
    # PART B: Task Switching (after training in S2)
    ################################################################
    logger.info("\n" + "=" * 60)
    logger.info("PART B: Task Switching (post-training)")
    logger.info("=" * 60)

    # STEP 10B0: Switch-task intro
    logger.info("\nSTEP 10B0: Switch-task mission intro")
    if ctx.should_run("10b0"):
        instruct.show_s2_switch_intro(switch_config, image_paths)
        instruct.show_pre_calibration_prompt(ctx)
        run_section_calibration(ctx)
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10B1: Color practice
    logger.info("\nSTEP 10B1: Switch color practice")
    if ctx.should_run("10b1"):
        instruct.show_TS_intro_practice_instructions(image_paths)
        SwitchPracticeBlock(ctx, switch_config).run_until_passed(
            list_prefix + "color_practice_trials.csv", "color_practice_switch",
            step_label="10B1 - switch practice color")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10B2: Shape practice
    logger.info("\nSTEP 10B2: Switch shape practice")
    if ctx.should_run("10b2"):
        instruct.show_TS_shape_practice_instructions(image_paths)
        SwitchPracticeBlock(ctx, switch_config).run_until_passed(
            list_prefix + "shape_practice_trials.csv", "shape_practice_switch",
            step_label="10B2 - switch practice shape")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10B3: Mixed practice
    logger.info("\nSTEP 10B3: Switch mixed practice")
    if ctx.should_run("10b3"):
        instruct.show_TS_mixed_practice_instructions_1(image_paths)
        SwitchPracticeBlock(ctx, switch_config).run_until_passed(
            list_prefix + "mixed_practice_trials.csv", "mixed_practice_switch",
            step_label="10B3 - switch practice mixed")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10B4: Mission explanations (replaces familiarization from S1)
    logger.info("\nSTEP 10B4: Switch mission explanations")
    if ctx.should_run("10b4"):
        instruct.show_s2_switch_mission_explanations(switch_config, image_paths)
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    ################################################################
    # POST-TRAINING: Switch test
    ################################################################
    logger.info("\n" + "=" * 60)
    logger.info("POST-TRAINING TEST — Switch")
    logger.info("=" * 60)

    # STEP 11c: Switch post-training test
    logger.info("\nSTEP 11c: Switch post-training test")
    if ctx.should_run("11c"):
        instruct.show_s2_switch_test_instructions(switch_config, image_paths)
        instruct.show_pre_calibration_prompt(ctx)
        run_section_calibration(ctx)
        FreeSwitchBlock(ctx, switch_config, "test").run(
            list_prefix + "test_switch.csv", "test_switch",
            step_label="11c - switch test")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    ################################################################
    # EXPERIMENT COMPLETION
    ################################################################
    logger.info("\n" + "=" * 60)
    logger.info("SUCCESS: Session 2 completed!")
    logger.info("=" * 60)

    instruct.show_end_instructions(image_paths)

################################################################
# ERROR HANDLING AND CLEANUP
################################################################

except SystemExit as e:
    logger.warning("Shutdown requested: %s", e)
    should_quit = True

except KeyboardInterrupt:
    logger.warning("Experiment interrupted by user")

except Exception as e:
    logger.error("Experiment error: %s", e)
    raise

finally:
    logger.info("\nCLEANING UP...")


    handle_experiment_cleanup(
        eyetracker=eyetracker,
        win_gui=win_gui,
        win_stim=win_stim,
        dataFile=eyna_data_file,
        should_quit=should_quit,
    )

    logger.info("Session 2 complete. Data saved to ../data/")
