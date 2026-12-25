"""Draws the pictures of the README again, from the scenes in this folder, into docs/assets.

uv run --no-project --with pillow docs/art/make_assets.py path/to/bf.exe [NAME ...]
Run it from the repository folder, with the Blood compiler on PATH. `bf` is https://github.com/tuancookiez-hub/bloodyframes.
"""
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

HERE, OUT = Path("docs/art"), Path("docs/assets")
# scene: (frames, the frame of the still or None). Every scene runs at 20 frames per second.
SCENES = {
    "banner": (160, 100), "banner-mobile": (160, 100), "how": (80, 60), "how-mobile": (80, 60),
    "features": (80, 36), "features-mobile": (80, 36), "size": (1, 0), "size-mobile": (1, 0),
    "size-android": (1, 0), "size-android-mobile": (1, 0), "social": (1, 0),
}


def palette():
    """The inks of blood.blood and the steps between those that touch. Few colours keep lossless films small and sharp."""
    ground, blood, light, dark, glint = "0a0a0a", "dc1f3a", "ff4258", "7a0f20", "ffe3dc"
    bone, bone_dark, bone_light, bone_glint = "d9ccac", "7d6c4e", "efe6cf", "fffaf0"
    text, quiet, line, sand, panel, hatch = "e3e1dd", "a8a195", "686868", "d1bc8c", "161412", "3a3937"
    pairs = [(ground, blood, 6), (blood, light, 3), (blood, dark, 4), (ground, dark, 3), (blood, glint, 4), (ground, text, 8),
             (ground, quiet, 6), (ground, line, 4), (panel, sand, 4), (ground, light, 4), (ground, hatch, 3), (panel, text, 3),
             (ground, bone, 8), (bone, bone_dark, 4), (bone, bone_light, 3), (bone, bone_glint, 4), (ground, bone_dark, 4), (bone, blood, 5),
             (ground, bone_light, 5), (bone_dark, blood, 3),
             (panel, bone, 5), (panel, blood, 4), (panel, bone_dark, 3), (dark, bone, 3), (dark, text, 3)]
    colors = []
    for a, b, steps in pairs:
        a, b = bytes.fromhex(a), bytes.fromhex(b)
        for n in range(steps + 1):
            c = tuple(round(x + (y - x) * n / steps) for x, y in zip(a, b))
            if c not in colors:
                colors.append(c)
    im = Image.new("P", (1, 1))
    im.putpalette([v for c in colors for v in c] + list(colors[0]) * (256 - len(colors)))
    return im


INKS = palette()


def draw(bf, scene, frame, folder):
    out = Path(folder) / f"{frame}.png"
    done = subprocess.run([bf, "still", str(HERE / f"{scene}.blood"), str(frame), str(out)], capture_output=True, text=True)
    if done.returncode or not out.exists():
        sys.exit(f"{scene}, frame {frame}: {done.stderr}")
    with Image.open(out) as im:
        im = im.convert("RGB")
        return im.quantize(palette=INKS, dither=Image.Dither.NONE)


def main():
    bf, names = str(Path(sys.argv[1]).resolve()), sys.argv[2:] or list(SCENES)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        count, still = SCENES[name]
        with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(3) as pool:
            # The first frame compiles the scene, the others find it ready.
            frames = [draw(bf, name, 0, folder), *pool.map(lambda n: draw(bf, name, n, folder), range(1, count))]
        if still is not None:
            frames[still].save(OUT / f"{name}.png", optimize=True)
        if count > 1:
            frames = [im.convert("RGB") for im in frames]
            frames[0].save(OUT / f"{name}.webp", save_all=True, append_images=frames[1:], duration=50, loop=0, lossless=True, quality=70, method=4)
        for made in sorted(OUT.glob(f"{name}.*")):
            print(made.as_posix(), f"{made.stat().st_size / 1e6:.2f} MB")


main()
