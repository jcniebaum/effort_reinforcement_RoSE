"""
psychopy_compat.py
==================

A small drop-in compatibility layer that reimplements *just enough* of the
PsychoPy API to run `pct_session_2.py` without PsychoPy installed.

It is backed by:
  - pygame   -> window, drawing, mouse, keyboard, timing
  - tkinter  -> the participant-info dialog (gui.Dlg), from the standard library

Only the pieces the experiment actually touches are implemented:
  visual.Window / Rect / TextStim / ImageStim
  core.Clock / CountdownTimer / wait / quit
  event.Mouse / getKeys / waitKeys / clearEvents
  gui.Dlg

To use it, change the experiment's first line from
    from psychopy import visual, core, event, gui
to
    from psychopy_compat import visual, core, event, gui

Requirements:
    pip install pygame pandas

--------------------------------------------------------------------------
Coordinate system
--------------------------------------------------------------------------
PsychoPy `units='pix'` places (0, 0) at the *center* of the window with +y
pointing UP. pygame places (0, 0) at the *top-left* with +y pointing DOWN.
This shim keeps every position the experiment computes in PsychoPy space and
only converts at the moment of drawing / reading the mouse, via Window._to_screen.
That is what lets the original layout arithmetic stay untouched.

Orientation: PsychoPy `ori` is degrees CLOCKWISE. pygame.transform.rotate is
counter-clockwise for positive angles, so images are rotated by -ori to match.
"""

import os
import sys
import time

import pygame

# tkinter is only needed for the participant dialog; import lazily so that a
# machine without Tk can still run everything except gui.Dlg.
try:
    import tkinter as _tk
except Exception:  # pragma: no cover
    _tk = None


# ===========================================================================
# DUAL-MONITOR CONFIGURATION  (edit for your rig)
# ===========================================================================
# The tower runs in EXTENDED mode (two separate desktops), the same as DST, and
# nothing about the OS display settings is changed. The task uses TWO independent
# windows — one per monitor — which is how DST does it and which works on both
# macOS and Linux (a single window cannot span two displays on macOS):
#   * the participant monitor shows the full task;
#   * the experimenter monitor shows the instruction TEXT only (no puzzles).
#
# ---- Participant window (TOP PRIORITY: the task is shown here) ----
# Which display index the participant monitor is. A fullscreen window is pinned
# to it. If the task opens on the WRONG monitor, change this (try 0, 1, 2, ...).
PARTICIPANT_DISPLAY_INDEX = 1

# ---- Experimenter window (instruction text mirror) ----
# Set False to run participant-only (guaranteed-participant-display fallback; use
# this if the experimenter window ever causes trouble — the task still runs).
SHOW_EXPERIMENTER_INSTRUCTIONS = True

# Which display index the experimenter monitor is, its resolution, and the
# explicit top-left position it is MOVED to after creation.
#
# IMPORTANT: EXPERIMENTER_WINDOW_POS must be an explicit (x, y) for the window to
# be placed reliably — the code moves the window there AFTER creating it, which
# window managers honor even when they ignore the position at creation time. Use
# the monitor offsets from `xrandr --query`. Your two monitors are:
#     HDMI-1  1920x1080+0+0        -> offset (0, 0)      (left)
#     HDMI-0  1920x1080+1920+0     -> offset (1920, 0)   (right, primary)
# Set this to the offset of the EXPERIMENTER monitor (the one the task is NOT on).
# If the experimenter window lands on the participant monitor, switch to the
# other offset.
EXPERIMENTER_DISPLAY_INDEX = 0
EXPERIMENTER_WINDOW_SIZE   = (1920, 1080)
EXPERIMENTER_WINDOW_POS    = (0, 0)
# ===========================================================================


# ---------------------------------------------------------------------------
# Colour handling
# ---------------------------------------------------------------------------
def _clamp8(v):
    return max(0, min(255, int(round(v))))


def _color(c):
    """Convert a PsychoPy-style colour to an (r, g, b) tuple pygame understands.

    - None            -> None (means 'no fill' / 'no line')
    - a string name   -> resolved via pygame's X11/CSS colour table
    - a 3-seq in [-1, 1] (PsychoPy default 'rgb' space) -> scaled to 0-255
    """
    if c is None:
        return None
    if isinstance(c, str):
        return pygame.Color(c)
    # assume a length-3 sequence in PsychoPy's [-1, 1] range
    r, g, b = c[0], c[1], c[2]
    return (_clamp8((r + 1) / 2 * 255),
            _clamp8((g + 1) / 2 * 255),
            _clamp8((b + 1) / 2 * 255))


# ---------------------------------------------------------------------------
# Global input pump + key buffer
# ---------------------------------------------------------------------------
_key_buffer = []          # names of keys pressed since last read
_active_window = None      # the current _Window, for QUIT handling


class ExperimentQuit(Exception):
    """Raised when the participant asks to quit (Esc key, or closing the window).

    Unlike a hard exit, this can be caught by the experiment so it has a chance
    to save whatever data has been collected before shutting down. It can be
    raised from deep inside any drawing/input call because those all pump the
    event queue; it then propagates up to the top-level try/except in the task.
    """
    pass


def _pump():
    """Drain the pygame event queue, buffering keys and raising on quit gestures."""
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            raise ExperimentQuit()
        elif e.type == pygame.KEYDOWN:
            try:
                name = pygame.key.name(e.key)
            except Exception:
                name = None
            # Esc requests a quit from anywhere -- essential in fullscreen so a
            # participant is never trapped on an instruction screen. The task
            # catches this and saves before exiting.
            if name == "escape":
                raise ExperimentQuit()
            if name is not None:
                _key_buffer.append(name)


def _drain_discard():
    """Process the queue for quit gestures but throw away buffered keys."""
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            raise ExperimentQuit()
        elif e.type == pygame.KEYDOWN:
            try:
                if pygame.key.name(e.key) == "escape":
                    raise ExperimentQuit()
            except ExperimentQuit:
                raise
            except Exception:
                pass
    _key_buffer.clear()


# ---------------------------------------------------------------------------
# Font cache
# ---------------------------------------------------------------------------
_font_cache = {}


def _get_font(name, size, bold):
    size = max(1, int(round(size)))
    key = (name or "arial", size, bool(bold))
    f = _font_cache.get(key)
    if f is None:
        try:
            f = pygame.font.SysFont(name or "arial", size, bold=bool(bold))
        except Exception:
            f = pygame.font.Font(None, size)
            f.set_bold(bool(bold))
        _font_cache[key] = f
    return f


# ---------------------------------------------------------------------------
# Image cache  (path, size) -> scaled surface
# ---------------------------------------------------------------------------
_image_cache = {}
_image_index = None  # basename -> relative path, built lazily from stimuli/ (cwd)


def _build_image_index():
    """Index every image under the current dir (stimuli/) by file name."""
    global _image_index
    _image_index = {}
    exts = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff"}
    for root, _dirs, files in os.walk("."):
        for f in files:
            if os.path.splitext(f)[1].lower() in exts:
                _image_index.setdefault(f, os.path.join(root, f))


def _resolve_image_path(path):
    """Locate an image no matter how stimuli/ is arranged.

    The task refers to images by paths like 'puzzles/demo_puzzle.png' or
    'puzzle_pieces/green_square.png', resolved against the stimuli/ working
    directory. Resolution order:
      1. the path exactly as given          (correct sub-folder / nested layout)
      2. just the file name in stimuli/      (flat layout, loose PNGs)
      3. the file name found ANYWHERE under stimuli/, regardless of the
         sub-folder the path named           (handles a wrong folder prefix,
                                               e.g. a piece listed under puzzles/)
    If it still can't be found, the original path is returned so the loader
    raises a clear 'file not found'.

    Caveat: step 3 matches on file name only, so keep image names unique across
    stimuli/ -- if two folders held the same file name, the first one walked
    would win.
    """
    if os.path.exists(path):
        return path
    base = os.path.basename(path)
    if base != path and os.path.exists(base):
        return base
    global _image_index
    if _image_index is None:
        _build_image_index()
    if base in _image_index:
        return _image_index[base]
    return path


def _load_image(path, size):
    key = (path, tuple(size) if size else None)
    surf = _image_cache.get(key)
    if surf is None:
        img = pygame.image.load(_resolve_image_path(path))
        try:
            img = img.convert_alpha()
        except Exception:
            pass
        if size:
            img = pygame.transform.smoothscale(img, (int(size[0]), int(size[1])))
        surf = img
        _image_cache[key] = surf
    return surf


# ===========================================================================
# visual.*
# ===========================================================================
class _Window:
    def __init__(self, size=(800, 600), units="pix", color=(0, 0, 0),
                 fullscr=False, **kwargs):
        global _active_window
        if not pygame.get_init():
            pygame.init()
        if not pygame.font.get_init():
            pygame.font.init()

        # Logical design size; all drawing and coordinate math use this space.
        self.width, self.height = int(size[0]), int(size[1])
        self.units = units
        self._bg = _color(color) or (128, 128, 128)

        # Participant frame (everything draws here).
        self.back = pygame.Surface((self.width, self.height))
        self.back.fill(self._bg)

        # Experimenter frame — the task mirrors instruction TEXT here (see
        # _TextStim.draw); puzzles/images never touch it.
        self.exp_back = pygame.Surface((self.width, self.height))
        self.exp_back.fill(self._bg)
        self.mirror_text = False   # task toggles on during instructions

        # --- Participant window: fullscreen on the chosen display (TOP PRIORITY)
        flags = (pygame.FULLSCREEN | pygame.SCALED) if fullscr else 0
        display = PARTICIPANT_DISPLAY_INDEX
        try:
            if display >= pygame.display.get_num_displays():
                display = 0
        except Exception:
            display = 0
        try:
            self.screen = pygame.display.set_mode(
                (self.width, self.height), flags, display=display)
        except TypeError:
            # Very old pygame without the display= kwarg.
            self.screen = pygame.display.set_mode((self.width, self.height), flags)
        pygame.display.set_caption("Puzzle Game")

        # --- Experimenter window: independent 2nd window, fully guarded so any
        #     failure leaves the participant window untouched.
        self.exp_active = False
        self._exp_win = None
        self._exp_renderer = None
        self._Texture = None
        self._exp_target_pos = None   # pixel (x, y) to force-move the window to
        self._exp_reassert = 0        # frames left to re-assert that position
        if SHOW_EXPERIMENTER_INSTRUCTIONS:
            self._setup_experimenter_window()

        _active_window = self

    def _experimenter_position(self):
        """Deprecated: placement is now done by moving the window after creation
        (see _setup_experimenter_window). Kept only to avoid breaking callers."""
        return EXPERIMENTER_WINDOW_POS

    def _setup_experimenter_window(self):
        """Create the experimenter text window. On ANY problem, disable quietly."""
        try:
            from pygame._sdl2.video import Window as _SDLWindow, Renderer, Texture
        except Exception:
            self.exp_active = False
            return
        self._Texture = Texture
        try:
            self._exp_win = _SDLWindow(
                title="Experimenter", size=EXPERIMENTER_WINDOW_SIZE,
                borderless=True)
            self._exp_renderer = Renderer(self._exp_win)
            self.exp_active = True
        except Exception:
            self.exp_active = False
            self._exp_win = None
            self._exp_renderer = None
            return

        # Window managers (GNOME/Mutter, etc.) often ignore the requested
        # position when a window is CREATED and smart-place it on the primary
        # monitor, but they honor an explicit MOVE of the window afterwards. So
        # we move it after creation and re-assert for a few frames to beat any
        # WM re-placement that happens as the window maps.
        if EXPERIMENTER_WINDOW_POS is not None:
            self._exp_target_pos = tuple(EXPERIMENTER_WINDOW_POS)
            self._exp_reassert = 20
            self._move_experimenter()

    def _move_experimenter(self):
        if not self.exp_active or self._exp_target_pos is None:
            return
        try:
            self._exp_win.position = self._exp_target_pos
        except Exception:
            pass

    # --- PsychoPy exposes window background as a settable .color -----------
    @property
    def color(self):
        return self._bg

    @color.setter
    def color(self, value):
        self._bg = _color(value) or (128, 128, 128)

    def _to_screen(self, pos):
        """PsychoPy-pix (centre origin, +y up) -> logical top-left (+y down)."""
        x, y = pos
        return (int(round(self.width / 2 + x)),
                int(round(self.height / 2 - y)))

    def clearBuffer(self):
        self.back.fill(self._bg)
        if self.exp_active:
            self.exp_back.fill(self._bg)

    def _present_experimenter(self):
        try:
            tex = self._Texture.from_surface(self._exp_renderer, self.exp_back)
            self._exp_renderer.clear()
            tex.draw()
            self._exp_renderer.present()
        except Exception:
            # Presenting failed mid-run: drop the experimenter window, keep going.
            self.exp_active = False

    def flip(self):
        self.screen.blit(self.back, (0, 0))
        pygame.display.flip()
        if self.exp_active:
            # Keep nudging the window onto the target monitor for the first
            # frames, in case the WM repositioned it as it mapped.
            if self._exp_reassert > 0:
                self._move_experimenter()
                self._exp_reassert -= 1
            self._present_experimenter()
        _pump()
        self.back.fill(self._bg)
        if self.exp_active:
            self.exp_back.fill(self._bg)

    def close(self):
        # Real teardown happens in core.quit(); nothing required here.
        pass


class _Rect:
    def __init__(self, win, width=100, height=100, pos=(0, 0),
                 fillColor=None, lineColor=None, lineWidth=1, **kwargs):
        self.win = win
        self.width = width
        self.height = height
        self.pos = pos
        self.fillColor = fillColor
        self.lineColor = lineColor
        self.lineWidth = lineWidth

    def draw(self):
        cx, cy = self.win._to_screen(self.pos)
        rect = pygame.Rect(0, 0, int(self.width), int(self.height))
        rect.center = (cx, cy)
        fill = _color(self.fillColor)
        line = _color(self.lineColor)
        if fill is not None:
            pygame.draw.rect(self.win.back, fill, rect)
        if line is not None and self.lineWidth and self.lineWidth > 0:
            pygame.draw.rect(self.win.back, line, rect, width=int(self.lineWidth))

    def contains(self, mouse):
        mx, my = mouse.getPos()
        px, py = self.pos
        return (abs(mx - px) <= self.width / 2 and
                abs(my - py) <= self.height / 2)


class _TextStim:
    def __init__(self, win, text="", pos=(0, 0), font=None, height=24,
                 color=(1, 1, 1), bold=False, wrapWidth=None, **kwargs):
        self.win = win
        self.text = text
        self.pos = pos
        self.font = font
        self.height = height
        self.color = color
        self.bold = bold
        self.wrapWidth = wrapWidth

    def _wrap(self, fnt, paragraph):
        if not self.wrapWidth:
            return [paragraph]
        words = paragraph.split(" ")
        lines, cur = [], ""
        for w in words:
            test = w if cur == "" else cur + " " + w
            if cur == "" or fnt.size(test)[0] <= self.wrapWidth:
                cur = test
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        return lines

    def _render_block(self):
        fnt = _get_font(self.font, self.height, self.bold)
        col = _color(self.color)
        line_h = fnt.get_linesize()

        # Honour explicit newlines first, then wrap each paragraph.
        lines = []
        for paragraph in str(self.text).split("\n"):
            lines.extend(self._wrap(fnt, paragraph))

        surfaces = []
        max_w = 1
        for ln in lines:
            if ln == "":
                s = pygame.Surface((1, line_h), pygame.SRCALPHA)
            else:
                s = fnt.render(ln, True, col)
            surfaces.append(s)
            max_w = max(max_w, s.get_width())

        block = pygame.Surface((max_w, line_h * len(surfaces)), pygame.SRCALPHA)
        for i, s in enumerate(surfaces):
            # PsychoPy centre-justifies multi-line text.
            x = (max_w - s.get_width()) // 2
            block.blit(s, (x, i * line_h))
        return block

    def draw(self):
        block = self._render_block()
        cx, cy = self.win._to_screen(self.pos)
        rect = block.get_rect(center=(cx, cy))
        self.win.back.blit(block, rect)
        # Mirror TEXT (only) onto the experimenter window while enabled.
        if getattr(self.win, "exp_active", False) and getattr(self.win, "mirror_text", False):
            self.win.exp_back.blit(block, rect)


class _ImageStim:
    def __init__(self, win, image=None, pos=(0, 0), size=(100, 100), ori=0,
                 **kwargs):
        self.win = win
        self.image = image           # keep the path; base_name() reads this
        self.pos = pos
        self.size = size
        self.ori = ori
        self._base = _load_image(image, size) if image else None
        self._rot_cache = {}

    def _surface(self):
        o = int(self.ori) % 360
        if o == 0:
            return self._base
        surf = self._rot_cache.get(o)
        if surf is None:
            # negative angle => clockwise, matching PsychoPy's ori convention
            surf = pygame.transform.rotate(self._base, -o)
            self._rot_cache[o] = surf
        return surf

    def draw(self):
        if self._base is None:
            return
        surf = self._surface()
        cx, cy = self.win._to_screen(self.pos)
        rect = surf.get_rect(center=(cx, cy))
        self.win.back.blit(surf, rect)

    def contains(self, mouse):
        mx, my = mouse.getPos()
        px, py = self.pos
        # All pieces are square and rotated only in 90-degree steps, so an
        # axis-aligned box centred on the piece is an exact hit test.
        return (abs(mx - px) <= self.size[0] / 2 and
                abs(my - py) <= self.size[1] / 2)


class visual:
    Window = _Window
    Rect = _Rect
    TextStim = _TextStim
    ImageStim = _ImageStim


# ===========================================================================
# core.*
# ===========================================================================
def _quit():
    try:
        pygame.quit()
    except Exception:
        pass
    sys.exit(0)


def _wait(seconds, **kwargs):
    end = time.perf_counter() + float(seconds)
    while time.perf_counter() < end:
        _pump()                 # keep the window responsive during the wait
        pygame.time.wait(3)


class _Clock:
    def __init__(self):
        self._start = time.perf_counter()

    def getTime(self):
        return time.perf_counter() - self._start

    def reset(self):
        self._start = time.perf_counter()


class _CountdownTimer:
    def __init__(self, seconds):
        self._end = time.perf_counter() + float(seconds)

    def getTime(self):
        return self._end - time.perf_counter()

    def reset(self, seconds=None):
        if seconds is not None:
            self._end = time.perf_counter() + float(seconds)


class core:
    quit = staticmethod(_quit)
    wait = staticmethod(_wait)
    Clock = _Clock
    CountdownTimer = _CountdownTimer


# ===========================================================================
# event.*
# ===========================================================================
class _Mouse:
    def __init__(self, win=None, **kwargs):
        self.win = win or _active_window

    def getPressed(self, **kwargs):
        _pump()
        try:
            p = pygame.mouse.get_pressed(num_buttons=3)
        except TypeError:
            p = pygame.mouse.get_pressed()
        return (p[0], p[1] if len(p) > 1 else 0, p[2] if len(p) > 2 else 0)

    def getPos(self):
        _pump()
        sx, sy = pygame.mouse.get_pos()
        w = self.win or _active_window
        # The participant window is a SCALED fullscreen window, so pygame reports
        # mouse position already in the task's logical space.
        return (sx - w.width / 2, w.height / 2 - sy)


def _getKeys(keyList=None, **kwargs):
    _pump()
    if keyList is None:
        out = _key_buffer[:]
        _key_buffer.clear()
        return out
    matched = [k for k in _key_buffer if k in keyList]
    for k in matched:
        try:
            _key_buffer.remove(k)
        except ValueError:
            pass
    return matched


def _waitKeys(keyList=None, **kwargs):
    while True:
        _pump()
        for k in list(_key_buffer):
            if keyList is None or k in keyList:
                _key_buffer.clear()
                return [k]
        pygame.time.wait(5)


def _clearEvents(*args, **kwargs):
    _drain_discard()


class event:
    Mouse = _Mouse
    getKeys = staticmethod(_getKeys)
    waitKeys = staticmethod(_waitKeys)
    clearEvents = staticmethod(_clearEvents)


# ===========================================================================
# gui.*  (tkinter-backed dialog matching PsychoPy's gui.Dlg surface)
# ===========================================================================
class _Dlg:
    def __init__(self, title="Dialog", **kwargs):
        self.title = title
        self._texts = []     # informational labels
        self._fields = []    # (label, default) pairs
        self.data = []       # filled by show(), in field order
        self.OK = False

    def addText(self, text, **kwargs):
        self._texts.append(text)

    def addField(self, label="", initial="", **kwargs):
        self._fields.append((label, "" if initial is None else str(initial)))
        return self._fields[-1]

    def show(self):
        if _tk is None:
            # Fallback to console if Tk is unavailable.
            for t in self._texts:
                print(t)
            self.data = []
            for label, default in self._fields:
                self.data.append(input(f"{label} ") or default)
            self.OK = True
            return self.data

        root = _tk.Tk()
        root.title(self.title)
        root.attributes("-topmost", True)

        for t in self._texts:
            _tk.Label(root, text=t, justify="left").pack(padx=16, pady=(10, 4))

        entries = []
        for label, default in self._fields:
            row = _tk.Frame(root)
            row.pack(padx=16, pady=4, fill="x")
            _tk.Label(row, text=label).pack(side="left")
            var = _tk.StringVar(value=default)
            ent = _tk.Entry(row, textvariable=var)
            ent.pack(side="right", fill="x", expand=True)
            entries.append(var)

        result = {"ok": False}

        def on_ok(*_):
            result["ok"] = True
            root.quit()

        def on_cancel(*_):
            result["ok"] = False
            root.quit()

        btns = _tk.Frame(root)
        btns.pack(padx=16, pady=10)
        _tk.Button(btns, text="OK", width=10, command=on_ok).pack(side="left", padx=6)
        _tk.Button(btns, text="Cancel", width=10, command=on_cancel).pack(side="left", padx=6)

        root.bind("<Return>", on_ok)
        root.bind("<Escape>", on_cancel)
        root.protocol("WM_DELETE_WINDOW", on_cancel)
        if entries:
            # focus the first entry so the participant can type immediately
            root.after(50, lambda: root.focus_force())
        root.mainloop()

        self.OK = result["ok"]
        self.data = [v.get() for v in entries] if result["ok"] else []
        try:
            root.destroy()
        except Exception:
            pass
        # PsychoPy returns something truthy on OK, None/empty on cancel.
        return self.data if result["ok"] else None


class gui:
    Dlg = _Dlg
