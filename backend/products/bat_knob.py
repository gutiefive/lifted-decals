"""
Bat Knob Decal product — generates a circular decal sized for bat knob caps.

Currently uses flat logo plate generation as a baseline.
Future: circular boundary enforcement, concave inner surface for knob fit,
and snap-fit geometry.
"""

from typing import Any, Dict, List, Tuple

from products.base import BaseProduct
from svg_to_stl import build_color_meshes


class BatKnobProduct(BaseProduct):
    name = "bat_knob"
    display_name = "Bat Knob Decal"

    @classmethod
    def get_config(cls) -> Dict[str, Any]:
        return {
            "fields": [
                {
                    "key": "target_size",
                    "label": "Knob Size (mm)",
                    "type": "select",
                    "options": [
                        {"value": "35", "label": "Standard (35 mm)"},
                        {"value": "40", "label": "Large (40 mm)"},
                        {"value": "45", "label": "Oversize (45 mm)"},
                    ],
                    "default": "35",
                },
                {
                    "key": "base_thickness",
                    "label": "Base Thickness",
                    "type": "select",
                    "options": [
                        {"value": "1.0", "label": "1.0 mm"},
                        {"value": "1.5", "label": "1.5 mm"},
                        {"value": "2.0", "label": "2.0 mm"},
                    ],
                    "default": "1.5",
                },
                {
                    "key": "logo_height",
                    "label": "Logo Height",
                    "type": "select",
                    "options": [
                        {"value": "1.0", "label": "1.0 mm (subtle)"},
                        {"value": "1.5", "label": "1.5 mm (standard)"},
                        {"value": "2.5", "label": "2.5 mm (bold)"},
                    ],
                    "default": "1.5",
                },
            ]
        }

    def generate(
        self, svg_path: str, png_path: str, config: Dict[str, Any],
    ) -> Tuple[List[dict], dict]:
        return build_color_meshes(
            svg_path,
            target_size_mm=float(config.get("target_size", "35")),
            base_thickness=float(config.get("base_thickness", "1.5")),
            logo_height=float(config.get("logo_height", "1.5")),
            margin=1.5,
            rdp_epsilon=0.3,
            png_path=png_path,
        )
