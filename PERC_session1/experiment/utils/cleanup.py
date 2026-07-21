"""Ordered shutdown: eyetracker, PsychoPy objects, GC, windows, data file."""

import logging
from typing import Any, Optional, TextIO

from psychopy import core, visual


def handle_experiment_cleanup(
    eyetracker: Optional[Any] = None,
    win_gui: Optional[visual.Window] = None,
    win_stim: Optional[visual.Window] = None,
    dataFile: Optional[TextIO] = None,
    should_quit: bool = False,
) -> None:
    """Centralized cleanup function for unified approach (handles both modes)."""
    print("Experiment completed. Starting cleanup sequence...")

    # Eyetracker cleanup (handles its own mode internally)
    if eyetracker:
        # Safe no-op in behavioral mode.
        if hasattr(eyetracker, "is_recording") and eyetracker.is_recording:
            print("Stopping any ongoing recording...")
            eyetracker.stop_recording()

        print("Closing eyetracker...")
        eyetracker.close()

    # OpenGL texture cleanup must happen in the thread that owns the context,
    # before windows close.
    try:
        from eyna.psychopy_registry import PsychoPyObjectRegistry
        print("Cleaning up registered PsychoPy objects...")
        PsychoPyObjectRegistry.get().cleanup_all()
    except ImportError:
        pass

    import gc
    gc.collect()

    print("Closing windows and files...")

    # Suppress harmless PsychoPy timing warnings during cleanup
    logging.getLogger('psychopy').setLevel(logging.ERROR)

    if win_stim:
        win_stim.close()
    if win_gui:
        win_gui.close()
    if dataFile:
        dataFile.close()

    print("Cleanup complete.")

    if should_quit:
        print("Exiting program...")
        core.quit()
