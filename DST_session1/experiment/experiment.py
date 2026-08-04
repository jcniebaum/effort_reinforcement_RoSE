#####################################################################
###### Python Code (Behavior Only) for Effort Reinfocement DST ######
#####################################################################
################### Contact: jcniebaum@ucdavis.edu ##################
#####################################################################

#####################################################################
################### Session 1: Group 1 and 2 ##############################
#####################################################################

################### Preliminaries #######################################
'''
Changelog
2025-09-05, QMR.: flattened both files to be as similar as possible using a diff tool: very similar save a few small formatting issues. Otherwise, the are identical except for 3 lines
    Added optional autogenerating Group numbers.
2025-09-15, QMR.:
- Merged group 1 and 2 decision logic into one script.
- dst_group_1_session_1.py -> dst_sessoion_1.py, dst_group_2_session_1.py removed, folders reorgd accordingly
- Lots of debugging: images paths were not defined. How could this have run before? Am I missing something? I'm a bit concerned that maybe this particular version wasn't run by Jesse
- Colors broken and a strange error that ended up being a bug
2025-10-20, QMR: Modularizing script to make it easier to implement eyetracking
- helper fns exported to -> dst_helpers
- instructions exported to -> dst_instructions
2026-01-01, QMR: I think the refactor is done. Should be tested, checked for holes, then eyetracking added

'''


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
    PracticeInhibitionBlock, ForcedChoiceBlock, FreeChoiceBlock, TrainingBlock,
    SwitchPracticeBlock, AutoSwitchBlock, FreeSwitchBlock,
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
# Edit these values to control debug behaviour for development runs.
# All settings are overridden to False if DEBUG MODE is unchecked in the dialog.
DEBUG_CONFIG.enabled           = True
DEBUG_CONFIG.skip_instructions = False
DEBUG_CONFIG.auto_keypress     = False
DEBUG_CONFIG.auto_keypress_delay = 0.1
DEBUG_CONFIG.skip_to_step      = ''

# Logging setup — controls verbosity for ALL modules in this experiment.
# DEBUG: verbose output (timing details, per-trial saves, EYNA internals).
# INFO:  normal progress messages only (steps, successes, warnings).
# The level is adjusted to INFO after setup if debug mode is disabled.
logging.basicConfig(
    level=logging.DEBUG,
    format='%(levelname)-8s [%(name)s] %(message)s'
)
logger = logging.getLogger('dst_main_experiment_s1')

# PIL floods output with PNG chunk details when loading images — never useful.
logging.getLogger('PIL').setLevel(logging.WARNING)
# EYNA manages its own logging with its own handler and timestamp format.
# Disabling propagation prevents each EYNA message appearing twice.
logging.getLogger('eyna').propagate = False

faulthandler.enable(file=sys.stderr, all_threads=True)
logger.debug("Faulthandler enabled - will print traceback on segfault")


logger.info("=" * 60)
logger.info("PSYCHOPY + EYNA EYETRACKER EXPERIMENT")
logger.info("Eye tracking can be controlled via calibration interface")
logger.info("=" * 60)
logger.info("Setting up experiment components...")

# Initialize variables for cleanup (important for error handling)
should_quit = False
eyetracker = None
win_gui, win_stim = None, None
eyna_data_file, behavioral_dir = None, None
ctx = None

# Create random seed based on participant number so it is fully replicatable

# Initialize window with monitor
try:


    # STEP 1: Get experiment information (experimenter, subject)
    logger.info("\n[1/9] Collecting experiment information...")
    exp_info, eyna_data_file, base_dir, behavioral_dir, eyna_dir = setup_experiment_info()
    # Keep bookkeeping out of exp_info: EYNA's calibration UI renders every
    # entry (except the final one, reserved for Path), and the start
    # timestamp shouldn't appear next to CONTINUE EXPERIMENT.
    start_time_str = exp_info.pop("start_time_str")
    # Adjust log level now that we know whether debug mode is on
    if not DEBUG_CONFIG.enabled:
        logging.getLogger().setLevel(logging.INFO)
    logger.info("Experimenter: %s | Subject: %s | Group: %s",
                exp_info["Experimenter"], exp_info["Subject #"], exp_info["Group #"])
    random.seed(int(exp_info["Subject #"]))
    logger.debug("Random seed set from subject %s — check: %d %d %d",
                 exp_info["Subject #"],
                 random.randint(0, 999), random.randint(0, 999), random.randint(0, 999))


    # STEP 2: Create display windows
    logger.info("\n[2/9] Setting up display windows...")
    win_gui, win_stim = setup_windows()
    general_utils.win_gui = win_gui
    general_utils.win_stim = win_stim

    logger.info("SUCCESS: Dual-screen windows created and initialized")

    # STEP 3: Configure timing system
    logger.info("\n[3/9] Configuring timing system...")
    global_clock, timing_params = setup_timing_system(
        win_stim,
        trial_duration_ms=None,   # Self-paced (participant responds at own pace)
        monitor_refresh_rate=60,  # 60 Hz monitor
    )
    duration_str = "self-paced" if timing_params['trial_duration'] is None else f"{timing_params['trial_duration']}ms"
    logger.info("SUCCESS: Timing synchronized, trial duration: %s", duration_str)

    # STEP 4: Load and prepare all stimulus images, and configure inhibition and switch experiments
    logger.info("\n[4/9] Loading stimulus images...")
    image_paths = get_image_paths()
    logger.info("SUCCESS: %d images loaded", len(image_paths))

    inhibition_config = get_inhibition_config(exp_info["Subject #"], image_paths)
    switch_config = get_switch_config(exp_info["Subject #"], image_paths)
    init_key_reminders(image_paths=image_paths)
    init_key_reminders_switch(image_paths=image_paths)

    if exp_info["Group #"] == 1: # file prefix for task list(?)
        list_prefix = "stimuli/list/group1/"
    else:
        list_prefix = "stimuli/list/group2/"



    # STEP 5: Initialize calibration interface
    logger.info("\n[5/9] Initializing calibration interface...")
    calibrate_obj = initialize_calibration_display(exp_info, win_gui, win_stim)
    logger.debug("Calibrate object created: %s", calibrate_obj)
    logger.info("SUCCESS: EYNA calibration interface ready")

    instruct.show_opening_screen(image_paths)
    instruct.show_startup_calibration_prompt(calibrate_obj)

    # STEP 6: Run calibration, set up eyetracker, and build ExperimentContext
    logger.info("\n[6/9] Setting up eyetracker system...")
    logger.debug("base_dir = %s", base_dir)
    eyetracker, calibration_data, verify_check = setup_eyetracking_system(
        exp_info, win_gui, win_stim, global_clock, base_dir, calibrate_obj, eyna_dir
    )
    if eyetracker.eye_tracking_enabled:
        logger.info("SUCCESS: Eyetracker calibrated and ready")
        print_calibration_summary(calibration_data, eyetracker)
    else:
        logger.info("SUCCESS: Behavioral-only mode enabled (no eye tracking)")

    # Build ExperimentContext — all shared state in one object.
    # From here on, all trial phases use ctx rather than individual module globals.
    # eyetracker and verify_check (step 6 outputs) are the last pieces needed.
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
    logger.debug("ExperimentContext created: subject %s (group %d), verify_check=%s",
                 ctx.subject_id, ctx.group_id, ctx.verify_check)

    # STEP 7: Validate that all components are working
    logger.info("\n[7/9] Validating experiment setup...")
    validate_experiment_setup(eyetracker, verify_check)
    logger.info("SUCCESS: All systems validated and ready")

    # STEP 8: Timing warm-up for accurate stimulus presentation
    logger.info("\n[8/9] Running timing warm-up...")
    prepare_experiment_warmup(win_stim, timing_params)
    logger.info("SUCCESS: Timing system warmed up")

    # STEP 9: Start eye tracking recording (or log behavioral-only mode)
    if eyetracker and eyetracker.eye_tracking_enabled:
        logger.info("\n[9/9] Starting eye tracking recording...")
        eyetracker.start_recording(trial=1)
        core.wait(0.1)   # Let recording thread stabilise before trials begin
        logger.info("SUCCESS: Recording started at time %.3fs", eyetracker.start_time)
    else:
        logger.info("\n[9/9] Behavioral-only mode — no eye tracking recording")

    ################################################################
    # STEP 10: MAIN EXPERIMENT
    # Part A: Inhibition
    ################################################################
    logger.info("\n" + "=" * 60)
    logger.info("MAIN EXPERIMENT")
    logger.info("=" * 60)
    logger.info("\nPart A: Inhibition")

    # STEP 10A1: Response Inhibition Baseline/Practice
    logger.info("\nSTEP 10A1: Inhibition Baseline/Practice Trials")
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

    # STEP 10A2: Response Inhibition with forced order
    logger.info("\nSTEP 10A2: Inhibition with forced order")

    forced_order = random.randint(1, 2)
    logger.debug("Forced order = %d", forced_order)

    if forced_order == 1:
        trial_1, trial_2 = "motion", "color"
        instruct_1 = instruct.show_forced_motion_choice_instructions
        instruct_2 = instruct.show_forced_color_choice_instructions_2
    else:
        trial_1, trial_2 = "color", "motion"
        instruct_1 = instruct.show_forced_color_choice_instructions
        instruct_2 = instruct.show_forced_motion_choice_instructions_2

    logger.info("\nSTEP 10A2b: Inhibition forced order — first task")
    if ctx.should_run("10a2b"):
        instruct_1(inhibition_config, image_paths)
        # Calibrate at the start of the first forced-choice inhibition set.
        instruct.show_pre_calibration_prompt(ctx)
        run_section_calibration(ctx)
        ForcedChoiceBlock(ctx, trial_1, inhibition_config).run(
            list_prefix + "forced_selection.csv", f"{trial_1}_forcedChoice",
            step_label=f"10A2b - forced {trial_1}")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    logger.info("\nSTEP 10A2c: Inhibition forced order — second task")
    if ctx.should_run("10a2c"):
        instruct_2(inhibition_config, image_paths)
        ForcedChoiceBlock(ctx, trial_2, inhibition_config).run(
            list_prefix + "forced_selection.csv", f"{trial_2}_forcedChoice",
            step_label=f"10A2c - forced {trial_2}")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    logger.info("\nSTEP 10A3: Inhibition baseline free choice")
    if ctx.should_run("10a3"):
        instruct.show_baseline_free_choice_instructions(inhibition_config, image_paths)
        FreeChoiceBlock(ctx, inhibition_config, 'baseline').run(
            list_prefix + "baseline.csv", "baseline",
            step_label="10A3 - baseline free choice")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    ################################################################
    # STEP 10: MAIN EXPERIMENT
    # Part B: Task Switching
    ################################################################
    logger.info("\nPart B: Task Switching")

    # STEP 10B0: Task Switching — Mission Intro (Booster Ray / Space Station)
    logger.info("\nSTEP 10B0: Task Switching mission intro")
    if ctx.should_run("10b0"):
        instruct.show_TS_mission_intro(switch_config, image_paths)
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10B1: Task Switching Practice: COLOR
    logger.info("\nSTEP 10B1: Task Switching practice — color (repeats until 4 correct)")
    if ctx.should_run("10b1"):
        instruct.show_TS_intro_practice_instructions(image_paths)
        SwitchPracticeBlock(ctx, switch_config).run_until_passed(
            list_prefix + "color_practice_trials.csv", "color_practice_switch",
            step_label="10B1 - switch practice color")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10B2: Task Switching Practice: SHAPE
    logger.info("\nSTEP 10B2: Task Switching practice — shape (repeats until 4 correct)")
    if ctx.should_run("10b2"):
        instruct.show_TS_shape_practice_instructions(image_paths)
        SwitchPracticeBlock(ctx, switch_config).run_until_passed(
            list_prefix + "shape_practice_trials.csv", "shape_practice_switch",
            step_label="10B2 - switch practice shape")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10B3: Task Switching Practice: MIXED
    logger.info("\nSTEP 10B3: Task Switching practice — mixed (repeats until 4 correct)")
    if ctx.should_run("10b3"):
        instruct.show_TS_mixed_practice_instructions_1(image_paths)
        SwitchPracticeBlock(ctx, switch_config).run_until_passed(
            list_prefix + "mixed_practice_trials.csv", "mixed_practice_switch",
            step_label="10B3 - switch practice mixed")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10B4: Task Switching Familiarization
    logger.info("\nSTEP 10B4: Task Switching Familiarization")
    if ctx.should_run("10b4"):
        instruct.show_TS_mixed_practice_instructions_2(switch_config, image_paths)
        forced_order = random.randint(1, 2)
        logger.debug("Familiarization forced order = %d", forced_order)

        if forced_order == 1:
            block_sequence = [
                ("block1", "low_demand",  "familiarization_set1.csv", instruct.show_low_familiarization_instruction_1),
                ("block1", "high_demand", "familiarization_set2.csv", instruct.show_high_familiarization_instruction_1),
                ("block2", "low_demand",  "familiarization_set1.csv", instruct.show_low_familiarization_instruction_1),
                ("block2", "high_demand", "familiarization_set2.csv", instruct.show_high_familiarization_instruction_1),
            ]
        else:
            block_sequence = [
                ("block1", "high_demand", "familiarization_set1.csv", instruct.show_high_familiarization_instruction_1),
                ("block1", "low_demand",  "familiarization_set2.csv", instruct.show_low_familiarization_instruction_1),
                ("block2", "high_demand", "familiarization_set1.csv", instruct.show_high_familiarization_instruction_1),
                ("block2", "low_demand",  "familiarization_set2.csv", instruct.show_low_familiarization_instruction_1),
            ]

        for letter, (block, task, csv, show_instruct) in zip('abcd', block_sequence):
            step_id = f"10b4{letter}"
            logger.info("\n  STEP %s: Familiarization %s — %s", step_id, block, task)
            if ctx.should_run(step_id):
                show_instruct(switch_config, image_paths)
                AutoSwitchBlock(ctx, block, forced_order, task, switch_config).run(
                    list_prefix + csv, f"{task}_{forced_order}_{block}_automatic_switch",
                    step_label=f"{step_id} - familiarization {block} {task}")
                logger.info("    Complete")
            else:
                logger.info("    Stage skipped")

        logger.info("  10B4 complete")
    else:
        logger.info("  Stage skipped")

    # STEP 10B5: Task Switching Baseline Free Choice
    logger.info("\nSTEP 10B5: Task Switching Baseline Free Choice")
    if ctx.should_run("10b5"):
        instruct.show_TS_free_choice_trial_instructions(switch_config, image_paths)
        FreeSwitchBlock(ctx, switch_config, "baseline").run(
            list_prefix + "baseline_switch.csv", "baseline_switch",
            step_label="10B5 - switch baseline free choice")
        instruct.show_break_screen(image_paths)
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    ################################################################
    # TRAINING PHASE
    ################################################################
    logger.info("\n" + "=" * 60)
    logger.info("TRAINING PHASE")
    logger.info("=" * 60)

    # STEP 11a: Reward Training
    logger.info("\nSTEP 11a: Reward Training")
    if ctx.should_run("11a"):
        instruct.show_reward_training_instructions(inhibition_config, image_paths)
        instruct.show_pre_calibration_prompt(ctx)
        run_section_calibration(ctx)
        TrainingBlock(ctx, inhibition_config, image_paths).run(
            list_prefix + "training.csv", "training",
            step_label="11a - reward training")
        logger.info("  Complete")
    else:
        logger.info("  Stage skipped")

    ################################################################
    # POST-TRAINING TEST PHASE
    ################################################################
    logger.info("\n" + "=" * 60)
    logger.info("POST-TRAINING TEST PHASE")
    logger.info("=" * 60)

    # STEP 11b: Response Inhibition Post-Training Test
    logger.info("\nSTEP 11b: Response Inhibition Post-Training Test")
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

    # STEP 11c: Task-Switching Post-Training Test
    logger.info("\nSTEP 11c: Task-Switching Post-Training Test")
    if ctx.should_run("11c"):
        instruct.show_TS_post_training_instructions(switch_config, image_paths)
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
    logger.info("SUCCESS: Main experiment completed successfully!")
    logger.info("=" * 60)

    instruct.show_end_instructions(image_paths)
    logger.info("Experiment finished — participant dismissed")

################################################################
# ERROR HANDLING AND CLEANUP
################################################################

except SystemExit as e:
    # User clicked "Quit and Shutdown" in calibration interface
    logger.warning("Shutdown requested: %s", e)
    should_quit = True

except KeyboardInterrupt:
    # User pressed Escape key during experiment
    logger.warning("Experiment interrupted by user (Escape / KeyboardInterrupt)")

except Exception as e:
    # Unexpected error occurred
    logger.error("Experiment error: %s", e)
    logger.error("See traceback above. Check README.md troubleshooting section.")
    raise  # Re-raise to see full error traceback

finally:
    # ALWAYS run cleanup, even if errors occurred
    logger.info("\n" + "=" * 60)
    logger.info("CLEANING UP...")
    logger.info("=" * 60)


    handle_experiment_cleanup(
        eyetracker=eyetracker,
        win_gui=win_gui,
        win_stim=win_stim,
        dataFile=eyna_data_file,
        should_quit=should_quit,
    )

    logger.info("Experiment session complete. Data saved to ../data/")
