Put your two image folders inside this folder, unchanged:

    stimuli/
        puzzle_pieces/   <- all the piece PNGs
                            (green_top_left.png, white_square.png, ...)
        puzzles/         <- the solution / demo / practice PNGs
                            (demo_puzzle.png, practice_puzzle.png, ...)

Why keep the two sub-folders instead of dumping every PNG loose in here?
The task code (and your puzzles.csv) refer to images by the paths
"puzzle_pieces/..." and "puzzles/...". Nesting those two folders inside
stimuli/ means every one of those references keeps working with no edits to
the code or the CSV. The task is launched with this folder as its working
directory, so "puzzle_pieces/x.png" resolves to "stimuli/puzzle_pieces/x.png".

If you would rather flatten everything into a single folder of loose images,
that's possible too, but it means editing ~20 hard-coded paths in the code AND
rewriting the paths in puzzles.csv — more work and more room for error. The
nested layout above is recommended.

You can safely delete this README.txt once your image folders are in place.
