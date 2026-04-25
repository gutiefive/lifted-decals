"""
SVG to STL conversion with 3D-print optimization.

Handles: SVG parsing, Ramer-Douglas-Peucker simplification,
earcut triangulation, watertight extrusion, and base plate generation.
"""

import math
import re
from typing import List, Tuple, Optional

import mapbox_earcut as earcut
import numpy as np
from PIL import Image
from lxml import etree
from skimage.measure import find_contours, approximate_polygon
from stl import mesh

# ---------------------------------------------------------------------------
# Ramer-Douglas-Peucker simplification
# ---------------------------------------------------------------------------

def _smooth_contour_for_stl(contour: np.ndarray, target_spacing: float = 1.5) -> np.ndarray:
    """
    Fit a smooth periodic B-spline through a raw marching-squares contour
    and resample at `target_spacing` pixel intervals.
    Used for both SVG color-region boundaries and alpha silhouettes.
    Falls back to the original contour on failure.
    """
    from scipy.interpolate import splprep, splev

    if len(contour) < 6:
        return contour

    if not np.allclose(contour[0], contour[-1], atol=0.5):
        contour = np.vstack([contour, contour[0:1]])

    rows, cols = contour[:, 0], contour[:, 1]
    perimeter = float(np.sum(np.sqrt(np.diff(rows) ** 2 + np.diff(cols) ** 2)))
    if perimeter < 6:
        return contour

    try:
        tck, _ = splprep([rows, cols], s=float(len(contour)) * 1.5, per=True, k=3, quiet=True)
    except Exception:
        return contour

    n_out = max(6, int(perimeter / target_spacing))
    u_new = np.linspace(0, 1, n_out, endpoint=False)
    rows_new, cols_new = splev(u_new, tck)
    return np.column_stack([rows_new, cols_new])


def _perpendicular_dist(pt, line_start, line_end):
    dx = line_end[0] - line_start[0]
    dy = line_end[1] - line_start[1]
    mag_sq = dx * dx + dy * dy
    if mag_sq == 0:
        return math.hypot(pt[0] - line_start[0], pt[1] - line_start[1])
    t = ((pt[0] - line_start[0]) * dx + (pt[1] - line_start[1]) * dy) / mag_sq
    t = max(0, min(1, t))
    proj_x = line_start[0] + t * dx
    proj_y = line_start[1] + t * dy
    return math.hypot(pt[0] - proj_x, pt[1] - proj_y)


def rdp_simplify(points: List[List[float]], epsilon: float) -> List[List[float]]:
    """Simplify a polyline using Ramer-Douglas-Peucker."""
    if len(points) <= 2:
        return points

    d_max = 0.0
    idx = 0
    for i in range(1, len(points) - 1):
        d = _perpendicular_dist(points[i], points[0], points[-1])
        if d > d_max:
            d_max = d
            idx = i

    if d_max > epsilon:
        left = rdp_simplify(points[: idx + 1], epsilon)
        right = rdp_simplify(points[idx:], epsilon)
        return left[:-1] + right
    return [points[0], points[-1]]


# ---------------------------------------------------------------------------
# SVG path tokenizer / parser
# ---------------------------------------------------------------------------

_CMD_RE = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])")
_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")


def _tokenize_path(d: str):
    """Yield (command_char, [numbers]) tuples from an SVG path `d` string."""
    parts = _CMD_RE.split(d)
    for i in range(1, len(parts), 2):
        cmd = parts[i]
        nums = [float(n) for n in _NUM_RE.findall(parts[i + 1] if i + 1 < len(parts) else "")]
        yield cmd, nums


def _sample_cubic(p0, p1, p2, p3, n=8):
    pts = []
    for i in range(1, n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append([x, y])
    return pts


def _sample_quad(p0, p1, p2, n=8):
    pts = []
    for i in range(1, n + 1):
        t = i / n
        u = 1 - t
        x = u**2 * p0[0] + 2 * u * t * p1[0] + t**2 * p2[0]
        y = u**2 * p0[1] + 2 * u * t * p1[1] + t**2 * p2[1]
        pts.append([x, y])
    return pts


def parse_svg_path(d: str) -> List[List[List[float]]]:
    """Parse an SVG path `d` attribute into a list of closed contours."""
    contours: List[List[List[float]]] = []
    current: List[List[float]] = []
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0  # subpath start
    last_ctrl = None
    last_cmd = ""

    for cmd, nums in _tokenize_path(d):
        is_rel = cmd.islower()
        C = cmd.upper()

        if C == "M":
            if current:
                contours.append(current)
                current = []
            pairs = list(zip(nums[0::2], nums[1::2]))
            for j, (x, y) in enumerate(pairs):
                if is_rel and j > 0:
                    cx += x; cy += y
                elif is_rel:
                    cx += x; cy += y
                else:
                    cx, cy = x, y
                if j == 0:
                    sx, sy = cx, cy
                current.append([cx, cy])
            last_ctrl = None

        elif C == "L":
            for x, y in zip(nums[0::2], nums[1::2]):
                if is_rel:
                    cx += x; cy += y
                else:
                    cx, cy = x, y
                current.append([cx, cy])
            last_ctrl = None

        elif C == "H":
            for x in nums:
                cx = cx + x if is_rel else x
                current.append([cx, cy])
            last_ctrl = None

        elif C == "V":
            for y in nums:
                cy = cy + y if is_rel else y
                current.append([cx, cy])
            last_ctrl = None

        elif C == "C":
            i = 0
            while i + 5 < len(nums):
                if is_rel:
                    cp1 = [cx + nums[i], cy + nums[i+1]]
                    cp2 = [cx + nums[i+2], cy + nums[i+3]]
                    ep  = [cx + nums[i+4], cy + nums[i+5]]
                else:
                    cp1 = [nums[i], nums[i+1]]
                    cp2 = [nums[i+2], nums[i+3]]
                    ep  = [nums[i+4], nums[i+5]]
                current.extend(_sample_cubic([cx, cy], cp1, cp2, ep))
                last_ctrl = cp2
                cx, cy = ep
                i += 6

        elif C == "S":
            i = 0
            while i + 3 < len(nums):
                if last_ctrl and last_cmd in ("C", "S", "c", "s"):
                    cp1 = [2 * cx - last_ctrl[0], 2 * cy - last_ctrl[1]]
                else:
                    cp1 = [cx, cy]
                if is_rel:
                    cp2 = [cx + nums[i], cy + nums[i+1]]
                    ep  = [cx + nums[i+2], cy + nums[i+3]]
                else:
                    cp2 = [nums[i], nums[i+1]]
                    ep  = [nums[i+2], nums[i+3]]
                current.extend(_sample_cubic([cx, cy], cp1, cp2, ep))
                last_ctrl = cp2
                cx, cy = ep
                i += 4

        elif C == "Q":
            i = 0
            while i + 3 < len(nums):
                if is_rel:
                    cp = [cx + nums[i], cy + nums[i+1]]
                    ep = [cx + nums[i+2], cy + nums[i+3]]
                else:
                    cp = [nums[i], nums[i+1]]
                    ep = [nums[i+2], nums[i+3]]
                current.extend(_sample_quad([cx, cy], cp, ep))
                last_ctrl = cp
                cx, cy = ep
                i += 4

        elif C == "T":
            i = 0
            while i + 1 < len(nums):
                if last_ctrl and last_cmd in ("Q", "T", "q", "t"):
                    cp = [2 * cx - last_ctrl[0], 2 * cy - last_ctrl[1]]
                else:
                    cp = [cx, cy]
                if is_rel:
                    ep = [cx + nums[i], cy + nums[i+1]]
                else:
                    ep = [nums[i], nums[i+1]]
                current.extend(_sample_quad([cx, cy], cp, ep))
                last_ctrl = cp
                cx, cy = ep
                i += 2

        elif C == "A":
            i = 0
            while i + 6 < len(nums):
                if is_rel:
                    ep = [cx + nums[i+5], cy + nums[i+6]]
                else:
                    ep = [nums[i+5], nums[i+6]]
                current.append(ep)
                cx, cy = ep
                i += 7
            last_ctrl = None

        elif C == "Z":
            if current:
                if current[0] != [sx, sy]:
                    current.append([sx, sy])
                contours.append(current)
                current = []
            cx, cy = sx, sy
            last_ctrl = None

        last_cmd = cmd

    if current:
        contours.append(current)

    return contours


# ---------------------------------------------------------------------------
# SVG file parsing
# ---------------------------------------------------------------------------

def parse_svg(svg_path: str):
    """
    Parse SVG, extract polygon contours grouped by fill color.
    Returns (groups, viewbox_w, viewbox_h) where groups is:
    [{color, id, contours: [[(x,y),...], ...]}, ...]
    """
    tree = etree.parse(svg_path)
    root = tree.getroot()
    ns = {"svg": "http://www.w3.org/2000/svg"}

    vb = root.get("viewBox")
    if vb:
        parts = vb.split()
        vb_w, vb_h = float(parts[2]), float(parts[3])
    else:
        vb_w = float(root.get("width", "100"))
        vb_h = float(root.get("height", "100"))

    color_map = {}
    color_idx = 0

    paths = root.findall(".//svg:path", ns)
    if not paths:
        paths = root.findall(".//path")

    for path_el in paths:
        d = path_el.get("d", "")
        if not d:
            continue
        fill = path_el.get("fill", "#000000")
        style = path_el.get("style", "")
        if "fill:" in style:
            m = re.search(r"fill:\s*([^;]+)", style)
            if m:
                fill = m.group(1).strip()

        if fill.lower() in ("none", "transparent"):
            continue

        contours = parse_svg_path(d)
        if not contours:
            continue

        if fill not in color_map:
            color_idx += 1
            color_map[fill] = {
                "color": fill,
                "id": f"color-{color_idx}",
                "contours": [],
            }
        color_map[fill]["contours"].extend(contours)

    return list(color_map.values()), vb_w, vb_h


# ---------------------------------------------------------------------------
# Triangulation
# ---------------------------------------------------------------------------

def _signed_area(pts):
    n = len(pts)
    area = 0.0
    for i in range(n):
        j = (i + 1) % n
        area += pts[i][0] * pts[j][1]
        area -= pts[j][0] * pts[i][1]
    return area / 2.0


def classify_contours(contours):
    """
    Separate contours into outer boundaries and holes.
    Returns list of (outer, [holes]) tuples.
    """
    outers = []
    holes = []
    for c in contours:
        if len(c) < 3:
            continue
        if _signed_area(c) >= 0:
            outers.append(c)
        else:
            holes.append(c)

    if not outers and holes:
        outers = [h[::-1] for h in holes]
        holes = []

    if not outers:
        return []

    results = [(o, []) for o in outers]
    for h in holes:
        hx, hy = h[0][0], h[0][1]
        best = 0
        for i, (o, _) in enumerate(results):
            if _point_in_polygon(hx, hy, o):
                best = i
                break
        results[best][1].append(h)

    return results


def _point_in_polygon(x, y, poly):
    n = len(poly)
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def triangulate_polygon(outer, holes=None):
    """Triangulate polygon with holes using mapbox earcut. Returns (verts, tris)."""
    all_pts = list(outer)

    # mapbox-earcut v2 expects cumulative end-indices, not per-ring lengths
    cumulative = [len(outer)]
    if holes:
        for h in holes:
            all_pts.extend(h)
            cumulative.append(cumulative[-1] + len(h))

    coords = np.array(all_pts, dtype=np.float64)
    rings = np.array(cumulative, dtype=np.uint32)

    try:
        indices = earcut.triangulate_float64(coords, rings)
    except Exception:
        indices = earcut.triangulate_float32(
            coords.astype(np.float32), rings.astype(np.uint32)
        )

    if len(indices) == 0:
        return np.array(all_pts), np.empty((0, 3), dtype=np.int32)

    tris = np.array(indices, dtype=np.int32).reshape(-1, 3)
    return coords, tris


# ---------------------------------------------------------------------------
# 3D mesh generation
# ---------------------------------------------------------------------------

def _clean_ring(pts, tol=0.01):
    """
    Remove duplicate closing point and consecutive near-duplicate vertices.
    Prevents degenerate zero-area triangles on side walls.
    """
    if len(pts) < 3:
        return pts
    # Remove closing duplicate (last point ≈ first point)
    while len(pts) > 3 and math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]) < tol:
        pts = pts[:-1]
    # Remove consecutive near-duplicates
    cleaned = [pts[0]]
    for i in range(1, len(pts)):
        dx = pts[i][0] - cleaned[-1][0]
        dy = pts[i][1] - cleaned[-1][1]
        if math.hypot(dx, dy) >= tol:
            cleaned.append(pts[i])
    # Also check if last cleaned point ≈ first
    if len(cleaned) > 3 and math.hypot(cleaned[-1][0] - cleaned[0][0], cleaned[-1][1] - cleaned[0][1]) < tol:
        cleaned = cleaned[:-1]
    return cleaned


def _side_walls_from_ring(ring_pts, z_bottom, z_top):
    """
    Build clean side-wall triangles from an ordered ring of 2D points.
    Deduplicates the ring first, then walks it so every quad has
    consistent outward normals.
    """
    ring_pts = _clean_ring(ring_pts)
    if len(ring_pts) < 3:
        return []
    tris = []
    n = len(ring_pts)
    for i in range(n):
        j = (i + 1) % n
        p0, p1 = ring_pts[i], ring_pts[j]
        ta = [p0[0], p0[1], z_top]
        tb = [p1[0], p1[1], z_top]
        ba = [p0[0], p0[1], z_bottom]
        bb = [p1[0], p1[1], z_bottom]
        tris.append([ta, ba, bb])
        tris.append([ta, bb, tb])
    return tris


def _triangulate_cleaned(outer_scaled, holes_scaled):
    """Clean rings and triangulate. Returns (outer_clean, holes_clean, verts_2d, tris)."""
    outer_clean = _clean_ring(list(outer_scaled))
    if len(outer_clean) < 3:
        return None, None, None, None
    holes_clean = []
    if holes_scaled:
        for h in holes_scaled:
            hc = _clean_ring(list(h))
            if len(hc) >= 3:
                holes_clean.append(hc)

    verts_2d, tris = triangulate_polygon(outer_clean, holes_clean if holes_clean else None)
    if len(tris) == 0:
        return None, None, None, None
    return outer_clean, holes_clean, verts_2d, tris


def extrude_faces_only(outer_scaled, holes_scaled, z_bottom, z_top):
    """
    Generate only top and bottom face triangles for a 2D polygon.
    No side walls — those come from the unified silhouette instead,
    eliminating z-fighting between adjacent color regions.
    """
    outer_clean, holes_clean, verts_2d, tris = _triangulate_cleaned(outer_scaled, holes_scaled)
    if verts_2d is None:
        return []

    all_triangles = []

    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        all_triangles.append([
            [verts_2d[a][0], verts_2d[a][1], z_top],
            [verts_2d[b][0], verts_2d[b][1], z_top],
            [verts_2d[c][0], verts_2d[c][1], z_top],
        ])

    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        all_triangles.append([
            [verts_2d[a][0], verts_2d[a][1], z_bottom],
            [verts_2d[c][0], verts_2d[c][1], z_bottom],
            [verts_2d[b][0], verts_2d[b][1], z_bottom],
        ])

    return all_triangles


def _extrude_top_faces_only(outer_scaled, holes_scaled, z_top):
    """
    Generate ONLY top face triangles for a 2D polygon at z_top.
    No bottom faces — the unified body provides the bottom closure,
    avoiding coplanar overlap with the base plate top.
    """
    outer_clean, holes_clean, verts_2d, tris = _triangulate_cleaned(outer_scaled, holes_scaled)
    if verts_2d is None:
        return []

    top_triangles = []
    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        top_triangles.append([
            [verts_2d[a][0], verts_2d[a][1], z_top],
            [verts_2d[b][0], verts_2d[b][1], z_top],
            [verts_2d[c][0], verts_2d[c][1], z_top],
        ])
    return top_triangles


def extrude_watertight_separated(outer_scaled, holes_scaled, z_bottom, z_top):
    """
    Extrude a 2D polygon into a watertight solid, returning top faces
    separately from bottom+walls.  This allows the caller to paint
    the top faces in a colour and everything else in gray.

    Returns (top_tris, other_tris).
    """
    outer_clean, holes_clean, verts_2d, tris = _triangulate_cleaned(outer_scaled, holes_scaled)
    if verts_2d is None:
        return [], []

    top_tris = []
    other_tris = []

    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        top_tris.append([
            [verts_2d[a][0], verts_2d[a][1], z_top],
            [verts_2d[b][0], verts_2d[b][1], z_top],
            [verts_2d[c][0], verts_2d[c][1], z_top],
        ])

    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        other_tris.append([
            [verts_2d[a][0], verts_2d[a][1], z_bottom],
            [verts_2d[c][0], verts_2d[c][1], z_bottom],
            [verts_2d[b][0], verts_2d[b][1], z_bottom],
        ])

    other_tris.extend(_side_walls_from_ring(outer_clean, z_bottom, z_top))
    if holes_clean:
        for hole in holes_clean:
            other_tris.extend(_side_walls_from_ring(hole[::-1], z_bottom, z_top))

    return top_tris, other_tris


def extrude_polygon_with_walls(outer_scaled, holes_scaled, z_bottom, z_top):
    """
    Extrude a 2D polygon into a full watertight 3D solid (top + bottom + walls).
    Used for the base plate and fallback mode.
    """
    outer_clean, holes_clean, verts_2d, tris = _triangulate_cleaned(outer_scaled, holes_scaled)
    if verts_2d is None:
        return []

    all_triangles = []

    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        all_triangles.append([
            [verts_2d[a][0], verts_2d[a][1], z_top],
            [verts_2d[b][0], verts_2d[b][1], z_top],
            [verts_2d[c][0], verts_2d[c][1], z_top],
        ])

    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        all_triangles.append([
            [verts_2d[a][0], verts_2d[a][1], z_bottom],
            [verts_2d[c][0], verts_2d[c][1], z_bottom],
            [verts_2d[b][0], verts_2d[b][1], z_bottom],
        ])

    all_triangles.extend(_side_walls_from_ring(outer_clean, z_bottom, z_top))
    for hole in holes_clean:
        all_triangles.extend(_side_walls_from_ring(hole[::-1], z_bottom, z_top))

    return all_triangles


def _contour_area_np(contour: np.ndarray) -> float:
    """Absolute area via shoelace on numpy contour (row, col)."""
    n = len(contour)
    if n < 3:
        return 0.0
    x = contour[:, 1]
    y = contour[:, 0]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def _trace_alpha_contours(png_path, vb_h, scale, dilate_px=0, simplify_tol=None, min_area=50.0):
    """
    Trace contour rings from a transparent PNG's alpha channel.
    Optionally dilate the mask before tracing.
    Returns list of cleaned 2D rings in mm coordinates (CCW winding).
    """
    from skimage.morphology import dilation, closing, disk
    from scipy.ndimage import gaussian_filter

    img = Image.open(png_path).convert("RGBA")
    alpha = np.array(img)[:, :, 3]
    mask = (alpha > 128).astype(np.uint8)

    if dilate_px > 0:
        mask = dilation(mask, disk(dilate_px))

    blur_sigma = max(2.0, min(8.0, max(alpha.shape) * 0.003))
    close_radius = max(1, int(blur_sigma * 0.4))
    mask = closing(mask, disk(close_radius))

    blurred = gaussian_filter(mask.astype(np.float64), sigma=blur_sigma)
    padded = np.pad(blurred, 1, mode="constant", constant_values=0)
    contours = find_contours(padded, 0.5)
    if not contours:
        return []

    contours.sort(key=lambda c: _contour_area_np(c), reverse=True)

    rings = []
    for contour in contours:
        contour = contour - 1.0
        area = _contour_area_np(contour)
        if area < min_area:
            continue

        simplified = _smooth_contour_for_stl(contour)
        if len(simplified) < 3:
            continue
        if np.allclose(simplified[0], simplified[-1], atol=0.1):
            simplified = simplified[:-1]
        if len(simplified) < 3:
            continue

        ring_mm = []
        for pt in simplified:
            y_px, x_px = float(pt[0]), float(pt[1])
            ring_mm.append([x_px * scale, (vb_h - y_px) * scale])

        sa = _signed_area(ring_mm)
        if sa < 0:
            ring_mm = ring_mm[::-1]

        ring_mm = _clean_ring(ring_mm)
        if len(ring_mm) < 3:
            continue

        rings.append(ring_mm)
    return rings


def create_silhouette_base_plate(png_path, vb_w, vb_h, scale, thickness, margin_mm=2.0):
    """
    Create a base plate whose top face sits at `thickness` and whose outer
    wall follows a dilated version of the logo silhouette.  The dilation
    produces the small rim around the logo.  Because we use the same
    undilated silhouette for the logo walls (create_silhouette_logo_walls),
    the walls land flush on the plate edge with no visible gap.
    """
    margin_px = max(1, int(round(margin_mm / scale)))
    rings = _trace_alpha_contours(png_path, vb_h, scale, dilate_px=margin_px)
    if not rings:
        return []

    all_triangles = []
    for ring_mm in rings:
        all_triangles.extend(extrude_polygon_with_walls(ring_mm, None, 0.0, thickness))
    return all_triangles


def _silhouette_logo_walls(png_path, vb_h, scale, z_bottom, z_top):
    """
    Generate side walls for the logo from the exact (undilated) alpha
    silhouette. One clean wall per outer contour — no per-color overlap.
    """
    rings = _trace_alpha_contours(png_path, vb_h, scale, dilate_px=0, simplify_tol=1.5)
    all_triangles = []
    for ring_mm in rings:
        all_triangles.extend(_side_walls_from_ring(ring_mm, z_bottom, z_top))
    return all_triangles


def _triangulate_face(ring, z, flip=False):
    """Triangulate a single ring into face triangles at a given Z."""
    clean = _clean_ring(list(ring))
    if len(clean) < 3:
        return []
    verts, tris = triangulate_polygon(clean)
    if len(tris) == 0:
        return []
    result = []
    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        if flip:
            result.append([
                [verts[a][0], verts[a][1], z],
                [verts[c][0], verts[c][1], z],
                [verts[b][0], verts[b][1], z],
            ])
        else:
            result.append([
                [verts[a][0], verts[a][1], z],
                [verts[b][0], verts[b][1], z],
                [verts[c][0], verts[c][1], z],
            ])
    return result


def _triangulate_annular_face(outer_ring, inner_ring, z):
    """Triangulate an annular ring (outer with inner hole) at a given Z."""
    clean_outer = _clean_ring(list(outer_ring))
    clean_inner = _clean_ring(list(reversed(inner_ring)))  # CW for hole
    if len(clean_outer) < 3 or len(clean_inner) < 3:
        return []
    verts, tris = triangulate_polygon(clean_outer, [clean_inner])
    if len(tris) == 0:
        return []
    result = []
    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        result.append([
            [verts[a][0], verts[a][1], z],
            [verts[b][0], verts[b][1], z],
            [verts[c][0], verts[c][1], z],
        ])
    return result


def _build_unified_body(png_path, vb_w, vb_h, scale, base_thickness, logo_top, margin_mm):
    """
    Build a single watertight solid combining base plate and logo walls.

    Layers (bottom → top):
      1. Bottom face at z=0 (dilated silhouette, downward normal)
      2. Base outer walls: dilated silhouette z=0 → z=base_thickness
      3. Transition ring at z=base_thickness (dilated outer, undilated hole)
      4. Logo walls: undilated silhouette z=base_thickness → z=logo_top
      5. Top is left OPEN — color top faces close it

    This eliminates coplanar faces (the old base-plate-top vs color-bottom
    overlap) and gives the slicer a single connected shell.
    """
    margin_px = max(1, int(round(margin_mm / scale)))
    outer_rings = _trace_alpha_contours(png_path, vb_h, scale, dilate_px=margin_px)
    inner_rings = _trace_alpha_contours(
        png_path, vb_h, scale, dilate_px=0, simplify_tol=1.5
    )
    if not outer_rings:
        return []

    all_tris = []

    # 1. Bottom face at z=0 (dilated silhouette, flipped for downward normal)
    for ring in outer_rings:
        all_tris.extend(_triangulate_face(ring, 0.0, flip=True))

    # 2. Base outer walls: dilated silhouette z=0 → z=base_thickness
    for ring in outer_rings:
        all_tris.extend(_side_walls_from_ring(ring, 0.0, base_thickness))

    # 3. Transition ring at z=base_thickness
    if inner_rings:
        for outer, inner in zip(outer_rings, inner_rings):
            all_tris.extend(_triangulate_annular_face(outer, inner, base_thickness))
        for extra_outer in outer_rings[len(inner_rings):]:
            all_tris.extend(_triangulate_face(extra_outer, base_thickness, flip=False))
    else:
        for ring in outer_rings:
            all_tris.extend(_triangulate_face(ring, base_thickness, flip=False))

    # 4. Logo walls: undilated silhouette z=base_thickness → z=logo_top
    for ring in inner_rings:
        all_tris.extend(_side_walls_from_ring(ring, base_thickness, logo_top))

    # 5. Top cap at z=logo_top (undilated silhouette, upward normal)
    cap_tris = []
    for ring in inner_rings:
        cap_tris.extend(_triangulate_face(ring, logo_top, flip=False))

    return all_tris, cap_tris


def create_logo_border_ring(png_path, vb_w, vb_h, scale, z_bottom, z_top, margin_mm=2.0):
    """
    Create a gray border ring that surrounds the logo colour regions.

    Shape = dilated silhouette (outer wall) with the undilated silhouette
    punched out as a hole.  This forms a non-overlapping gray perimeter
    around the colour volumes so:
      - Sides of the model are uniformly gray.
      - Colour volumes (watertight solids inside the ring) can be sliced
        as independent filament bodies without any overlap.
    """
    margin_px = max(1, int(round(margin_mm / scale)))
    outer_rings = _trace_alpha_contours(png_path, vb_h, scale, dilate_px=margin_px)
    inner_rings = _trace_alpha_contours(png_path, vb_h, scale, dilate_px=0)
    if not outer_rings or not inner_rings:
        return []

    all_triangles = []
    for outer, inner in zip(outer_rings, inner_rings):
        all_triangles.extend(
            extrude_polygon_with_walls(outer, [inner], z_bottom, z_top)
        )
    for outer in outer_rings[len(inner_rings):]:
        all_triangles.extend(extrude_polygon_with_walls(outer, None, z_bottom, z_top))
    return all_triangles


# ---------------------------------------------------------------------------
# Tag SVG with color IDs (for multi-filament / AMS support)
# ---------------------------------------------------------------------------

def tag_svg_colors(svg_path: str, output_path: str):
    """Add distinct id attributes to SVG paths grouped by fill color."""
    tree = etree.parse(svg_path)
    root = tree.getroot()
    ns = {"svg": "http://www.w3.org/2000/svg"}

    color_idx_map = {}
    idx_counter = 0

    paths = root.findall(".//svg:path", ns)
    if not paths:
        paths = root.findall(".//path")

    for p in paths:
        fill = p.get("fill", "#000000")
        style = p.get("style", "")
        if "fill:" in style:
            m = re.search(r"fill:\s*([^;]+)", style)
            if m:
                fill = m.group(1).strip()

        if fill not in color_idx_map:
            idx_counter += 1
            color_idx_map[fill] = idx_counter
        cid = color_idx_map[fill]
        existing = p.get("id", "")
        p.set("id", f"color-{cid}" + (f"-{existing}" if existing else ""))
        p.set("data-color-group", str(cid))

    tree.write(output_path, xml_declaration=True, encoding="utf-8")
    return output_path


# ---------------------------------------------------------------------------
# Shared geometry builder (used by both STL and 3MF exporters)
# ---------------------------------------------------------------------------

def build_color_meshes(
    svg_path: str,
    target_size_mm: float = 80.0,
    base_thickness: float = 1.5,
    logo_height: float = 2.5,
    margin: float = 2.0,
    rdp_epsilon: float = 0.3,
    png_path: str = None,
):
    """
    Parse SVG and build per-color triangle lists + a base plate.

    If png_path is provided, the base plate follows the logo's actual
    silhouette (from the alpha channel). Otherwise falls back to a
    bounding-box base plate.

    Returns:
        color_meshes: list of {"color": "#hex", "id": str, "triangles": [[[x,y,z],..]]}
        base_plate:   {"color": "#cccccc", "id": "base-plate", "triangles": [...]}
    """
    groups, vb_w, vb_h = parse_svg(svg_path)
    if not groups:
        raise ValueError("SVG contains no usable paths")

    max_dim = max(vb_w, vb_h)
    scale = target_size_mm / max_dim if max_dim > 0 else 1.0

    z_base_top = base_thickness
    z_logo_top = base_thickness + logo_height

    color_meshes = []
    all_logo_triangles = []

    for group in groups:
        group_tris = []
        classified = classify_contours(group["contours"])
        for outer_raw, holes_raw in classified:
            outer = rdp_simplify(outer_raw, rdp_epsilon)
            if len(outer) < 3:
                continue
            holes = []
            for h in holes_raw:
                hs = rdp_simplify(h, rdp_epsilon)
                if len(hs) >= 3:
                    holes.append(hs)

            outer_scaled = [[p[0] * scale, (vb_h - p[1]) * scale] for p in outer]
            holes_scaled = [
                [[p[0] * scale, (vb_h - p[1]) * scale] for p in h] for h in holes
            ]

            faces = extrude_faces_only(
                outer_scaled, holes_scaled, z_base_top, z_logo_top
            )
            group_tris.extend(faces)

        if group_tris:
            top_tris = [t for t in group_tris if abs(t[0][2] - z_logo_top) < 0.001]
            gray_tris = [t for t in group_tris if abs(t[0][2] - z_base_top) < 0.001]
            color_meshes.append({
                "color": group["color"],
                "id": group["id"],
                "triangles": group_tris,
                "top_triangles": top_tris,
                "gray_triangles": gray_tris,
            })
            all_logo_triangles.extend(group_tris)

    if not all_logo_triangles:
        raise ValueError("No geometry produced from SVG paths")

    if png_path:
        base_tris = create_silhouette_base_plate(
            png_path, vb_w, vb_h, scale, base_thickness, margin
        )
        base_tris.extend(
            _silhouette_logo_walls(png_path, vb_h, scale, z_base_top, z_logo_top)
        )
    else:
        base_tris = _fallback_base_plate(all_logo_triangles, scale, base_thickness, margin)

    base_plate = {
        "color": "#cccccc",
        "id": "base-plate",
        "triangles": base_tris,
    }

    return color_meshes, base_plate


def _trace_combined_silhouette_base(all_logo_triangles, thickness, margin, keyhole_type=None):
    """
    Create a base plate whose outline is the combined silhouette of all
    logo triangles (rasterised XY footprint -> contour trace -> extrusion).
    Used by the silhouette keychain style where the logo shape IS the base.
    """
    from skimage.morphology import dilation, disk

    all_x = [v[0] for tri in all_logo_triangles for v in tri]
    all_y = [v[1] for tri in all_logo_triangles for v in tri]
    if not all_x:
        return []

    x_min, x_max = min(all_x), max(all_x)
    y_min, y_max = min(all_y), max(all_y)
    w_mm = x_max - x_min
    h_mm = y_max - y_min
    if w_mm < 0.1 or h_mm < 0.1:
        return []

    res = 0.2
    img_w = int(math.ceil(w_mm / res)) + 4
    img_h = int(math.ceil(h_mm / res)) + 4

    raster = np.zeros((img_h, img_w), dtype=np.uint8)
    for tri in all_logo_triangles:
        pts_px = []
        for v in tri:
            px = int(round((v[0] - x_min) / res)) + 2
            py = int(round((v[1] - y_min) / res)) + 2
            pts_px.append((px, py))
        _fill_triangle_raster(raster, pts_px)

    margin_px = max(1, int(round(margin / res)))
    raster = dilation(raster, disk(margin_px)).astype(np.uint8)

    padded = np.pad(raster.astype(np.float64), 1, mode="constant", constant_values=0)
    contours = find_contours(padded, 0.5)
    if not contours:
        return []

    contours.sort(key=lambda c: _contour_area_np(c), reverse=True)

    all_tris = []
    for contour in contours:
        contour = contour - 1.0
        area = _contour_area_np(contour)
        if area < 20.0:
            continue

        simplified = _smooth_contour_for_stl(contour, target_spacing=2.0)
        if len(simplified) < 3:
            continue
        if np.allclose(simplified[0], simplified[-1], atol=0.1):
            simplified = simplified[:-1]
        if len(simplified) < 3:
            continue

        ring_mm = []
        for pt in simplified:
            row, col = float(pt[0]), float(pt[1])
            ring_mm.append([col * res + x_min - 2 * res, row * res + y_min - 2 * res])

        sa = _signed_area(ring_mm)
        if sa < 0:
            ring_mm = ring_mm[::-1]

        ring_mm = _clean_ring(ring_mm)
        if len(ring_mm) < 3:
            continue

        all_tris.extend(extrude_polygon_with_walls(ring_mm, None, 0.0, thickness))

    return all_tris


def _fill_triangle_raster(raster, pts_px):
    """Fill a triangle in a raster array using scanline."""
    h, w = raster.shape
    ys = [p[1] for p in pts_px]
    y_min_t, y_max_t = max(0, min(ys)), min(h - 1, max(ys))
    for y in range(y_min_t, y_max_t + 1):
        xs = []
        for i in range(3):
            j = (i + 1) % 3
            y0, y1 = pts_px[i][1], pts_px[j][1]
            x0, x1 = pts_px[i][0], pts_px[j][0]
            if y0 == y1:
                continue
            if (y0 <= y < y1) or (y1 <= y < y0):
                x = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                xs.append(int(round(x)))
        if len(xs) >= 2:
            xs.sort()
            for x in range(max(0, xs[0]), min(w, xs[-1] + 1)):
                raster[y, x] = 1


def _fallback_base_plate(all_triangles, scale, thickness, margin):
    """Simple bounding-box base plate when no PNG is available."""
    all_x = []
    all_y = []
    for tri in all_triangles:
        for v in tri:
            all_x.append(v[0])
            all_y.append(v[1])
    if not all_x:
        return []
    x_min, x_max = min(all_x) - margin, max(all_x) + margin
    y_min, y_max = min(all_y) - margin, max(all_y) + margin
    rect = [[x_min, y_min], [x_max, y_min], [x_max, y_max], [x_min, y_max]]
    return extrude_polygon_with_walls(rect, None, 0.0, thickness)


# ---------------------------------------------------------------------------
# STL export (single combined mesh)
# ---------------------------------------------------------------------------

def svg_to_stl(
    svg_path: str,
    stl_path: str,
    target_size_mm: float = 80.0,
    base_thickness: float = 1.5,
    logo_height: float = 2.5,
    margin: float = 2.0,
    rdp_epsilon: float = 0.3,
    png_path: str = None,
):
    """
    Convert an SVG file into a 3D-printable, watertight STL.

    - Adds a base plate (default 1.5 mm) so floating parts stay attached.
    - Extrudes logo paths by logo_height (default 2.5 mm) above the base.
    - Simplifies paths with Ramer-Douglas-Peucker to avoid printer stutter.
    """
    color_meshes, base_plate = build_color_meshes(
        svg_path, target_size_mm, base_thickness, logo_height, margin, rdp_epsilon,
        png_path=png_path,
    )

    all_triangles = []
    for cm in color_meshes:
        all_triangles.extend(cm.get("top_triangles", cm["triangles"]))
    all_triangles.extend(base_plate["triangles"])

    tri_array = np.array(all_triangles)
    stl_mesh = mesh.Mesh(np.zeros(len(tri_array), dtype=mesh.Mesh.dtype))
    for i, tri in enumerate(tri_array):
        stl_mesh.vectors[i] = tri

    stl_mesh.update_normals()
    stl_mesh.save(stl_path)
    return stl_path
