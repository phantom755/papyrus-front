"""Make standalone comparison figures and the optional offline viewer assets."""

import argparse
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .surfaces import METHODS, SITES

PAPER = "#08171e"
WHITE = "#f3f6f2"
MUTED = "#afc4cc"
FINE = "#40525b"
CYAN = "#46e2d7"
HONEY = "#ffd16b"
NAMES = ("Thin plate", "Geometric front", "Papyrus Front", "Reference mesh")
KEYS = (
    "Linear continuation",
    "Before correction",
    "With learned correction",
    "Withheld from the solver",
)
INK = ("#ff998a", "#9fc5ff", CYAN, HONEY)
SEQUENCES = ("w058-L1", "w058-L0", "w059-L0", "w059-L2", "0211", "0841", "1447")


@lru_cache
def font(size, weight=0):
    options = [
        ("segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf"),
        ("seguisb.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"),
        ("consola.ttf", "DejaVuSansMono.ttf", "Courier New.ttf"),
    ][weight]
    for name in options:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def title(key):
    code, _ = SITES[key]
    short = key.replace("-", "  /  ")
    return (
        f"PHerc.{code}  /  {short}" if code == "0139" else f"PHerc.{code}  /  forward"
    )


def metric(um):
    return f"{um:.3f} µm per voxel"


def draw_label(draw, point, string, size, weight=0, color=WHITE, right=False):
    draw.text(
        point,
        string,
        font=font(size, weight),
        fill=color,
        anchor="ra" if right else "la",
    )


def lines(draw, segments, ratio, origin, color, width=2):
    pos = np.array(origin, dtype=np.float64)
    for seg in segments:
        path = np.asarray(seg).reshape(2, 2) * ratio + pos
        draw.line(tuple(path.ravel()), fill=color, width=width)


def overlay(img, paths, method, kind, ratio, origin, ref=True):
    width, height = img.size
    inner = img.resize((width * 2, height * 2), Image.Resampling.BICUBIC).convert("RGB")
    draw = ImageDraw.Draw(inner)
    shift = (np.asarray(origin) + 0.5) * 2 - 0.5
    if ref and method != "reference":
        lines(draw, paths["reference"][kind], 2 * ratio, shift, PAPER, 8)
        lines(draw, paths["reference"][kind], 2 * ratio, shift, HONEY, 5)
    color = INK[METHODS.index(method)]
    lines(draw, paths[method][kind], 2 * ratio, shift, PAPER, 7)
    lines(draw, paths[method][kind], 2 * ratio, shift, color, 4)
    return inner.resize((width, height), Image.Resampling.LANCZOS)


def badge(img, length, legend):
    draw = ImageDraw.Draw(img)
    pixels = round(length)
    end = max(pixels, 60)
    y = img.height - 22
    draw.rectangle((9, y - 18, 28 + end, y + 13), fill=PAPER)
    draw.line((18, y + 5, 18 + pixels, y + 5), fill=WHITE, width=3)
    draw_label(draw, (18, y - 17), legend, 14, 1)
    return img


def bundle(src, key, out):
    folder = src / key
    meta = json.loads((folder / "sections.json").read_text())
    surfaces = [Image.open(folder / (k + ".png")).convert("L") for k in METHODS]
    w, h = surfaces[0].size
    atlas = Image.new("L", (2 * w, 2 * h))
    for i, q in enumerate(surfaces):
        atlas.paste(q, (w * (i % 2), h * (i // 2)))
    atlas.save(out / (key + "-surfaces.jpg"), quality=93, subsampling=0, optimize=True)
    axial = [Image.open(folder / f"axial-{idx}.png").convert("L") for idx in (0, 1)]
    joint = Image.new("L", (axial[0].width, axial[0].height * 2))
    for i, q in enumerate(axial):
        joint.paste(q, (0, q.height * i))
    joint.save(out / (key + "-sections.png"), optimize=True)
    meta.update(
        {"id": key, "title": title(key), "code": SITES[key][0], "pixels": [w, h]}
    )
    return meta, surfaces, axial


def panel(item, surfaces, axial, out, index):
    um = item["pitch_um"]
    key = item["id"]
    name = {"w059-L0": "ring repair", "w059-L2": "failure case"}.get(
        key, "edge extension"
    )
    info = item["sections"][0]
    ww, hh = info["bounds"]
    width_mm = (ww - 1) * 5.07 * um / 1000.0
    height_mm = (hh - 1) * 5.07 * um / 1000.0
    pad, gap, col = 44, 16, 462
    page_width = 2 * pad + 4 * col + 3 * gap
    ht = round(col * surfaces[0].height / surfaces[0].width)
    start = 216
    middle = start + ht + 22
    lower = middle + 239
    foot = lower + 350
    img = Image.new("RGB", (page_width, foot + 90), PAPER)
    d = ImageDraw.Draw(img)
    draw_label(
        d,
        (pad, 22),
        f"PAPYRUS FRONT    /    SURFACE STUDY   {index + 1:02d}    /    {name.upper()}",
        20,
        2,
        CYAN,
    )
    draw_label(d, (pad, 51), item["title"], 43, 1)
    draw_label(
        d,
        (page_width - pad, 38),
        f"{width_mm:.1f} × {height_mm:.1f} mm nominal target",
        26,
        1,
        WHITE,
        True,
    )
    draw_label(
        d, (page_width - pad, 80), metric(um) + "   /   native CT", 20, 0, MUTED, True
    )
    d.line((pad, 124, page_width - pad, 124), fill=FINE, width=2)
    draw_label(
        d, (pad, middle), "SAME CENTRAL CROP    /    UNWRAPPED FIBERS", 18, 2, MUTED
    )
    left, top, z = info["origin"]
    draw_label(
        d,
        (pad, lower),
        f"XY SECTION    /    Z = {z}    /    X = {left}–{left + 639}    Y = {top}–{top + 399}",
        18,
        2,
        MUTED,
    )
    draw_label(
        d,
        (page_width - pad, lower),
        "Gold shows the reference where the traces separate.",
        18,
        0,
        HONEY,
        True,
    )
    for i, name in enumerate(METHODS):
        x = pad + i * (gap + col)
        draw_label(d, (x, 139), NAMES[i], 26, 1, INK[i])
        detail = KEYS[i]
        if name == "thin" and key == "w059-L0":
            detail = "Bending energy only"
        draw_label(d, (x, 176), detail, 19, 0, MUTED)
        sheet = surfaces[i].resize((col, ht), Image.Resampling.LANCZOS).convert("RGB")
        # The surface line records the part of this slice inside the XY view.
        ratio = (col - 1) / (ww - 1)
        sheet = overlay(sheet, info["paths"], name, "uv", ratio, (0, 0), ref=False)
        badge(sheet, col / width_mm, "1 mm")
        img.paste(sheet, (x, start))
        w, h = surfaces[i].size
        patch = surfaces[i].crop(
            ((w - col) // 2, (h - 180) // 2, (w - col) // 2 + col, (h - 180) // 2 + 180)
        )
        img.paste(patch.convert("RGB"), (x, middle + 35))
        xy = axial[0].resize((col, round(col * 400 / 640)), Image.Resampling.LANCZOS)
        xy = overlay(xy, info["paths"], name, "xy", col / 640, (0, 0))
        badge(xy, col * 1000 / (640 * um), "1 mm")
        img.paste(xy, (x, lower + 37))
    d.line((pad, foot, page_width - pad, foot), fill=FINE, width=1)
    draw_label(
        d,
        (pad, foot + 12),
        "Native scan, mean of three depth samples at −2, 0 and +2 voxels. The same contrast settings apply throughout. Black can include the masked volume.",
        19,
        0,
        MUTED,
    )
    draw_label(
        d,
        (pad, foot + 44),
        "Derived from Vesuvius Challenge data    /    CC BY-NC 4.0    /    See DATA.md for mesh provenance and attribution.",
        18,
        0,
        MUTED,
    )
    img.save(out / (key + "-comparison.jpg"), quality=95, subsampling=0, optimize=True)


def build(src, out, order=SEQUENCES):
    out.mkdir(exist_ok=True, parents=True)
    metadata = []
    for i, site in enumerate(order):
        meta, surfaces, axial = bundle(src, site, out)
        panel(meta, surfaces, axial, out, i)
        metadata.append(meta)
        print(site, meta["pixels"], flush=True)
    if len(metadata) == len(SEQUENCES):
        (out / "catalog.js").write_text(
            "window.PAPYRUS_STUDIES = "
            + json.dumps(metadata, separators=(",", ":"))
            + ";\n",
            encoding="utf-8",
            newline="\n",
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("views", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    build(args.views, args.output)
