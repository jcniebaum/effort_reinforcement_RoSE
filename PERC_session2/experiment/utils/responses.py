"""Mouse- and keyboard-driven response selection for grid layouts.

Both handlers share the same 2x4 grid geometry, highlight rectangle, and green
selection-feedback box. `BaseResponseHandler` holds that shared code; subclasses
add the input-specific logic (hover+click for mouse, arrows+enter for keyboard).
"""

from typing import Tuple

from psychopy import core, event, visual


class BaseResponseHandler:
    """Shared region math + visual feedback for response handlers."""

    def __init__(
        self,
        win,
        response_regions=None,
        highlight_color=(0, 0, 255),
        highlight_width=7,
        feedback_duration=0.5,
        grid_position=(0, -200/1080),
    ):
        self.win = win
        self.highlight_color = highlight_color
        self.highlight_width = highlight_width
        self.feedback_duration = feedback_duration
        self.grid_position = grid_position

        # Default layout is a 2x4 grid if no regions given
        self.response_regions = response_regions or self._create_default_regions()

        self.selected_option = None
        self.selection_made = False

        self.highlight_rect = visual.Rect(
            win=win,
            lineColor=highlight_color,
            colorSpace='rgb255',
            lineWidth=highlight_width,
            fillColor=None,
            opacity=1,
        )
        self.selection_feedback = visual.Rect(
            win=win,
            lineColor=(0, 255, 0),  # Green
            colorSpace='rgb255',
            lineWidth=highlight_width + 2,
            fillColor=None,
            opacity=1.0,
        )

    def _create_default_regions(self):
        """Default 2x4 grid using measured dimensions."""
        return self._create_grid_regions(rows=2, cols=4)

    def _create_grid_regions(self, rows, cols, dimensions=None):
        """Return a list of (x, y, w, h) region tuples for a rows×cols grid."""
        grid_width, grid_height = dimensions if dimensions else (765/1080, 315/1080)
        cell_width = grid_width / cols
        cell_height = grid_height / rows

        grid_center_x, grid_center_y = self.grid_position

        regions = []
        for row in range(rows):
            for col in range(cols):
                x = grid_center_x - grid_width / 2 + col * cell_width + cell_width / 2
                y = grid_center_y + grid_height / 2 - row * cell_height - cell_height / 2
                regions.append((x, y, cell_width, cell_height))
        return regions

    def show_selection_feedback(self, selected_option):
        """Draw a green rectangle around the chosen option."""
        if selected_option < len(self.response_regions):
            region = self.response_regions[selected_option]
            self.selection_feedback.pos = (region[0], region[1])
            self.selection_feedback.size = (region[2], region[3])
            self.selection_feedback.draw()


################################################################
# MOUSE HANDLER
################################################################

class MouseResponseHandler(BaseResponseHandler):
    """Mouse-driven selection: hover highlights an option, left-click selects it."""

    def __init__(
        self,
        win,
        response_regions=None,
        highlight_color=(0, 0, 255),
        highlight_width=7,
        feedback_duration=0.5,
        grid_position=(0, -200/1080),
    ):
        super().__init__(
            win, response_regions, highlight_color, highlight_width,
            feedback_duration, grid_position,
        )
        self.mouse = event.Mouse(win=win)
        self.current_hover = None

    def update_response_regions(self, response_layout):
        """Set regions from an explicit positions+size layout or a grid_size spec."""
        if 'positions' in response_layout and 'size' in response_layout:
            width, height = response_layout['size']
            self.response_regions = [
                (x, y, width, height) for x, y in response_layout['positions']
            ]
        elif 'grid_size' in response_layout:
            rows, cols = response_layout['grid_size']
            dimensions = response_layout.get('dimensions', None)
            self.response_regions = self._create_grid_regions(rows, cols, dimensions)

    def point_in_region(self, pos, region):
        x, y = pos
        rx, ry, rw, rh = region
        return (rx - rw / 2 <= x <= rx + rw / 2 and
                ry - rh / 2 <= y <= ry + rh / 2)

    def get_hovered_option(self):
        mouse_pos = self.mouse.getPos()
        for i, region in enumerate(self.response_regions):
            if self.point_in_region(mouse_pos, region):
                return i
        return None

    def update_hover_state(self):
        """Move the highlight rectangle to whichever option the mouse is over."""
        hovered = self.get_hovered_option()

        if hovered != self.current_hover:
            self.current_hover = hovered
            if hovered is not None:
                region = self.response_regions[hovered]
                self.highlight_rect.pos = (region[0], region[1])
                self.highlight_rect.size = (region[2], region[3])

    def draw_debug_regions(self):
        """Overlay semi-transparent red boxes on every region (for debugging positioning)."""
        debug_rect = visual.Rect(
            win=self.win,
            lineColor=(255, 0, 0),
            colorSpace='rgb255',
            lineWidth=2,
            fillColor=(255, 0, 0),
            opacity=0.3,
        )
        for i, region in enumerate(self.response_regions):
            debug_rect.pos = (region[0], region[1])
            debug_rect.size = (region[2], region[3])
            debug_rect.draw()
            region_text = visual.TextStim(
                win=self.win, text=str(i),
                pos=(region[0], region[1]), height=20/1080, color='white',
            )
            region_text.draw()

    def draw_highlights(self):
        if self.current_hover is not None:
            self.highlight_rect.draw()

    def check_selection(self):
        """Return the selected option index on left-click, else None."""
        if self.mouse.getPressed()[0]:
            if self.current_hover is not None:
                self.selected_option = self.current_hover
                self.selection_made = True
                return self.selected_option
        return None

    def wait_for_selection(
        self,
        response_stim,
        max_wait_time=None,
        allow_keyboard_override=True,
    ):
        """
        Wait for user to make a selection with mouse (or keyboard space/return).

        Returns:
            dict with keys 'option', 'reaction_time', 'selection_type'.
            selection_type is 'mouse', 'keyboard' (override), or 'timeout'.
        """
        start_time = core.getTime()
        self.selection_made = False
        self.selected_option = None

        # Clear stale mouse/keyboard events
        self.mouse.getPressed()
        event.clearEvents('mouse')
        event.clearEvents('keyboard')

        while not self.selection_made:
            if max_wait_time and (core.getTime() - start_time) > max_wait_time:
                break

            self.update_hover_state()

            response_stim.draw()
            self.draw_highlights()
            self.win.flip()

            selected = self.check_selection()
            if selected is not None:
                # Hold the green feedback box for feedback_duration
                for _ in range(int(self.feedback_duration * 60)):
                    response_stim.draw()
                    self.show_selection_feedback(selected)
                    self.win.flip()

                return {
                    'option': selected,
                    'reaction_time': core.getTime() - start_time,
                    'selection_type': 'mouse',
                }

            if allow_keyboard_override:
                keys = event.getKeys(['space', 'return', 'escape'])
                if 'escape' in keys:
                    raise KeyboardInterrupt("User requested experiment stop")
                elif 'space' in keys or 'return' in keys:
                    return {
                        'option': -1,  # keyboard override
                        'reaction_time': core.getTime() - start_time,
                        'selection_type': 'keyboard',
                    }

        return {
            'option': None,
            'reaction_time': core.getTime() - start_time,
            'selection_type': 'timeout',
        }

    def reset(self):
        self.current_hover = None
        self.selected_option = None
        self.selection_made = False
        self.mouse.getPressed()
        event.clearEvents('mouse')
        event.clearEvents('keyboard')


################################################################
# KEYBOARD HANDLER
################################################################

class KeyboardResponseHandler(BaseResponseHandler):
    """Arrow-key navigation over a grid; Enter confirms the current selection."""

    def __init__(
        self,
        win,
        response_regions=None,
        highlight_color=(0, 0, 255),
        highlight_width=7,
        feedback_duration=0.5,
        grid_position=(0, -200/1080),
        n_cols=4,
    ):
        super().__init__(
            win, response_regions, highlight_color, highlight_width,
            feedback_duration, grid_position,
        )
        # n_cols drives up/down navigation step size
        self.n_cols = n_cols
        self.current_selection = 0

    def update_response_regions(self, response_layout):
        if 'grid_size' in response_layout:
            rows, cols = response_layout['grid_size']
            self.n_cols = cols
            dimensions = response_layout.get('dimensions', None)
            self.response_regions = self._create_grid_regions(rows, cols, dimensions)

    def draw_highlights(self):
        if self.current_selection is not None and self.current_selection < len(self.response_regions):
            region = self.response_regions[self.current_selection]
            self.highlight_rect.pos = (region[0], region[1])
            self.highlight_rect.size = (region[2], region[3])
            self.highlight_rect.draw()

    def wait_for_selection(
        self,
        response_stim,
        max_wait_time=None,
        allow_keyboard_override=True,  # accepted for API parity with mouse handler
    ):
        """
        Wait for user to make a selection with arrow keys and enter.

        Returns:
            dict with keys 'option', 'reaction_time', 'selection_type'.
            selection_type is 'keyboard' or 'timeout'.
        """
        start_time = core.getTime()
        self.selection_made = False
        self.current_selection = 0
        n_options = len(self.response_regions)

        event.clearEvents('keyboard')

        while not self.selection_made:
            if max_wait_time and (core.getTime() - start_time) > max_wait_time:
                break

            response_stim.draw()
            self.draw_highlights()
            self.win.flip()

            keys = event.getKeys(['left', 'right', 'up', 'down', 'return', 'escape'])

            for key in keys:
                if key == 'escape':
                    raise KeyboardInterrupt("User requested experiment stop")
                elif key == 'right':
                    self.current_selection = (self.current_selection + 1) % n_options
                elif key == 'left':
                    self.current_selection = (self.current_selection - 1) % n_options
                elif key == 'down':
                    new_sel = self.current_selection + self.n_cols
                    if new_sel < n_options:
                        self.current_selection = new_sel
                elif key == 'up':
                    new_sel = self.current_selection - self.n_cols
                    if new_sel >= 0:
                        self.current_selection = new_sel
                elif key == 'return':
                    self.selection_made = True
                    self.selected_option = self.current_selection

                    # Hold the green feedback box for feedback_duration
                    for _ in range(int(self.feedback_duration * 60)):
                        response_stim.draw()
                        self.show_selection_feedback(self.selected_option)
                        self.win.flip()

                    return {
                        'option': self.selected_option,
                        'reaction_time': core.getTime() - start_time,
                        'selection_type': 'keyboard',
                    }

        return {
            'option': None,
            'reaction_time': core.getTime() - start_time,
            'selection_type': 'timeout',
        }

    def reset(self):
        self.current_selection = 0
        self.selected_option = None
        self.selection_made = False
        event.clearEvents('keyboard')


################################################################
# FACTORY
################################################################

def create_response_handler(
    win: visual.Window,
    response_type: str = 'grid_2x4',
    grid_position: Tuple[float, float] = (0, 273/1080),
    grid_dimensions: Tuple[float, float] = (765/1080, 315/1080),
) -> KeyboardResponseHandler:
    """
    Build a keyboard response handler with a predefined grid layout.

    response_type options:
      - 'grid_2x4' (default): 2 rows × 4 columns = 8 options
      - 'grid_1x8':           1 row  × 8 columns = 8 options
      - 'grid_2x2':           2 rows × 2 columns = 4 options
    """
    grid_sizes = {
        'grid_2x4': (2, 4),
        'grid_1x8': (1, 8),
        'grid_2x2': (2, 2),
    }
    rows, cols = grid_sizes.get(response_type, (2, 4))
    layout = {'grid_size': (rows, cols), 'dimensions': grid_dimensions}

    handler = KeyboardResponseHandler(win, grid_position=grid_position)
    handler.grid_dimensions = grid_dimensions
    handler.update_response_regions(layout)
    return handler
