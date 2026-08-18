Put puzzles.csv in this folder.

This is the trial-list file the task reads at startup. It is the same
puzzles.csv you used before — nothing about its contents needs to change.

The image paths inside puzzles.csv (solution_path, piece*_path) should stay
in the same form they were originally, e.g.:
    puzzle_pieces/green_top_left.png
    puzzles/some_solution.png
Those paths are resolved relative to the ../stimuli/ folder (see
../stimuli/README.txt), so as long as your image folders live inside
stimuli/, the existing CSV works unchanged.

You can safely delete this README.txt once puzzles.csv is in place.

Optional columns for automatic scoring (see docs/task_description.md):
  slot_0_answer .. slot_8_answer  the target normalized name for each of the 9
                                  cells (row-major: slot 0 = top-left,
                                  slot 8 = bottom-right). Valid names:
                                  green_square, white_square, green_top_left,
                                  green_top_right, green_bottom_left,
                                  green_bottom_right.
  solvable                        true/false; mark puzzles that can't be solved
                                  with the pieces provided. Passed through to the
                                  data so you can filter them.
If you don't add these, the task still runs; the correctness columns are just
left blank.
