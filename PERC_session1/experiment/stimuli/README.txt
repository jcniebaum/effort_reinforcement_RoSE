Put the PERC puzzle images here.

puzzles.xlsx (in this folder) references images with paths like:

  puzzles/a9.jpg
  answers/a9_1.jpg
  ...

Mirror that subfolder structure inside this folder, e.g.:

  experiment/stimuli/puzzles/a9.jpg
  experiment/stimuli/answers/a9_1.jpg
  experiment/stimuli/images/correct_feedback.png
  ...

The experiment also falls back to searching the project root if a file isn't
found here, so you can migrate incrementally without breaking anything.
