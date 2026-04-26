"""
Render helmet numbers as 3D-printable meshes.

Pipeline: text → high-res transparent PNG → SVG trace → 3D mesh.
The number mesh is generated independently from the logo and placed
beside it in the final output, not connected.
"""

from pathlib import Path
from typing import Tuple, List

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from trace_svg import trace_image_to_svg
from svg_to_stl import build_color_meshes


FONTS = {
    "block":   {"file": "impact.ttf",   "label": "Block (Impact)"},
    "modern":  {"file": "arialbd.ttf",  "label": "Modern (Arial Bold)"},
    "classic": {"file": "timesbd.ttf",  "label": "Classic (Times Bold)"},
}

# Render size — large enough for clean tracing
RENDER_HEIGHT = 800
PADDING = 40


def _hex_to_rgba(hex_color: str):
    """Convert #RRGGBB or #RRGGBBAA to an RGBA tuple."""
    color = (hex_color or "#000000").strip().lstrip("#")
    if len(color) == 3:
        color = "".join(ch * 2 for ch in color)
    if len(color) == 6:
        color += "FF"
    if len(color) != 8:
        color = "000000FF"
    return tuple(int(color[i:i + 2], 16) for i in range(0, 8, 2))


def render_number_png(text: str, font_key: str, color: str, output_path: str) -> str:
    """Render number text as a high-res transparent PNG."""
    font_info = FONTS.get(font_key, FONTS["block"])
    font_file = font_info["file"]

    font_size = RENDER_HEIGHT - PADDING * 2
    try:
        font = ImageFont.truetype(font_file, font_size)
    except OSError:
        font = ImageFont.truetype("arial.ttf", font_size)

    # Measure text to size the canvas
    dummy = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    canvas_w = text_w + PADDING * 2
    canvas_h = text_h + PADDING * 2

    img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    x = PADDING - bbox[0]
    y = PADDING - bbox[1]
    draw.text((x, y), text, fill=_hex_to_rgba(color), font=font)

    img.save(output_path)
    return output_path


def build_number_mesh(
    job_dir: Path,
    text: str,
    font_key: str,
    color: str,
    target_height_mm: float,
    base_thickness: float,
    logo_height: float,
    margin: float = 1.5,
    rdp_epsilon: float = 0.08,
) -> Tuple[List[dict], dict]:
    """
    Render a number, trace it, and build a 3D mesh.

    Returns (color_meshes, base_plate) in the same format as
    build_color_meshes, so it can be combined with the logo output.
    """
    num_png = str(job_dir / "number.png")
    num_svg = str(job_dir / "number.svg")

    render_number_png(text, font_key, color, num_png)

    trace_image_to_svg(
        num_png,
        num_svg,
        max_colors=1,
        alpha_threshold=128,
    )

    color_meshes, base_plate = build_color_meshes(
        num_svg,
        target_size_mm=target_height_mm,
        base_thickness=base_thickness,
        logo_height=logo_height,
        margin=margin,
        rdp_epsilon=rdp_epsilon,
        png_path=num_png,
    )

    return color_meshes, base_plate


def offset_meshes(color_meshes: List[dict], base_plate: dict, x_offset: float):
    """Shift all triangle vertices by x_offset in the X direction."""
    def _shift_tris(tris):
        return [[[v[0] + x_offset, v[1], v[2]] for v in tri] for tri in tris]

    shifted_colors = []
    for cm in color_meshes:
        shifted = dict(cm)
        shifted["triangles"] = _shift_tris(cm["triangles"])
        if "top_triangles" in cm:
            shifted["top_triangles"] = _shift_tris(cm["top_triangles"])
        if "gray_triangles" in cm:
            shifted["gray_triangles"] = _shift_tris(cm["gray_triangles"])
        shifted_colors.append(shifted)

    shifted_base = dict(base_plate)
    shifted_base["triangles"] = _shift_tris(base_plate["triangles"])

    return shifted_colors, shifted_base


def mesh_x_bounds(color_meshes: List[dict], base_plate: dict) -> Tuple[float, float]:
    """Get the min/max X coordinates across all triangles."""
    all_x = []
    for cm in color_meshes:
        for tri in cm["triangles"]:
            for v in tri:
                all_x.append(v[0])
    for tri in base_plate["triangles"]:
        for v in tri:
            all_x.append(v[0])
    return min(all_x), max(all_x)
