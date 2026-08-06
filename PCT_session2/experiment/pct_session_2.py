from psychopy_compat import visual, core, event, gui, ExperimentQuit
import os
import random
import pandas as pd
import datetime

# --- Directory layout (resolved relative to THIS file, not the launch dir) ---
# PCT_session2/
#   run_experiment.bash
#   data/            <- CSV output is written here automatically
#   docs/
#   experiment/      <- this file lives here
#       pct_session_2.py, psychopy_compat.py
#       lists/       <- puzzles.csv
#       stimuli/     <- puzzle_pieces/ and puzzles/ (image folders)
_EXPERIMENT_DIR = os.path.dirname(os.path.abspath(__file__))   # .../experiment
_PROJECT_DIR    = os.path.dirname(_EXPERIMENT_DIR)              # .../PCT_session2
_STIMULI_DIR    = os.path.join(_EXPERIMENT_DIR, 'stimuli')
_LISTS_DIR      = os.path.join(_EXPERIMENT_DIR, 'lists')
_DATA_DIR       = os.path.join(_PROJECT_DIR, 'data')

# Ensure the data folder exists, then run from inside stimuli/ so that every
# image path used below ("puzzle_pieces/..", "puzzles/..") resolves correctly
# whether it is hard-coded here or read from puzzles.csv.
os.makedirs(_DATA_DIR, exist_ok=True)
os.chdir(_STIMULI_DIR)

# Normalization mapping: (canonical_key, orientation) -> normalized_key
NORMALIZE = {
    ('green_top_left', 90): 'green_top_right',
    ('green_top_right', 90): 'green_bottom_right',
    ('green_bottom_right', 90): 'green_bottom_left',
    ('green_bottom_left', 90): 'green_top_left',
    ('green_top_left', 180): 'green_bottom_right',
    ('green_top_right', 180): 'green_bottom_left',
    ('green_bottom_right', 180): 'green_top_left',
    ('green_bottom_left', 180): 'green_top_right',
    ('green_top_left', 270): 'green_bottom_left',
    ('green_top_right', 270): 'green_top_left',
    ('green_bottom_right', 270): 'green_top_right',
    ('green_bottom_left', 270): 'green_bottom_right'
}

countdown_time = 45


def _unique_path(base_name):
    """Return a path in the data dir that does not already exist.

    Given a base file name (without extension), returns '<base>.csv' if that is
    free, otherwise '<base>_run2.csv', '<base>_run3.csv', and so on. This makes
    it impossible for a new run to overwrite an earlier participant's file, even
    if the same participant ID is used again on the same day.
    """
    candidate = os.path.join(_DATA_DIR, base_name + '.csv')
    if not os.path.exists(candidate):
        return candidate
    i = 2
    while True:
        candidate = os.path.join(_DATA_DIR, f"{base_name}_run{i}.csv")
        if not os.path.exists(candidate):
            return candidate
        i += 1


class PuzzleGame:
    def __init__(self, puzzles, win_size=(1900, 1080), grid_size=(3, 3),
                 piece_size=(100, 100), countdown=countdown_time):
        # — prompt for numeric participant ID —
        while True:
            dlg = gui.Dlg(title="Participant Info")
            dlg.addText('Enter participant ID (number):')
            dlg.addField('ID:', '')
            ok = dlg.show()
            if not ok:
                core.quit()
            try:
                self.participant_id = int(dlg.data[0])
                break
            except (ValueError, TypeError):
                err = gui.Dlg(title="Invalid ID")
                err.addText("Participant ID must be an integer. Please try again.")
                err.show()

        self.experiment_date = datetime.datetime.now().strftime("%Y-%m-%d")

        self.win_size = win_size
        self.win = visual.Window(size=self.win_size, units='pix',
                                 color=[0.7, 0.7, 0.7], fullscr=True)
        self.puzzles = puzzles
        self.current = 0
        self.grid_size = grid_size
        self.piece_size = piece_size
        self.countdown_time = countdown

        self.global_clock = core.Clock()
        self.results = []
        self._in_trial = False   # True only while a scored puzzle is on screen

        self.mouse = event.Mouse(win=self.win)
        self.dragged = None
        self.button_was_pressed = False
        self.rotate_was_pressed = False

        btn_w, btn_h = 300, 80
        margin = 50
        skip_x = self.win_size[0]/2 - btn_w/2 - margin
        skip_y = -self.win_size[1]/2 + btn_h/2 + margin
        complete_x, complete_y = skip_x, skip_y + btn_h + margin

        self.skip_button = visual.Rect(self.win, width=btn_w, height=btn_h,
                                       pos=(skip_x, skip_y),
                                       fillColor='white', lineColor='black')
        self.skip_text = visual.TextStim(
            self.win,
            text="Skip this puzzle and move on",
            pos=(skip_x, skip_y),
            font='Arial',
            height=24,
            color='black',
            bold=True,
            wrapWidth=btn_w-20
        )

        self.complete_button = visual.Rect(self.win, width=btn_w, height=btn_h,
                                           pos=(complete_x, complete_y),
                                           fillColor='white', lineColor='black')
        self.complete_text = visual.TextStim(
            self.win,
            text="I completed this puzzle",
            pos=(complete_x, complete_y),
            height=24,
            color='black',
            bold=True,
            wrapWidth=btn_w-20
        )

        self.timer_label_offset = (-150, -150)

        os.makedirs(_DATA_DIR, exist_ok=True)

        # Timer will be initialized later after instructions
        self.timer = None


    def load_puzzle(self):
        data = self.puzzles[self.current]
        self.trial_start = self.global_clock.getTime()
        self.click_order = []
        self.placement_order = []
        self.time_to_first_click = None
        self.time_to_first_placement = None
        self.time_last_placement = None
        self.end_reason = None

        self.piece_keys = data['piece_keys']
        self.answer_key = data.get('answer_key')   # list of 9 normalized names, or None
        self.solvable = data.get('solvable')        # True / False / None

        sol_size = 300
        sol_margin = 20
        sol_x = -self.win_size[0]/2 + sol_size/2 + sol_margin + 200
        sol_y = self.win_size[1]/2 - sol_size/2 - sol_margin - 200
        self.solution = visual.ImageStim(self.win, image=data['solution_path'],
                                         pos=(sol_x, sol_y), size=(sol_size, sol_size))

        cols, rows = self.grid_size
        pw, ph = self.piece_size
        grid_w, grid_h = cols*pw, rows*ph
        left = -grid_w/2 + pw/2
        top = grid_h/2 - ph/2
        self.grid_positions = [(left + i*pw, top - j*ph)
                               for j in range(rows) for i in range(cols)]

        margin = 20
        x_min, x_max = -grid_w/2, grid_w/2
        y_min = -self.win_size[1]/2 + ph/2 + margin
        y_max = -grid_h/2 - ph/2 - margin
        self.pieces = []
        for idx, path in enumerate(data['piece_paths']):
            x = random.uniform(x_min, x_max)
            y = random.uniform(y_min, y_max)
            stim = visual.ImageStim(self.win, image=path, pos=(x, y), size=self.piece_size, ori=0)
            stim.id = idx
            self.pieces.append(stim)

        # Always reset timer at the start of each puzzle
        self.timer = core.CountdownTimer(self.countdown_time)
        self._in_trial = True

    def show_interstitial(self):
        self.win.color = [0.7, 0.7, 0.7]
        self.win.flip()
        if self.end_reason == 'timeout':
            ts = visual.TextStim(self.win, text="Too slow!", color='red', height=50, bold=True, pos=(0, 125))
            ts.draw()
        rt = visual.TextStim(self.win, text="Get ready for the next puzzle...",
                             color='black', bold=True, height=40, pos=(0, -50))
        box = visual.Rect(self.win, width=600, height=150, pos=(0, -50),
                          lineColor='black', fillColor='white')
        box.draw()
        rt.draw()
        self.win.flip()
        core.wait(3.0)

    def draw_space_prompt(self):
        """Draw the standard 'press spacebar' reminder near the bottom of the screen.

        Call this after a screen's content has been drawn but before flipping, so
        the reminder sits on top. Kept bottom-centre so it clears the task
        buttons, which sit in the bottom-right.
        """
        visual.TextStim(
            self.win,
            text="Press SPACEBAR to continue",
            pos=(0, -475),
            height=30,
            color='black',
            bold=True
        ).draw()

    def await_space(self, delay=1.0):
        """Show the already-drawn screen with the spacebar reminder, then wait.

        Replaces the repeated flip / wait / clearEvents / waitKeys pattern on the
        static instruction screens, adding the reminder to every one of them.
        """
        self.draw_space_prompt()
        self.win.flip()
        core.wait(delay)
        event.clearEvents()
        event.waitKeys(keyList=['space'])

    def run_instructions(self):
        # Mirror instruction TEXT onto the experimenter monitor for this phase
        # (the shim only mirrors text, never puzzles/images). Turned off again at
        # the end so nothing from the trials is shown on the experimenter screen.
        self.win.mirror_text = True

        def run_rotation_tutorial():
            event.clearEvents()
            self.win.color = [0.7, 0.7, 0.7]

            # target: green_bottom_left at 0°
            center_piece = visual.ImageStim(
                self.win,
                image="puzzle_pieces/green_bottom_left.png",
                pos=(0, 100),
                size=(100, 100),
                ori=0
            )
            # start: green_top_right at 0°
            rotatable_piece = visual.ImageStim(
                self.win,
                image="puzzle_pieces/green_top_right.png",
                pos=(0, -150),
                size=(100, 100),
                ori=0
            )

            # reset our flag
            self.rotate_was_pressed = False

            while True:
                self.win.color = [0.7, 0.7, 0.7]
                # instruction text
                box = visual.Rect(self.win, width=1600, height=225,
                                  pos=(0, 300), lineColor='black', fillColor='white')
                text = visual.TextStim(
                    self.win,
                    text=(
                        "You can also rotate pieces to help you complete a puzzle. You can rotate pieces by clicking the right button on the mouse.\n\nClick on the piece at the bottom of the screen with the right mouse button until it matches the piece at the center of the screen."
                    ),
                    pos=(0, 300), height=36, color='black', bold=True, wrapWidth=1400
                )
                box.draw()
                text.draw()
                center_piece.draw()
                rotatable_piece.draw()

                # handle rotation
                buttons = self.mouse.getPressed()
                if buttons[2] and not self.rotate_was_pressed:
                    if rotatable_piece.contains(self.mouse):
                        rotatable_piece.ori = (rotatable_piece.ori + 90) % 360
                self.rotate_was_pressed = buttons[2]

                # now require exactly 180° (two clicks from 0° → 180°)
                if rotatable_piece.ori % 360 == 180:
                    complete = visual.TextStim(
                        self.win,
                        text="Good job!",
                        pos=(0, -20),
                        bold=True,
                        height=40,
                        color='darkgreen'
                    )
                    # redraw final matched state
                    self.win.color = [0.7, 0.7, 0.7]
                    box.draw(); text.draw()
                    center_piece.draw()
                    rotatable_piece.draw()
                    complete.draw()
                    self.win.flip()

                    event.clearEvents()
                    event.waitKeys(keyList=['space'])
                    break

                self.win.flip()

        def run_drag_tutorial():
            event.clearEvents()
            grid_positions = [(-120, 0), (0, 0), (120, 0)]
            grid_cells = [visual.Rect(self.win, width=100, height=100, pos=pos, lineColor='black', fillColor=None)
                          for pos in grid_positions]

            piece_paths = [
                "puzzle_pieces/green_square.png",
                "puzzle_pieces/white_square.png",
                "puzzle_pieces/green_bottom_left.png"
            ]
            pieces = []
            start_x = -200
            for i, path in enumerate(piece_paths):
                stim = visual.ImageStim(self.win, image=path, pos=(start_x + i*200, -200), size=(100, 100))
                stim.id = i
                pieces.append(stim)

            dragged = None
            while True:
                # Drawing and logic will be handled below; ensure background is set before drawing
                self.win.color = [0.7, 0.7, 0.7]
                text_box = visual.Rect(self.win, width=1600, height=225, pos=(0, 300), lineColor='black', fillColor='white')
                text = visual.TextStim(self.win, text="You will see a grid in the middle of the screen for you to move pieces into. You can move each piece by dragging it with the mouse.\n\nPractice moving these three pieces into the grid.\nWhen you're done, press Space.",
                                       pos=(0, 300), height=36, color='black', bold=True, wrapWidth=1400)
                text_box.draw()
                text.draw()

                for cell in grid_cells:
                    cell.draw()
                for p in pieces:
                    p.draw()

                # Check if all grid cells are filled uniquely
                filled_positions = []
                for gp in grid_positions:
                    match = next((p for p in pieces if abs(p.pos[0] - gp[0]) < 10 and abs(p.pos[1] - gp[1]) < 10), None)
                    if match:
                        filled_positions.append(match.id)
                all_filled = len(set(filled_positions)) == 3

                if all_filled:
                    good_job = visual.TextStim(self.win, text="Good job!", pos=(0, 120), bold=True, height=40, color='darkgreen')
                    good_job.draw()
                    self.win.flip()
                    event.clearEvents()
                    event.waitKeys(keyList=['space'])
                    break

                # Only one flip per loop to avoid strobing
                buttons = self.mouse.getPressed()
                pos = self.mouse.getPos()

                if buttons[0]:
                    if dragged is None:
                        for p in pieces:
                            if p.contains(self.mouse):
                                dragged = p
                                break
                    else:
                        dragged.pos = pos
                else:
                    if dragged:
                        for gp in grid_positions:
                            if abs(dragged.pos[0] - gp[0]) < 50 and abs(dragged.pos[1] - gp[1]) < 50:
                                occupied = any(tuple(p.pos) == gp for p in pieces if p is not dragged)
                                if not occupied:
                                    dragged.pos = gp
                                break
                # end of mouse drag condition
                if not buttons[0]:
                    dragged = None
                self.win.flip()

                keys = event.getKeys()
                if 'space' in keys and all_filled:
                    break

        # Screen 1: Welcome
        box = visual.Rect(self.win, width=800, height=200, pos=(0, 0),
                          lineColor='black', fillColor='white')
        text = visual.TextStim(self.win, text="Welcome to the Puzzle Game!\n\nPress Space to start.",
                               pos=(0, 0), height=40, color='black', bold=True)
        box.draw()
        text.draw()
        self.await_space()

        # Screen 2: Puzzle image
        self.win.flip()
        box = visual.Rect(self.win, width=1200, height=175, pos=(0, 300),
                          lineColor='black', fillColor='white')
        text = visual.TextStim(self.win, text="In this game, you will be solving puzzles.\n\nThe puzzles look like this:",
                               pos=(0, 300), height=36, color='black', bold=True, wrapWidth=1000)
        puzzle_image = visual.ImageStim(self.win, image="puzzles/demo_puzzle.png", pos=(0, 0), size=(300, 300))
        box.draw()
        text.draw()
        puzzle_image.draw()
        self.await_space()

        # Screen 3: Puzzle pieces
        box = visual.Rect(self.win, width=1400, height=120, pos=(0, 300),
                          lineColor='black', fillColor='white')
        text = visual.TextStim(self.win, text="Your job is to try to arrange different puzzle pieces so that they match the pattern in the puzzle exactly. The puzzle pieces look like this:",
                               pos=(0, 300), height=36, color='black', bold=True, wrapWidth=1200)
        piece_filenames = [
            "puzzle_pieces/green_square.png", "puzzle_pieces/white_square.png",
            "puzzle_pieces/green_bottom_left.png", "puzzle_pieces/green_bottom_right.png",
            "puzzle_pieces/green_top_left.png", "puzzle_pieces/green_top_right.png"
        ]
        piece_stims = []
        start_x, start_y = -150, 50
        dx, dy = 150, -150
        for i, fname in enumerate(piece_filenames):
            x = start_x + (i % 3) * dx
            y = start_y + (i // 3) * dy
            stim = visual.ImageStim(self.win, image=fname, pos=(x, y), size=(100, 100))
            piece_stims.append(stim)
        box.draw()
        text.draw()
        for stim in piece_stims:
            stim.draw()
        self.await_space()

        # Screen 4: Drag Tutorial
        run_drag_tutorial()

        # Screen 5: Rotation Tutorial
        run_rotation_tutorial()

        # Screen 6: Ready to practice
        box = visual.Rect(self.win, width=1000, height=150, pos=(0, 0),
                          lineColor='black', fillColor='white')
        text = visual.TextStim(
            self.win,
            text="Now you know everything you need to solve these puzzles. Are you ready to practice?",
            pos=(0, 0),
            height=36,
            color='black',
            bold=True,
            wrapWidth=800
        )
        box.draw()
        text.draw()
        self.await_space()

        # Screen 7: Practice must solve correctly to continue (with normalization)
        # 1) define practice pieces (10 total, duplicates allowed)
        practice_solution_path = "puzzles/practice_puzzle.png"
        practice_piece_paths = [
            "puzzle_pieces/green_top_left.png",
            "puzzle_pieces/green_top_left.png",
            "puzzle_pieces/green_top_right.png",
            "puzzle_pieces/green_bottom_left.png",
            "puzzle_pieces/green_bottom_right.png",
            "puzzle_pieces/green_square.png",
            "puzzle_pieces/green_square.png",
            "puzzle_pieces/white_square.png",
            "puzzle_pieces/white_square.png",
            "puzzle_pieces/green_square.png"
        ]

        practice_initial_oris = [0]*10  # all start unrotated

        # 2) answer_key for each of the 9 grid cells (row-major 0–8),
        answer_key = [
            {'names': ['green_square']},       # cell 0
            {'names': ['green_bottom_left']},  # cell 1
            {'names': ['white_square']},       # cell 2
            {'names': ['green_top_right']},    # cell 3
            {'names': ['green_square']},       # cell 4
            {'names': ['green_bottom_left']},  # cell 5
            {'names': ['white_square']},       # cell 6
            {'names': ['green_top_right']},    # cell 7
            {'names': ['green_square']}        # cell 8
        ]

        def base_name(path):
            return os.path.splitext(os.path.basename(path))[0]

        def get_normalized_key(name, ori):
            ori = ori % 360
            if ori == 0:
                return name
            return NORMALIZE.get((name, ori), name)

        # 3) build solution & grid
        self.solution = visual.ImageStim(
            self.win, image=practice_solution_path,
            pos=(
                -self.win_size[0]/2 + 200 + 150,
                self.win_size[1]/2 - 200 - 150
            ),
            size=(300, 300)
        )
        cols, rows = self.grid_size  # (3,3)
        pw, ph = self.piece_size
        grid_w, grid_h = cols*pw, rows*ph
        left = -grid_w/2 + pw/2
        top  =  grid_h/2 - ph/2
        self.grid_positions = [
            (left + i*pw, top - j*ph)
            for j in range(rows) for i in range(cols)
        ]
        grid_border = visual.Rect(
            self.win, width=grid_w, height=grid_h,
            pos=(0,0), lineColor='black', fillColor=None, lineWidth=3
        )

        # 4) create & lay out pieces
        self.pieces = []
        for idx, path in enumerate(practice_piece_paths):
            stim = visual.ImageStim(
                self.win, image=path,
                pos=(0, -9999),  # off-screen
                size=self.piece_size,
                ori=practice_initial_oris[idx]
            )
            stim.id = idx
            self.pieces.append(stim)

        # spread them in two rows below the grid
        start_x = -grid_w/2
        start_y = -grid_h/2 - ph - 50
        for i, p in enumerate(self.pieces):
            row = i // 5
            col = i % 5
            p.pos = (
                start_x + col*(pw+20),
                start_y - row*(ph+20)
            )

        event.clearEvents()
        tol = pw/2

        while True:
            # draw state
            self.win.clearBuffer()
            self.solution.draw()
            grid_border.draw()
            for p in self.pieces:
                p.draw()
            self.win.flip()

            buttons = self.mouse.getPressed()
            mpos = self.mouse.getPos()

            # rotation (right-click)
            if buttons[2] and not self.rotate_was_pressed:
                for p in self.pieces:
                    if p.contains(self.mouse):
                        p.ori = (p.ori + 90) % 360
                        break
            self.rotate_was_pressed = buttons[2]

            # dragging
            if buttons[0]:
                if self.dragged is None:
                    for p in self.pieces:
                        if p.contains(self.mouse):
                            self.dragged = p
                            break
                else:
                    self.dragged.pos = mpos

            # on mouse release: snap + redraw + correctness check
            else:
                if self.dragged:
                    # try snapping into a grid cell
                    for gp in self.grid_positions:
                        if (abs(self.dragged.pos[0]-gp[0]) < tol and
                            abs(self.dragged.pos[1]-gp[1]) < tol):
                            # only if cell is free
                            occupied = any(
                                abs(o.pos[0]-gp[0])<tol and
                                abs(o.pos[1]-gp[1])<tol
                                for o in self.pieces if o is not self.dragged
                            )
                            if not occupied:
                                self.dragged.pos = gp
                            break
                    # immediately show that snap
                    self.win.clearBuffer()
                    self.solution.draw()
                    grid_border.draw()
                    for p in self.pieces:
                        p.draw()
                    self.win.flip()
                    core.wait(0.1)

                self.dragged = None

                # check correctness of all 9 cells
                all_correct = True
                for ci, spec in enumerate(answer_key):
                    tx, ty = self.grid_positions[ci]
                    occ = next(
                        (p for p in self.pieces
                         if abs(p.pos[0]-tx)<tol and abs(p.pos[1]-ty)<tol),
                        None
                    )
                    if not occ:
                        all_correct = False
                        break
                    name = base_name(occ.image)
                    norm = get_normalized_key(name, occ.ori)
                    if norm not in spec['names']:
                        all_correct = False
                        break

                if all_correct:
                    # half-second pause, then green feedback
                    core.wait(0.5)
                    feedback = visual.TextStim(
                        self.win,
                        text="Good Job!",
                        pos=(0, grid_h/2 + 50),
                        height=40,
                        color='darkgreen',
                        bold=True
                    )
                    self.win.clearBuffer()
                    self.solution.draw()
                    grid_border.draw()
                    for p in self.pieces:
                        p.draw()
                    feedback.draw()
                    self.win.flip()
                    event.waitKeys(keyList=['space'])
                    break

        # Screen 8: Countdown timer introduction
        box = visual.Rect(self.win, width=1200, height=275, pos=(0, 50),
                          lineColor='black', fillColor='white')
        intro_text = visual.TextStim(
            self.win,
            text=(
                f"When the puzzles begin, you will have {countdown_time} seconds "
                "to complete each one. A timer like the one below will count down your remaining time."
            ),
            pos=(0, 120),
            height=36,
            color='black',
            bold=True,
            wrapWidth=1000
        )
        box.draw()
        intro_text.draw()

        # draw a static example of the real in-task timer using countdown
        mins, secs = divmod(countdown_time, 60)
        timer_rect = visual.Rect(
            self.win, width=300, height=100, pos=(0, 0),
            fillColor='white', lineColor='black', lineWidth=3
        )
        timer_rect.draw()
        visual.TextStim(
            self.win,
            text="Time Remaining:",
            pos=(0, 30),
            height=24,
            color='black',
            bold=True
        ).draw()
        visual.TextStim(
            self.win,
            text=f"{mins}:{secs:02d}",
            pos=(0, -10),
            height=32,
            color='black'
        ).draw()

        self.await_space()

        # Screen 9: Skip & Complete buttons introduction (with center-to-buttons arrow)
        box = visual.Rect(self.win, width=1400, height=350, pos=(0, 200),
                          lineColor='black', fillColor='white')
        instr = visual.TextStim(
            self.win,
            text=(
                "When you're doing the puzzles by yourself, there will be two extra buttons on the screen.\n\n"
                "Click the \"I completed this puzzle\" button when you think you have correctly completed the puzzle.\n\n"
                "Click the \"Skip this puzzle and move on\" button when you want to give up solving a puzzle and start a different one."
            ),
            pos=(0, 200),
            height=36,
            color='black',
            wrapWidth=1300,
            bold=True
        )
        box.draw()
        instr.draw()

        # draw the actual buttons in bottom-right
        self.complete_button.draw()
        self.complete_text.draw()
        self.skip_button.draw()
        self.skip_text.draw()
        self.await_space()

        # Screen 10: Ready to begin puzzles
        box = visual.Rect(self.win, width=1000, height=120, pos=(0, 0),
                          lineColor='black', fillColor='white')
        text = visual.TextStim(
            self.win,
            text="Alright! You’ll see 6 different puzzles to solve. Press Space when you’re ready to start solving puzzles.",
            pos=(0, 0),
            height=36,
            color='black',
            bold=True,
            wrapWidth=900
        )
        box.draw()
        text.draw()
        self.await_space()

    def run(self):
        # Instructions are done: stop mirroring text to the experimenter screen,
        # so the puzzles themselves are shown only on the participant monitor.
        self.win.mirror_text = False

        self.load_puzzle()
        while True:
            # timeout handling...
            if self.timer.getTime() <= 0:
                self.end_reason = 'timeout'
                self.record_trial()
                if self.current < len(self.puzzles)-1:
                    self.show_interstitial()
                self.next_puzzle()
                continue

            # draw everything...
            self.win.clearBuffer()
            self.solution.draw()
            grid_w = self.grid_size[0]*self.piece_size[0]
            grid_h = self.grid_size[1]*self.piece_size[1]
            grid_border = visual.Rect(
                self.win, width=grid_w, height=grid_h,
                pos=(0, 0), lineColor='black',
                fillColor=None, lineWidth=3
            )
            grid_border.draw()
            for p in self.pieces:
                p.draw()
            self.complete_button.draw()
            self.complete_text.draw()
            self.skip_button.draw()
            self.skip_text.draw()

            # timer...
            rem = max(0, self.timer.getTime())
            mins, secs = int(rem//60), int(rem%60)
            lx = self.win_size[0]/2 - 200 + self.timer_label_offset[0]
            ly = self.win_size[1]/2 - 20  + self.timer_label_offset[1]
            visual.Rect(
                self.win, width=300, height=100,
                pos=(lx, ly-12.5), fillColor='white',
                lineColor='black', lineWidth=3
            ).draw()
            visual.TextStim(
                self.win, text="Time Remaining:",
                pos=(lx, ly), height=32,
                color='black', bold=True
            ).draw()
            visual.TextStim(
                self.win, text=f"{mins}:{secs:02d}",
                pos=(lx, ly-40), height=36,
                color='black'
            ).draw()
            self.win.flip()

            # input
            buttons       = self.mouse.getPressed()
            pos           = self.mouse.getPos()
            over_skip     = self.skip_button.contains(self.mouse)
            over_complete = self.complete_button.contains(self.mouse)

            # first click time
            if buttons[0] and self.time_to_first_click is None:
                self.time_to_first_click = self.global_clock.getTime() - self.trial_start

            # check filled
            occupied_cells = {
                (round(p.pos[0]), round(p.pos[1]))
                for p in self.pieces
                if any(
                    abs(p.pos[0]-gp[0]) < self.piece_size[0]/2 and
                    abs(p.pos[1]-gp[1]) < self.piece_size[1]/2
                    for gp in self.grid_positions
                )
            }
            all_filled = (len(occupied_cells) == len(self.grid_positions))

            # button click (only complete if filled)
            clicked = buttons[0] and (
                over_skip or (over_complete and all_filled)
            )
            if clicked and not self.button_was_pressed:
                self.end_reason = 'skip' if over_skip else 'complete'
                self.record_trial()
                if self.current < len(self.puzzles)-1:
                    self.show_interstitial()
                self.next_puzzle()
            self.button_was_pressed = clicked

            # rotation
            if buttons[2] and not self.rotate_was_pressed:
                for piece in self.pieces:
                    if piece.contains(self.mouse):
                        piece.ori = (piece.ori + 90) % 360
                        break
            self.rotate_was_pressed = buttons[2]

            # dragging & placement
            if not (clicked or buttons[2]):
                if buttons[0]:
                    # start or continue drag
                    if self.dragged is None:
                        for piece in self.pieces:
                            if piece.contains(self.mouse):
                                self.dragged = piece
                                if piece.id not in self.click_order:
                                    self.click_order.append(piece.id)
                                break
                    else:
                        self.dragged.pos = pos
                else:
                    # mouse released → snap attempt
                    if self.dragged:
                        for gp in self.grid_positions:
                            if (
                                abs(self.dragged.pos[0] - gp[0]) < self.piece_size[0]/2 and
                                abs(self.dragged.pos[1] - gp[1]) < self.piece_size[1]/2
                            ):
                                occupied = any(
                                    abs(o.pos[0]-gp[0]) < self.piece_size[0]/2 and
                                    abs(o.pos[1]-gp[1]) < self.piece_size[1]/2
                                    for o in self.pieces if o is not self.dragged
                                )
                                if not occupied:
                                    # snap into place
                                    self.dragged.pos = gp
                                    # first placement time
                                    if self.time_to_first_placement is None:
                                        self.time_to_first_placement = (
                                            self.global_clock.getTime()
                                            - self.trial_start
                                        )
                                    # time of the most recent placement (overwritten
                                    # each snap, so it holds the last one at trial end)
                                    self.time_last_placement = (
                                        self.global_clock.getTime()
                                        - self.trial_start
                                    )
                                    self.placement_order.append(self.dragged.id)
                                # once we've tested this cell, stop looping
                                break

                    self.dragged = None

            # quit
            if 'escape' in event.getKeys():
                break

        self.win.close()
        core.quit()

    def record_trial(self):
        duration = self.global_clock.getTime() - self.trial_start
        slot_ids, slot_oris = {}, {}
        for i, gp in enumerate(self.grid_positions):
            found = next((p for p in self.pieces if tuple(p.pos) == gp), None)
            slot_ids[f'slot_{i}'] = found.id if found else None
            slot_oris[f'slot_{i}_ori'] = found.ori if found else None

        record = {
            'participant_id': self.participant_id,
            'date': self.experiment_date,
            'puzzle_index': self.current,
            'end_reason': self.end_reason,
            'duration': duration,
            'click_order': self.click_order.copy(),
            'placement_order': self.placement_order.copy(),
            'time_to_first_click': self.time_to_first_click,
            'time_to_first_placement': self.time_to_first_placement
        }

        record.update(slot_ids)
        record.update(slot_oris)

        for i in range(len(self.grid_positions)):
            pid = record[f'slot_{i}']
            ori = record[f'slot_{i}_ori']
            if pid is not None:
                canon = self.piece_keys[pid]
                norm = NORMALIZE.get((canon, ori), canon)
            else:
                norm = None
            record[f'slot_{i}_key'] = norm

        # --- timing: gap between the last placement and the end of the trial ---
        # ('end' = the complete/skip button press, the countdown expiring, or a quit)
        record['time_last_placement'] = self.time_last_placement
        if self.time_last_placement is not None:
            record['time_last_placement_to_end'] = duration - self.time_last_placement
        else:
            record['time_last_placement_to_end'] = None

        # --- correctness vs. the answer key for this puzzle (if one was given) --
        n = len(self.grid_positions)
        record['n_filled'] = sum(1 for i in range(n) if record[f'slot_{i}'] is not None)
        record['solvable'] = getattr(self, 'solvable', None)

        answer = getattr(self, 'answer_key', None)
        if answer:
            n_correct = 0
            n_target = 0
            for i in range(n):
                expected = answer[i] if i < len(answer) else None
                got = record[f'slot_{i}_key']
                cell_correct = (
                    expected is not None and got is not None and
                    str(got).strip().lower() == str(expected).strip().lower()
                )
                record[f'slot_{i}_answer'] = expected
                record[f'slot_{i}_correct'] = cell_correct
                if expected is not None:
                    n_target += 1
                if cell_correct:
                    n_correct += 1
            record['n_correct'] = n_correct
            record['solved'] = (n_target > 0 and n_correct == n_target)
        else:
            record['n_correct'] = None
            record['solved'] = None
            for i in range(n):
                record[f'slot_{i}_answer'] = None
                record[f'slot_{i}_correct'] = None

        self.results.append(record)
        self._in_trial = False   # this trial is now saved; don't re-record it

    def save_data(self, completed=True):
        """Write all collected data to a fresh, non-overwriting CSV.

        If the participant quits mid-puzzle, that in-progress puzzle is captured
        with end_reason='quit' so partial work isn't lost. Files are named
        pct_<id>_<date>.csv for a full run and pct_<id>_<date>_partial.csv for an
        early quit; a numeric _run<N> suffix is added if that name already
        exists, so an earlier file is never overwritten. Returns the path
        written, or None if there was nothing to save.
        """
        if getattr(self, '_in_trial', False):
            self.end_reason = 'quit'
            self.record_trial()   # also flips _in_trial back to False
        if not self.results:
            return None
        df = pd.DataFrame(self.results)
        # Put the summary/timing columns first so they're easy to find; the
        # per-slot detail columns follow in their existing order.
        front = ['participant_id', 'date', 'puzzle_index', 'end_reason',
                 'solvable', 'solved', 'n_correct', 'n_filled',
                 'duration', 'time_to_first_click', 'time_to_first_placement',
                 'time_last_placement', 'time_last_placement_to_end',
                 'click_order', 'placement_order']
        ordered = [c for c in front if c in df.columns] + \
                  [c for c in df.columns if c not in front]
        df = df[ordered]
        date_str = datetime.datetime.now().strftime("%Y%m%d")
        suffix = '' if completed else '_partial'
        path = _unique_path(f"pct_{self.participant_id}_{date_str}{suffix}")
        df.to_csv(path, index=False)
        self._data_saved = True
        return path

    def next_puzzle(self):
        if self.current < len(self.puzzles) - 1:
            self.current += 1
            self.load_puzzle()
        else:
            self.end_screen()

    def end_screen(self):
        self.save_data(completed=True)
        finish = visual.TextStim(self.win, text="Good job!\n\nYou're finished!", pos=(0, 0), bold=True, height=50, color='black')
        self.win.clearBuffer()
        finish.draw()
        self.win.flip()
        core.wait(4.0)
        self.win.close()
        core.quit()

if __name__ == '__main__':
    df = pd.read_csv(os.path.join(_LISTS_DIR, 'puzzles.csv'))
    pcs = sorted([c for c in df.columns if c.startswith('piece') and c.endswith('_path')],
                 key=lambda x: int(''.join(filter(str.isdigit, x))))

    # Optional answer key: columns slot_0_answer .. slot_8_answer holding the
    # target normalized name for each cell. Optional 'solvable' column flags
    # whether the puzzle can be solved with the pieces provided. Both are
    # optional -- if absent, the correctness columns are simply left blank.
    answer_cols = sorted(
        [c for c in df.columns if c.startswith('slot_') and c.endswith('_answer')],
        key=lambda x: int(''.join(filter(str.isdigit, x)))
    )
    has_solvable = 'solvable' in df.columns

    def _parse_solvable(v):
        if pd.isna(v):
            return None
        s = str(v).strip().lower()
        if s in ('1', 'true', 't', 'yes', 'y', 'solvable'):
            return True
        if s in ('0', 'false', 'f', 'no', 'n', 'impossible', 'unsolvable'):
            return False
        return None

    def _cell(v):
        return None if (pd.isna(v) or str(v).strip() == '') else str(v).strip()

    puzzles = []
    for _, r in df.iterrows():
        piece_paths = [r[c] for c in pcs]
        piece_keys = [os.path.splitext(os.path.basename(p))[0] for p in piece_paths]
        entry = {
            'solution_path': r['solution_path'],
            'piece_paths': piece_paths,
            'piece_keys': piece_keys,
        }
        if answer_cols:
            key = [_cell(r[c]) for c in answer_cols]
            entry['answer_key'] = None if all(k is None for k in key) else key
        else:
            entry['answer_key'] = None
        entry['solvable'] = _parse_solvable(r['solvable']) if has_solvable else None
        puzzles.append(entry)
    game = PuzzleGame(puzzles)
    try:
        game.run_instructions()
        game.run()
    except ExperimentQuit:
        # Participant pressed Esc (or closed the window): save whatever has been
        # collected so far, then exit cleanly.
        if getattr(game, '_data_saved', False):
            core.quit()          # already saved (e.g. Esc on the finish screen)
        saved = game.save_data(completed=False)
        if saved:
            print(f"Quit early. Partial data saved to: {saved}")
        else:
            print("Quit early. No puzzle data had been collected yet.")
        core.quit()
