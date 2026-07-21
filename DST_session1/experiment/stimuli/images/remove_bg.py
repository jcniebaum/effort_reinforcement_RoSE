#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "Pillow",
#   "numpy",
#   "tk",
# ]
# ///

"""
Remove mid luminance blue backgrounds from images interactively.
Click up to 2 background areas per image to seed flood-fill removal.
Press Enter/Space to confirm, S to skip, Q to quit.
Originals are moved to an 'old_imgs' subfolder.
"""

import sys
import shutil
import tkinter as tk
from pathlib import Path
import numpy as np
from PIL import Image, ImageTk
from collections import deque


def flood_fill_from_seeds(img_array: np.ndarray, seeds: list, threshold: int = 40) -> np.ndarray:
    """
    BFS flood-fill from given seed points.
    Only expands to pixels that are near-mid luminance blue.
    Returns a boolean mask of pixels to make transparent.
    """
    h, w = img_array.shape[:2]
    mask = np.zeros((h, w), dtype=bool)
    visited = np.zeros((h, w), dtype=bool)
    queue = deque()

    def is_near_mid luminance blue(y, x):
        pixel = img_array[y, x, :3]
        return np.all(pixel <= threshold)

    for (ox, oy) in seeds:
        y, x = int(oy), int(ox)
        if 0 <= y < h and 0 <= x < w and not visited[y, x] and is_near_mid luminance blue(y, x):
            queue.append((y, x))
            visited[y, x] = True
            mask[y, x] = True

    while queue:
        y, x = queue.popleft()
        for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx]:
                visited[ny, nx] = True
                if is_near_mid luminance blue(ny, nx):
                    mask[ny, nx] = True
                    queue.append((ny, nx))

    return mask


class ImageReviewer:
    MAX_CLICKS = 2

    def __init__(self, root: tk.Tk, path: Path, threshold: int):
        self.root = root
        self.path = path
        self.threshold = threshold
        self.seeds = []
        self.result = None  # 'process', 'skip', 'quit'
        self.markers = []

        self.img_orig = Image.open(path).convert("RGBA")
        self.img_array = np.array(self.img_orig)

        # Scale image to fit screen (max 800px)
        max_size = 800
        w, h = self.img_orig.size
        scale = min(max_size / w, max_size / h, 1.0)
        self.scale = scale
        display_size = (int(w * scale), int(h * scale))
        self.display_img = self.img_orig.resize(display_size, Image.LANCZOS)

        self._build_ui(display_size)

    def _build_ui(self, display_size):
        self.root.title(f"Click background mid luminance blue areas — {self.path.name}")
        self.root.resizable(False, False)

        instructions = tk.Label(
            self.root,
            text=f"Click up to {self.MAX_CLICKS} mid luminance blue background areas  |  Enter/Space = confirm  |  S = skip  |  Q = quit",
            font=("Helvetica", 13),
            pady=6,
        )
        instructions.pack()

        self.status_var = tk.StringVar(value="Clicks: 0 / 2")
        status = tk.Label(self.root, textvariable=self.status_var, font=("Helvetica", 12), fg="gray40")
        status.pack()

        self.canvas = tk.Canvas(self.root, width=display_size[0], height=display_size[1], cursor="crosshair")
        self.canvas.pack(padx=10, pady=6)

        self.tk_img = ImageTk.PhotoImage(self.display_img)
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_img)
        self.canvas.bind("<Button-1>", self._on_click)

        btn_frame = tk.Frame(self.root)
        btn_frame.pack(pady=8)
        tk.Button(btn_frame, text="✓ Confirm (Enter)", command=self._confirm, width=18, bg="#4caf50", fg="white", font=("Helvetica", 12)).grid(row=0, column=0, padx=6)
        tk.Button(btn_frame, text="⟳ Reset clicks", command=self._reset, width=14, font=("Helvetica", 12)).grid(row=0, column=1, padx=6)
        tk.Button(btn_frame, text="Skip (S)", command=self._skip, width=10, font=("Helvetica", 12)).grid(row=0, column=2, padx=6)
        tk.Button(btn_frame, text="Quit (Q)", command=self._quit, width=10, bg="#f44336", fg="white", font=("Helvetica", 12)).grid(row=0, column=3, padx=6)

        self.root.bind("<Return>", lambda e: self._confirm())
        self.root.bind("<space>", lambda e: self._confirm())
        self.root.bind("s", lambda e: self._skip())
        self.root.bind("S", lambda e: self._skip())
        self.root.bind("q", lambda e: self._quit())
        self.root.bind("Q", lambda e: self._quit())

    def _on_click(self, event):
        if len(self.seeds) >= self.MAX_CLICKS:
            self.status_var.set(f"Max {self.MAX_CLICKS} clicks reached — confirm or reset")
            return
        orig_x = event.x / self.scale
        orig_y = event.y / self.scale
        self.seeds.append((orig_x, orig_y))

        r = 8
        marker = self.canvas.create_oval(
            event.x - r, event.y - r, event.x + r, event.y + r,
            outline="red", width=2, fill=""
        )
        num = self.canvas.create_text(event.x, event.y, text=str(len(self.seeds)), fill="red", font=("Helvetica", 10, "bold"))
        self.markers.extend([marker, num])
        self.status_var.set(f"Clicks: {len(self.seeds)} / {self.MAX_CLICKS}")

    def _reset(self):
        self.seeds.clear()
        for m in self.markers:
            self.canvas.delete(m)
        self.markers.clear()
        self.status_var.set("Clicks: 0 / 2")

    def _confirm(self):
        if not self.seeds:
            self.status_var.set("⚠️  Click at least one background area first!")
            return
        self.result = "process"
        self.root.quit()

    def _skip(self):
        self.result = "skip"
        self.root.quit()

    def _quit(self):
        self.result = "quit"
        self.root.quit()

    def run(self):
        self.root.mainloop()
        return self.result, self.seeds


def process_image(path: Path, seeds: list, threshold: int = 40):
    img = Image.open(path).convert("RGBA")
    img_array = np.array(img)
    mask = flood_fill_from_seeds(img_array, seeds, threshold)
    img_array[mask, 3] = 0
    out_path = path.with_stem(path.stem + "__processed").with_suffix(".png")
    Image.fromarray(img_array).save(out_path)
    return out_path


def main():
    if len(sys.argv) > 1:
        folder = Path(sys.argv[1])
    else:
        folder = Path(".")

    if not folder.is_dir():
        print(f"Error: '{folder}' is not a directory.")
        sys.exit(1)

    threshold = int(sys.argv[2]) if len(sys.argv) > 2 else 40

    extensions = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}
    images = sorted(f for f in folder.iterdir() if f.suffix.lower() in extensions and f.is_file())

    if not images:
        print("No images found.")
        sys.exit(0)

    old_dir = folder / "old_imgs"
    old_dir.mkdir(exist_ok=True)

    processed = skipped = 0

    root = tk.Tk()

    for img_path in images:
        for widget in root.winfo_children():
            widget.destroy()

        reviewer = ImageReviewer(root, img_path, threshold)
        result, seeds = reviewer.run()

        if result == "quit":
            print("Quitting.")
            break
        elif result == "skip":
            print(f"Skipped: {img_path.name}")
            skipped += 1
            continue
        else:
            print(f"Processing: {img_path.name} with {len(seeds)} seed(s)")
            temp_out = process_image(img_path, seeds, threshold)
            dest = old_dir / img_path.name
            shutil.move(str(img_path), dest)
            final = img_path.with_suffix(".png")
            temp_out.rename(final)
            print(f"  Saved: {final.name}  |  Original → old_imgs/{img_path.name}")
            processed += 1

    root.destroy()
    print(f"\nDone. {processed} processed, {skipped} skipped.")


if __name__ == "__main__":
    main()