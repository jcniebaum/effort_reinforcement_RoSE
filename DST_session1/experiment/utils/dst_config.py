"""
DST Experiment Configuration
=============================

InhibitionConfig and SwitchConfig hold all the per-participant settings for the
response-inhibition and task-switching phases respectively.

Why dataclasses instead of dicts?
- IDE autocomplete: type `cfg.` and see every valid field
- Typos fail at class-definition time (AttributeError), not buried in a trial
- `@dataclass` is stdlib — no extra dependencies

Builder functions
-----------------
`build_inhibition_config()` and `build_switch_config()` implement the same
counterbalancing logic that was previously in `dst_utils.get_inhibition_config()`
and `dst_utils.get_switch_config()`.  The old names are kept as thin wrappers so
callers do not need to change.

Utility functions
-----------------
`get_color()`, `get_direction()`, and `calculate_median_correct_response_time()`
live here because they are pure functions with no PsychoPy/window dependencies.
"""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------ #
# Config dataclasses                                                   #
# ------------------------------------------------------------------ #

@dataclass
class InhibitionConfig:
    """Per-participant settings for the response-inhibition phase."""
    participant_id: str
    iteration: int              # 1–4, cycles every 4 participants
    direction_task_image: str   # path to the image that cues the motion task
    direction_text: str         # display name shown in instructions
    color_task_image: str       # path to the image that cues the color task
    color_text: str             # display name shown in instructions
    color_side: str             # 'left' or 'right'
    left_task_image: str        # ship shown on the left side of the screen
    left_task_type: str         # 'motion' or 'color'
    right_task_image: str       # ship shown on the right side of the screen
    right_task_type: str        # 'motion' or 'color'


@dataclass
class SwitchConfig:
    """Per-participant settings for the task-switching phase."""
    participant_id: str
    iteration: int              # 1–4, cycles every 4 participants
    high_image_cue: str         # circled ship image used as the trial cue (center-screen during trials)
    high_image: str             # bare ship image used in instruction screens
    high_text: str              # display name for high-demand task
    high_side: str              # 'left' or 'right'
    low_image_cue: str          # circled ship image used as the trial cue
    low_image: str              # bare ship image used in instruction screens
    low_text: str               # display name for low-demand task
    low_side: str               # 'left' or 'right'
    left_image_cue: str         # circled cue image of whichever ship is on the left (follows counterbalancing)
    left_task_type: str         # 'high_demand' or 'low_demand'
    left_image: str             # bare ship image on the left (for instruction screens)
    right_image_cue: str        # circled cue image of whichever ship is on the right
    right_task_type: str        # 'high_demand' or 'low_demand'
    right_image: str            # bare ship image on the right (for instruction screens)


# ------------------------------------------------------------------ #
# Builder functions                                                    #
# ------------------------------------------------------------------ #

def build_inhibition_config(participant_id: str) -> InhibitionConfig:
    """
    Return an InhibitionConfig for the given participant.

    Counterbalancing cycles every 4 participants:
      iter 1 & 3 → flying saucer = motion task; spaceship = color task
      iter 2 & 4 → reversed
      iter 1 & 2 → motion task on left; iter 3 & 4 → motion task on right
    """
    iteration = ((int(participant_id) - 1) % 4) + 1

    if iteration == 1:
        direction_image = 'stimuli/images/flying_saucer.png'
        direction_label = "Flying Saucer"
        direction_side = 'left'
        color_image = 'stimuli/images/spaceship.png'
        color_label = "Starship Cruiser"

    elif iteration == 2:
        direction_image = 'stimuli/images/spaceship.png'
        direction_label = "Starship Cruiser"
        direction_side = 'left'
        color_image = 'stimuli/images/flying_saucer.png'
        color_label = "Flying Saucer"

    elif iteration == 3:
        direction_image = 'stimuli/images/flying_saucer.png'
        direction_label = "Flying Saucer"
        direction_side = 'right'
        color_image = 'stimuli/images/spaceship.png'
        color_label = "Starship Cruiser"

    else:  # iteration 4
        direction_image = 'stimuli/images/spaceship.png'
        direction_label = "Starship Cruiser"
        direction_side = 'right'
        color_image = 'stimuli/images/flying_saucer.png'
        color_label = "Flying Saucer"

    color_side = 'right' if direction_side == 'left' else 'left'

    if direction_side == 'left':
        left_task_image, left_task_type   = direction_image, 'motion'
        right_task_image, right_task_type = color_image,     'color'
    else:
        left_task_image, left_task_type   = color_image,     'color'
        right_task_image, right_task_type = direction_image, 'motion'

    config = InhibitionConfig(
        participant_id=str(participant_id),
        iteration=iteration,
        direction_task_image=direction_image,
        direction_text=direction_label,
        color_task_image=color_image,
        color_text=color_label,
        color_side=color_side,
        left_task_image=left_task_image,
        left_task_type=left_task_type,
        right_task_image=right_task_image,
        right_task_type=right_task_type,
    )
    logger.debug("InhibitionConfig: iteration=%d, direction_side=%s", iteration, direction_side)
    return config


def build_switch_config(participant_id: str) -> SwitchConfig:
    """
    Return a SwitchConfig for the given participant.

    Counterbalancing cycles every 4 participants (same scheme as inhibition).
    """
    iteration = ((int(participant_id) - 1) % 4) + 1

    if iteration == 1:
        high_image_cue = 'stimuli/images/booster_ray_cue.png'
        high_text = "Booster Ray"
        high_side = 'left'
        low_image_cue = 'stimuli/images/space_station_cue.png'
        low_text = "Space Station"

    elif iteration == 2:
        high_image_cue = 'stimuli/images/space_station_cue.png'
        high_text = "Space Station"
        high_side = 'left'
        low_image_cue = 'stimuli/images/booster_ray_cue.png'
        low_text = "Booster Ray"

    elif iteration == 3:
        high_image_cue = 'stimuli/images/booster_ray_cue.png'
        high_text = "Booster Ray"
        high_side = 'right'
        low_image_cue = 'stimuli/images/space_station_cue.png'
        low_text = "Space Station"

    else:  # iteration 4
        high_image_cue = 'stimuli/images/space_station_cue.png'
        high_text = "Space Station"
        high_side = 'right'
        low_image_cue = 'stimuli/images/booster_ray_cue.png'
        low_text = "Booster Ray"

    # Bare (no-circle) variants used in instruction screens.
    # MUST follow high_image_cue/low_image_cue — not hardcoded — because
    # counterbalancing swaps which ship is high vs low demand per participant.
    _cue_to_bare = {
        'stimuli/images/booster_ray_cue.png':   'stimuli/images/booster_ray.png',
        'stimuli/images/space_station_cue.png': 'stimuli/images/space_station.png',
    }
    high_image = _cue_to_bare[high_image_cue]
    low_image  = _cue_to_bare[low_image_cue]

    low_side = 'right' if high_side == 'left' else 'left'

    if high_side == 'left':
        left_image_cue,  left_task_type  = high_image_cue, 'high_demand'
        left_image                       = high_image
        right_image_cue, right_task_type = low_image_cue,  'low_demand'
        right_image                      = low_image
    else:
        left_image_cue,  left_task_type  = low_image_cue,  'low_demand'
        left_image                       = low_image
        right_image_cue, right_task_type = high_image_cue, 'high_demand'
        right_image                      = high_image

    config = SwitchConfig(
        participant_id=str(participant_id),
        iteration=iteration,
        high_image_cue=high_image_cue,
        high_image=high_image,
        high_text=high_text,
        high_side=high_side,
        low_image_cue=low_image_cue,
        low_image=low_image,
        low_text=low_text,
        low_side=low_side,
        left_image_cue=left_image_cue,
        left_task_type=left_task_type,
        left_image=left_image,
        right_image_cue=right_image_cue,
        right_task_type=right_task_type,
        right_image=right_image,
    )
    logger.debug("SwitchConfig: iteration=%d, high_side=%s", iteration, high_side)
    return config


def get_image_paths() -> dict:
    """Returns all image file paths used in the experiment."""
    return {
        # Common images
        'standard_background': "stimuli/images/space_background.png",
        'dot_example':         "stimuli/images/dot_task_example.png",
        'reward_aliens':       "stimuli/images/reward_aliens_background.png",
        'space_treasure_example': "stimuli/images/5treasure_notext.png",
        'incorrect':           "stimuli/images/no_reward.png",
        # Note: high_image_cue/high_image and low_image_cue/low_image are on SwitchConfig
        # (not here) because they depend on counterbalancing — which ship is high vs low
        # varies per participant.
        'left_key_inhibition': "stimuli/images/left_key_reminder_inhibition.png",
        'right_key_inhibition':"stimuli/images/right_key_reminder_inhibition.png",
        # Task-switching images
        'orange_stims':    'stimuli/images/orange_stims.png',
        'blue_stims':      'stimuli/images/blue_stims.png',
        'color_rule_cue':  'stimuli/images/color_rule_cue.png',
        'shape_rule_cue':  'stimuli/images/shape_rule_cue.png',
        'left_key_switch': 'stimuli/images/blue_planet.png',
        'right_key_switch':'stimuli/images/orange_rocket.png',
    }


# Backward-compatible wrappers — old callers pass image_paths but it was only
# ever written to (never read back), so we accept and ignore it here.
def get_inhibition_config(participant_id, image_paths=None) -> InhibitionConfig:
    return build_inhibition_config(participant_id)


def get_switch_config(participant_id, image_paths=None) -> SwitchConfig:
    return build_switch_config(participant_id)


# ------------------------------------------------------------------ #
# Stimulus mapping helpers                                             #
# ------------------------------------------------------------------ #

# NOTE: These live here because they are pure data-mapping functions.
# Display constants (dot speed, ship size, etc.) stay in display_utils.py
# alongside the PsychoPy code that uses them.

def get_color(color_name: str) -> list:
    """Map a color name from the CSV to a PsychoPy RGB [-1, 1] triplet."""
    # NOTE: Orange is tricky — varies by monitor calibration.
    colors = {
        'yellow': [ 1.0,   1.0,  -1.0],   # [255, 255,   0]
        'orange': [ 0.952, 0.02, -1.0],   # [249, 130,   0]
        'purple': [ 0.0,  -1.0,   0.0],   # [127,   0, 127]
        'blue':   [-1.0,  -1.0,   1.0],   # [  0,   0, 255]
    }
    result = colors.get(color_name.lower())
    if result is None:
        logger.warning("Unknown color '%s', defaulting to white", color_name)
        return [1.0, 1.0, 1.0]
    return result


def get_direction(direction_name: str) -> int:
    """Map a direction string from the CSV to a PsychoPy dot-motion angle (degrees)."""
    directions = {'left': 180, 'right': 0}
    result = directions.get(direction_name.lower())
    if result is None:
        logger.warning("Unknown direction '%s', defaulting to right (0°)", direction_name)
        return 0
    return result


def calculate_median_correct_response_time(trial_data_list: list):
    """
    Return the median response time across all correct trials.
    Returns None if there are no correct trials.
    """
    correct_rts = [
        t['dot_task_response_time']
        for t in trial_data_list
        if t['dot_task_correct']
    ]
    if not correct_rts:
        return None
    correct_rts.sort()
    mid = len(correct_rts) // 2
    if len(correct_rts) % 2 == 0:
        return (correct_rts[mid - 1] + correct_rts[mid]) / 2.0
    return correct_rts[mid]
