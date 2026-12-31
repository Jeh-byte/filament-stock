"""3D-printed swatch tags for Filament Stock (2026-12-15).

Each tag is a 68 x 34 mm Bambu-style swatch printed in that filament: colour name,
brand + material, print temp and HEX raised on top, a flat back for gluing to
the spool (no hang hole, 2026-12-15), and a 4-step
thickness strip (0.4 / 0.8 / 1.2 / 1.6 mm) to show how see-through the colour is.

Tags go one per file (or 4 to a plate, one per toolhead) for the Creator 5 Pro, Snapmaker U1 or Bambu,
split by material (PETG / PLA / ASA), written with the shared Flash Studio
writer so each file opens ready to slice with the colours already set.
"""
from __future__ import annotations

import os
import re
import sys
from datetime import datetime
from pathlib import Path

DOCS = Path.home() / "Documents"
sys.path.insert(0, str(DOCS / "Peptide Cap Maker"))
sys.path.insert(0, str(DOCS / "My Filaments"))
import cap_builder as cb  # noqa: E402
import flash_studio as fs  # noqa: E402
from manifold3d import Manifold  # noqa: E402
from shapely import affinity  # noqa: E402
from shapely.geometry import Point, box  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent / "Tags"
FONT = r"C:\Windows\Fonts\arialbd.ttf"

W, H, T, R = 68.0, 34.0, 2.0, 3.5        # tag size, base thickness, corner radius
RAISE = 0.6                               # raised writing
STEPS = [0.4, 0.8, 1.2, 1.6]              # thickness strip, bottom right
STEP_X0, STEP_H = 34.0, 7.5
GAP = 8.0

PRINTERS = {"BAMBU": "Bambu Studio", "C5P": "Flash Studio (Creator 5 Pro)", "U1": "Snapmaker U1"}
# Bambu (2026-12-16): no ready-made project settings; the tag goes on AMS slot 1, writing on
# slot 2, and Bambu Studio's print dialog maps them to whatever is loaded in the AMS.
BAMBU_HEADS = [["Tag colour", "#888888"], ["Black", "#1B1B1B"], ["White", "#F4F4F2"], ["Gray", "#A3A8AB"]]
BAMBU_PS = {"printable_area": ["0x0", "256x0", "256x256", "0x256"], "prime_tower_width": "35"}


def _heads(printer: str) -> list:
    return [list(h) for h in BAMBU_HEADS] if printer == "BAMBU" else fs.heads(printer)


def _strip_settings(path: str) -> None:
    """Bambu: drop the Flash/Snapmaker project settings so Bambu Studio uses its own printer."""
    import zipfile
    tmp = path + ".tmp"
    with zipfile.ZipFile(path) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            if it.filename != "Metadata/project_settings.config":
                zo.writestr(it, zi.read(it.filename))
    os.replace(tmp, path)

_cap_h = None


def _cap_height():
    global _cap_h
    if _cap_h is None:
        b = cb.text_shape("H", FONT).bounds
        _cap_h = b[3] - b[1]
    return _cap_h


def _text(s, x, y, cap, max_w, align="left", min_cap=2.4):
    """Text polygon with its baseline at y, shrunk to fit max_w (never below min_cap)."""
    shp = cb.text_shape(s, FONT)
    if shp.is_empty:
        return shp
    b = shp.bounds
    k = cap / _cap_height()
    if (b[2] - b[0]) * k > max_w:
        k = max(min_cap / _cap_height(), max_w / (b[2] - b[0]))
    shp = affinity.scale(shp, k, k, origin=(0, 0))
    b = shp.bounds
    dx = x - b[0] if align == "left" else x - b[2]
    return affinity.translate(shp, dx, y)


def _rounded_rect(w, h, r):
    return box(r, r, w - r, h - r).buffer(r, resolution=16)


INK = {"black": "#1B1B1B", "white": "#F4F4F2"}


def ink_for(hexc: str, writing: str = "auto") -> str:
    """Writing colour: black on light tags, white on dark ones (same test as the paper labels)."""
    if writing in INK:
        return INK[writing]
    h = str(hexc).lstrip("#")
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return INK["black"]
    return INK["black"] if .299 * r + .587 * g + .114 * b > 150 else INK["white"]


def _head_near(hexc: str, printer: str, avoid=()) -> int:
    """1-based head whose loaded colour is closest, skipping heads in avoid."""
    rgb = fs._rgb(hexc)
    best, best_d = None, 1e9
    for i, (_, hx) in enumerate(_heads(printer), 1):
        if i in avoid:
            continue
        c = fs._rgb(hx)
        d = 2 * (rgb[0] - c[0]) ** 2 + 4 * (rgb[1] - c[1]) ** 2 + 3 * (rgb[2] - c[2]) ** 2
        if d < best_d:
            best, best_d = i, d
    return best or 1


def build_tag(tag: dict, split: bool = False):
    """tag: {name, brand, mat, hex, temp} -> trimesh, centred on x/y, bottom at z = 0.
    split=True -> (tag body, raised writing) as two meshes, so the writing can be another colour."""
    outline = _rounded_rect(W, H, R)
    body = Manifold.extrude(cb._shape_to_cross_section(outline), T)
    sw = (W - STEP_X0) / len(STEPS)
    for k, z in enumerate(STEPS):   # cut the strip down to each step height
        cut = Manifold.cube([sw + (1 if k == len(STEPS) - 1 else 0.001), STEP_H + 1, T]).translate(
            [STEP_X0 + k * sw, -1, z])
        body = body - cut
    lines = [
        _text(tag.get("name", ""), 4, 17.5, 6.5, W - 8),
        _text(" · ".join(x for x in (tag.get("brand", ""), tag.get("mat", "")) if x), 4, 10.3, 4.2, W - 8),
        _text(tag.get("temp", ""), 4, 2.2, 3.8, STEP_X0 - 6),
        _text(str(tag.get("hex", "")).upper(), W - 4, 27.0, 3.6, W - 8, align="right"),
    ]
    text = None
    for shp in lines:
        if shp is None or shp.is_empty:
            continue
        shp = shp.intersection(_rounded_rect(W, H, R).buffer(-1.2))
        if shp.is_empty:
            continue
        t = Manifold.extrude(cb._shape_to_cross_section(shp), RAISE).translate([0, 0, T])
        text = t if text is None else text + t
    if not split:
        m = cb._manifold_to_trimesh(body + text if text is not None else body)
        m.apply_translation([-W / 2, -H / 2, 0])
        return m
    out = []
    for part in (body, text):
        m = cb._manifold_to_trimesh(part) if part is not None else None
        if m is not None:
            m.apply_translation([-W / 2, -H / 2, 0])
        out.append(m)
    return tuple(out)


def material_of(mat: str) -> str:
    m = str(mat).upper()
    if "PLA" in m:
        return "PLA"
    if "ASA" in m or "ABS" in m:
        return "ASA"
    return "PETG"


def _bed_centre(ps) -> tuple:
    try:
        pts = [tuple(map(float, p.split("x"))) for p in ps.get("printable_area", [])]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    except Exception:
        return 128.0, 128.0


def _safe(s):
    return re.sub(r'[\\/:*?"<>|]+', "", s).strip()[:60]


def make_tags(tags: list, printer: str = "C5P", per: int = 1, writing: str = "auto") -> dict:
    """Write the tag files. per=1: one file per colour (2026-12-16, the user prints them one at a
    time), the tag on whichever head holds the closest colour. per=4: plates of 4, heads T1-T4.
    writing: "auto" (black on light tags, white on dark), "black", "white", or "same" (one colour).
    With a writing colour, per=4 plates hold 3 tags (T1-T3) and the writing goes on T4.
    Returns {"folder", "files": [{file, material, colours}], "printer"}."""
    if printer not in PRINTERS:
        printer = "C5P"
    per = 4 if per == 4 else 1
    folder = OUT_DIR / datetime.now().strftime("%Y-%m-%d %H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    groups = {}
    for t in tags:
        groups.setdefault(material_of(t.get("mat", "")), []).append(t)
    files = []
    for mat in ("PETG", "PLA", "ASA"):
        g = groups.get(mat, [])
        if not g:
            continue
        ps = BAMBU_PS if printer == "BAMBU" else fs.settings_for(printer, mat)
        cx, cy = _bed_centre(ps)
        if per == 1:
            loaded = [h[1] for h in _heads(printer)]
            for t in g:
                hx = t.get("hex", "#888888")
                head = 1 if printer == "BAMBU" else fs.nearest_head(hx, printer)
                cols = list(loaded)
                cols[head - 1] = hx
                label = f'{t.get("brand", "")} {t.get("name", "")}'.strip()
                if writing == "same":
                    parts, note = [(build_tag(t), label, head)], [f"T{head}: {label}"]
                else:
                    ink = ink_for(hx, writing)
                    th = _head_near(ink, printer, avoid=(head,))
                    cols[th - 1] = ink
                    body, text = build_tag(t, split=True)
                    parts = [(body, label, head), (text, "Writing", th)]
                    note = [f"T{head}: {label}", f"T{th}: {'white' if ink == INK['white'] else 'black'} (writing)"]
                objs = [dict(name=f"Tag - {label}", transform=f"1 0 0 0 1 0 0 0 1 {cx:.3f} {cy:.3f} 0",
                             extruder=head, parts=parts)]
                path, n = str(folder / _safe(f"{mat} - {label}")) + ".3mf", 2
                while os.path.exists(path):   # same colour name twice
                    path, n = str(folder / _safe(f"{mat} - {label} {n}")) + ".3mf", n + 1
                cb.write_flash_3mf(path, objs, ps, cols, title=f"Tag {label}")
                if printer == "BAMBU":
                    _strip_settings(path)
                files.append({"file": path, "material": mat, "colours": note})
            continue
        size = 4 if writing == "same" else 3
        plates = [g[i:i + size] for i in range(0, len(g), size)]
        for n, plate in enumerate(plates, 1):
            if writing == "same":
                ink = None
            else:   # one writing colour for the plate: the one most of its tags want
                inks = [ink_for(t.get("hex", "#888888"), writing) for t in plate]
                ink = max(set(inks), key=inks.count)
            pos = [(-1, 1), (1, 1), (-1, -1), (1, -1)]
            objs = []
            for k, t in enumerate(plate):
                sx, sy = pos[k]
                x, y = cx + sx * (W + GAP) / 2, cy + sy * (H + GAP) / 2
                label = f'{t.get("brand", "")} {t.get("name", "")}'.strip()
                if ink:
                    body, text = build_tag(t, split=True)
                    parts = [(body, label, k + 1), (text, "Writing", 4)]
                else:
                    parts = [(build_tag(t), label, k + 1)]
                objs.append(dict(name=f"Tag - {label}", transform=f"1 0 0 0 1 0 0 0 1 {x:.3f} {y:.3f} 0",
                                 extruder=k + 1, parts=parts))
            names = ", ".join(t.get("name", "") for t in plate)
            path = str(folder / _safe(f"{mat} tags {n} of {len(plates)} - {names}")) + ".3mf"
            cols = [t.get("hex", "#888888") for t in plate] + [h[1] for h in _heads(printer)][len(plate):]
            if ink:
                cols[3] = ink
            cb.write_flash_3mf(path, objs, ps, cols, title=f"Filament tags {mat} {n}")
            if printer == "BAMBU":
                _strip_settings(path)
            note = [f'T{k + 1}: {t.get("brand", "")} {t.get("name", "")}' for k, t in enumerate(plate)]
            if ink:
                note.append(f"T4: {'white' if ink == INK['white'] else 'black'} (writing)")
            files.append({"file": path, "material": mat, "colours": note})
    lines = ["Filament swatch tags", "", "Load the filament in the head shown, then slice and print.", ""]
    for f in files:
        lines.append(Path(f["file"]).name)
        lines += ["   " + c for c in f["colours"]]
        lines.append("")
    (folder / "Which filament goes where.txt").write_text("\n".join(lines), encoding="utf-8")
    return {"folder": str(folder), "files": files, "printer": PRINTERS[printer]}


def open_result(res: dict, printer: str = "C5P") -> None:
    """One file: open it in the slicer. Several: open the folder to pick from."""
    if len(res["files"]) == 1:
        f = res["files"][0]
        choice = ("Bambu Studio" if printer == "BAMBU" else
                  ("Snapmaker U1 - " if printer == "U1" else "Flash Studio (Flashforge) - ") + f["material"])
        fs.open_file(choice, f["file"])
        return
    try:
        os.startfile(res["folder"])
    except Exception:
        pass


if __name__ == "__main__":   # quick test
    r = make_tags([dict(name="Azure Blue V2", brand="Siddament", mat="PETG", hex="#2f6fd0", temp="230–260 °C"),
                   dict(name="Blue Green Orange", brand="Elegoo", mat="PLA Silk", hex="#3a9a8a", temp="200–230 °C"),
                   dict(name="Beige", brand="Elegoo", mat="Rapid PETG", hex="#d8c8a8", temp="240–270 °C")], "C5P")
    print(r)
