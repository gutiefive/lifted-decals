"""
Lifted Decals — Helmet Logo processing pipeline.

Steps:
  1. Remove background (rembg / u2net)
  2. Vectorize to SVG (scikit-image contour tracing)
  3. Configure helmet decal options
  4. Generate STL + 3MF
"""

import uuid
from pathlib import Path
from typing import Dict, Any

import numpy as np
from PIL import Image, ImageFilter
from lxml import etree
from rembg import remove, new_session

from trace_svg import trace_image_to_svg
from svg_to_stl import svg_to_stl, build_color_meshes
from threemf import generate_3mf, generate_3mf_from_meshes
from number_renderer import build_number_mesh, offset_meshes, mesh_x_bounds

UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


def _job_dir(job_id: str) -> Path:
    d = UPLOAD_DIR / job_id
    d.mkdir(exist_ok=True)
    return d


def new_job(file_bytes: bytes, filename: str) -> str:
    job_id = uuid.uuid4().hex[:12]
    d = _job_dir(job_id)
    ext = Path(filename).suffix.lower() or ".png"
    src = d / f"original{ext}"
    src.write_bytes(file_bytes)
    return job_id


def _has_transparency(img: Image.Image, threshold: float = 0.05) -> bool:
    if img.mode != "RGBA":
        return False
    alpha = np.array(img)[:, :, 3]
    transparent_ratio = np.sum(alpha < 128) / alpha.size
    return transparent_ratio > threshold


def step_remove_bg(job_id: str) -> str:
    d = _job_dir(job_id)
    originals = list(d.glob("original.*"))
    if not originals:
        raise FileNotFoundError("Original image not found")
    src_path = originals[0]

    img = Image.open(src_path).convert("RGBA")

    # Clamp oversized images first (rembg works best under 2048)
    max_side = 2048
    if max(img.size) > max_side:
        ratio = max_side / max(img.size)
        img = img.resize(
            (int(img.width * ratio), int(img.height * ratio)), Image.LANCZOS
        )

    out_path = d / "transparent.png"

    if _has_transparency(img):
        img.save(str(out_path))
    else:
        session = new_session("u2net")
        result = remove(img, session=session)
        result.save(str(out_path))

    # Smart upscaling: blur at native resolution first, then upscale.
    # A Gaussian blur at native res smooths actual pixel boundaries,
    # so the upscaled image has genuinely smooth edges rather than
    # interpolated staircases. The blur radius scales with how much
    # upscaling is needed — tiny images get stronger smoothing.
    TARGET = 2400
    result_img = Image.open(str(out_path))
    native_max = max(result_img.size)

    if native_max < TARGET:
        upscale_ratio = TARGET / native_max

        # Gentle pre-blur at native resolution smooths pixel staircase
        # edges before upscaling. Keep radius small enough to preserve
        # thin features like outlines (which may be only 1-2px wide).
        blur_radius = min(1.2, upscale_ratio * 0.12)
        if blur_radius >= 0.3:
            result_img = result_img.filter(ImageFilter.GaussianBlur(radius=blur_radius))

        new_size = (int(result_img.width * upscale_ratio),
                    int(result_img.height * upscale_ratio))
        result_img = result_img.resize(new_size, Image.LANCZOS)
        result_img.save(str(out_path))

    return str(out_path)


def step_vectorize(job_id: str) -> str:
    d = _job_dir(job_id)
    png_path = d / "transparent.png"
    if not png_path.exists():
        raise FileNotFoundError("Transparent PNG not found – run remove_bg first")

    svg_path = str(d / "logo.svg")

    trace_image_to_svg(
        str(png_path),
        svg_path,
        max_colors=3,
        alpha_threshold=128,
    )

    return svg_path


def get_logo_colors(job_id: str):
    """Return logo fill colors from the traced SVG, ordered by path area."""
    d = _job_dir(job_id)
    svg_path = d / "logo.svg"
    if not svg_path.exists():
        raise FileNotFoundError("SVG not found - run vectorize first")

    tree = etree.parse(str(svg_path))
    root = tree.getroot()
    ns = {"svg": "http://www.w3.org/2000/svg"}
    paths = root.findall(".//svg:path", ns) or root.findall(".//path")

    colors = {}
    for path in paths:
        fill = path.get("fill", "#000000").lower()
        if fill in ("none", "transparent"):
            continue
        # Longer path data is a good lightweight proxy for color region size.
        colors[fill] = colors.get(fill, 0) + len(path.get("d", ""))

    return [
        {"value": color, "label": color.upper()}
        for color, _ in sorted(colors.items(), key=lambda item: item[1], reverse=True)
    ]


def _save_stl(all_triangles, stl_path):
    """Write a list of triangles to an STL file."""
    from stl import mesh as stl_mesh_mod

    tri_array = np.array(all_triangles)
    m = stl_mesh_mod.Mesh(np.zeros(len(tri_array), dtype=stl_mesh_mod.Mesh.dtype))
    for i, tri in enumerate(tri_array):
        m.vectors[i] = tri
    m.update_normals()
    m.save(stl_path)


def step_generate_stl(job_id: str, config: Dict[str, Any] = None) -> str:
    """Generate STL + 3MF for a helmet decal, optionally with a number."""
    d = _job_dir(job_id)
    svg_path = d / "logo.svg"
    if not svg_path.exists():
        raise FileNotFoundError("SVG not found – run vectorize first")

    png_path = d / "transparent.png"
    png_str = str(png_path) if png_path.exists() else None

    stl_path = str(d / "logo.stl")
    tmf_path = str(d / "logo.3mf")

    cfg = config or {}
    target_size = float(cfg.get("target_size", "85"))
    base_thickness = float(cfg.get("base_thickness", "1.2"))
    logo_height = float(cfg.get("logo_height", "1.6"))

    # Build logo mesh
    logo_colors, logo_base = build_color_meshes(
        str(svg_path),
        target_size_mm=target_size,
        base_thickness=base_thickness,
        logo_height=logo_height,
        margin=1.5,
        rdp_epsilon=0.08,
        png_path=png_str,
    )

    number_text = cfg.get("number", "").strip()
    number_font = cfg.get("number_font", "block")
    number_size = float(cfg.get("number_size", "35"))
    number_color = (cfg.get("number_color") or "").strip()
    if not number_color and logo_colors:
        number_color = logo_colors[0]["color"]

    if number_text:
        # Build number mesh
        num_colors, num_base = build_number_mesh(
            d,
            number_text,
            number_font,
            number_color,
            target_height_mm=number_size,
            base_thickness=base_thickness,
            logo_height=logo_height,
        )

        # Place number to the right of the logo with a gap
        _, logo_x_max = mesh_x_bounds(logo_colors, logo_base)
        num_x_min, _ = mesh_x_bounds(num_colors, num_base)
        gap_mm = 5.0
        x_offset = logo_x_max - num_x_min + gap_mm

        num_colors, num_base = offset_meshes(num_colors, num_base, x_offset)

        # Combine all meshes — number gets its own color entry and base
        all_colors = logo_colors + num_colors
        all_base_tris = logo_base["triangles"] + num_base["triangles"]
        combined_base = {
            "color": "#cccccc",
            "id": "base-plate",
            "triangles": all_base_tris,
        }

        # STL export
        all_triangles = []
        for cm in all_colors:
            all_triangles.extend(cm.get("top_triangles", cm["triangles"]))
        all_triangles.extend(combined_base["triangles"])
        _save_stl(all_triangles, stl_path)

        # 3MF export
        generate_3mf_from_meshes(all_colors, combined_base, tmf_path)
    else:
        # Logo only — same as before
        all_triangles = []
        for cm in logo_colors:
            all_triangles.extend(cm.get("top_triangles", cm["triangles"]))
        all_triangles.extend(logo_base["triangles"])
        _save_stl(all_triangles, stl_path)

        generate_3mf_from_meshes(logo_colors, logo_base, tmf_path)

    return stl_path


def get_file_path(job_id: str, filename: str) -> Path:
    p = _job_dir(job_id) / filename
    if not p.exists():
        raise FileNotFoundError(f"{filename} not found for job {job_id}")
    return p
