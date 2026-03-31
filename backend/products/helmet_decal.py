"""
Helmet Decal product — generates a contoured decal sized for helmet application.

Currently uses the same flat logo plate generation as a baseline.
Future: curved surface mapping, helmet-specific sizing presets, and
adhesive-backing registration marks.
"""

from typing import Any, Dict, List, Tuple

from products.base import BaseProduct
from svg_to_stl import build_color_meshes


class HelmetDecalProduct(BaseProduct):
    name = "helmet_decal"
    display_name = "Helmet Decal"

    @classmethod
    def get_config(cls) -> Dict[str, Any]:
        return {
            "fields": [
                {
                    "key": "target_size",
                    "label": "Decal Size (mm)",
                    "type": "select",
                    "options": [
                        {"value": "40", "label": "Small (40 mm)"},
                        {"value": "55", "label": "Medium (55 mm)"},
                        {"value": "70", "label": "Large (70 mm)"},
                    ],
                    "default": "55",
                },
                {
                    "key": "base_thickness",
                    "label": "Base Thickness",
                    "type": "select",
                    "options": [
                        {"value": "0.8", "label": "0.8 mm (thin)"},
                        {"value": "1.2", "label": "1.2 mm (standard)"},
                        {"value": "1.5", "label": "1.5 mm (thick)"},
                    ],
                    "default": "1.2",
                },
                {
                    "key": "logo_height",
                    "label": "Logo Height",
                    "type": "select",
                    "options": [
                        {"value": "1.0", "label": "1.0 mm (flush)"},
                        {"value": "1.5", "label": "1.5 mm (raised)"},
                        {"value": "2.0", "label": "2.0 mm (bold)"},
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
            target_size_mm=float(config.get("target_size", "55")),
            base_thickness=float(config.get("base_thickness", "1.2")),
            logo_height=float(config.get("logo_height", "1.5")),
            margin=1.5,
            rdp_epsilon=0.3,
            png_path=png_path,
        )
