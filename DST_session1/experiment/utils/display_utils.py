"""
Display Utilities
=================

Named constants and shared visual helpers for the DST experiment.

Constants live here (not in constants.py) because they describe how things
look on screen, not timing.  Keeping them next to the code that uses them
makes it obvious what each value controls.

To change dot speed experiment-wide, edit DOT_SPEED once here.
"""

import logging
from psychopy import visual
from . import general_utils   # accessed as general_utils.win_stim so we get the live value, not the None at import time

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
# Dot-motion stimulus constants                                        #
# ------------------------------------------------------------------ #

DOT_SPEED      = 4.5/1080   # height-units/frame — uniform across all trial types
DOT_SIZE       = 12       # dot diameter in pixels (DotStim.dotSize is always px)
DOT_FIELD_SIZE = 600/1080 # diameter of the dot field in height units

# ------------------------------------------------------------------ #
# Ship / task-cue image constants                                      #
# ------------------------------------------------------------------ #

SHIP_SIZE       = (250/1080, 250/1080)   # inhibition task cue and choice ships
SHIP_LEFT_POS   = (-250/1080, 0)
SHIP_RIGHT_POS  = ( 250/1080, 0)

SWITCH_ITEM_SIZE      = (300/1080, 300/1080)   # switch task ship indicators and trial stimuli
SWITCH_SHIP_LEFT_POS  = (-250/1080, 0)
SWITCH_SHIP_RIGHT_POS = ( 250/1080, 0)

# ------------------------------------------------------------------ #
# Feedback constants                                                   #
# ------------------------------------------------------------------ #

FEEDBACK_HEIGHT = 150/1080   # height of the ✓ / X feedback text in height units


# ------------------------------------------------------------------ #
# Key reminder stims — inhibition task                                 #
# (arrows showing left/right keys; coloured circles showing task cues)
# ------------------------------------------------------------------ #

_key_reminder_stims = None


def init_key_reminders(image_paths):
    """Create and cache the inhibition-task key-reminder stimuli.

    Call once after the window is ready, before any inhibition trials.
    """
    global _key_reminder_stims
    _key_reminder_stims = {
        'left': visual.ImageStim(
            general_utils.win_stim, image=image_paths['left_key_inhibition'],
            size=(180/1080, 160/1080), pos=(-425/1080, -400/1080),
        ),
        'right': visual.ImageStim(
            general_utils.win_stim, image=image_paths['right_key_inhibition'],
            size=(180/1080, 160/1080), pos=(425/1080, -400/1080),
        ),
    }
    logger.debug("Inhibition key reminders initialised")


def draw_key_reminders():
    """Draw the inhibition-task key reminders onto win_stim."""
    for stim in _key_reminder_stims.values():
        stim.draw()


# ------------------------------------------------------------------ #
# Key reminder stims — switch task                                     #
# (planet / rocket images showing which key maps to which task)       #
# ------------------------------------------------------------------ #

_key_reminder_switch_stims = None


def init_key_reminders_switch(image_paths):
    """Create and cache the switch-task key-reminder stimuli.

    Call once after the window is ready, before any switch trials.
    """
    global _key_reminder_switch_stims
    _key_reminder_switch_stims = {
        'right': visual.ImageStim(
            general_utils.win_stim, image=image_paths['right_key_switch'],
            size=(85/1080, 150/1080), pos=(400/1080, -400/1080),
        ),
        'left': visual.ImageStim(
            general_utils.win_stim, image=image_paths['left_key_switch'],
            size=(150/1080, 150/1080), pos=(-400/1080, -400/1080),
        ),
    }
    logger.debug("Switch key reminders initialised")


def draw_key_reminders_switch(image_paths=None):
    """Draw the switch-task key reminders onto win_stim."""
    for stim in _key_reminder_switch_stims.values():
        stim.draw()
