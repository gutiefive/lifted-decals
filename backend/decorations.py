"""
Decorations for keychain products.

Each decoration factory takes a `diameter` (float) and returns a list of
layer dicts:
    [{"color": "#hex", "id": "...", "contours": [[[x,y], ...], ...]}, ...]

Contours are centred at (0, 0) and fit within the given diameter.
"""

import math
from typing import List


def _circle_pts(cx: float, cy: float, r: float, n: int = 32) -> List[List[float]]:
    return [
        [cx + r * math.cos(2 * math.pi * i / n),
         cy + r * math.sin(2 * math.pi * i / n)]
        for i in range(n)
    ]


def _star_pts(cx: float, cy: float, outer_r: float, inner_r: float, points: int = 5) -> List[List[float]]:
    pts = []
    for i in range(points * 2):
        angle = math.pi / 2 + i * math.pi / points
        r = outer_r if i % 2 == 0 else inner_r
        pts.append([cx + r * math.cos(angle), cy + r * math.sin(angle)])
    return pts


def _heart_pts(cx: float, cy: float, size: float, n: int = 40) -> List[List[float]]:
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2*t) - 2 * math.cos(3*t) - math.cos(4*t)
        scale = size / 36.0
        pts.append([cx + x * scale, cy + y * scale])
    return pts


def _diamond_pts(cx: float, cy: float, size: float) -> List[List[float]]:
    hw = size * 0.35
    hh = size * 0.5
    return [
        [cx, cy + hh],
        [cx + hw, cy],
        [cx, cy - hh],
        [cx - hw, cy],
    ]


def deco_star(diameter: float) -> List[dict]:
    r = diameter * 0.45
    return [{
        "color": "#FFD700",
        "id": "deco-star",
        "contours": [_star_pts(0, 0, r, r * 0.4, 5)],
    }]


def deco_heart(diameter: float) -> List[dict]:
    return [{
        "color": "#FF3366",
        "id": "deco-heart",
        "contours": [_heart_pts(0, 0, diameter * 0.45)],
    }]


def deco_circle(diameter: float) -> List[dict]:
    r = diameter * 0.45
    return [{
        "color": "#4488FF",
        "id": "deco-circle",
        "contours": [_circle_pts(0, 0, r)],
    }]


def deco_diamond(diameter: float) -> List[dict]:
    return [{
        "color": "#44DDCC",
        "id": "deco-diamond",
        "contours": [_diamond_pts(0, 0, diameter * 0.9)],
    }]


DECORATION_REGISTRY = {
    "none": None,
    "star": deco_star,
    "heart": deco_heart,
    "circle": deco_circle,
    "diamond": deco_diamond,
}

DECORATION_LABELS = {
    "none": "None",
    "star": "Star",
    "heart": "Heart",
    "circle": "Circle",
    "diamond": "Diamond",
}
