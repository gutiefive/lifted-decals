"""
Logo Plate product — generates a flat plate with a multi-color extruded logo.

The logo's silhouette defines the base plate shape (no rectangular background).
Each SVG color becomes a separate 3MF filament region for AMS multi-color printing.
"""

from typing import Any, Dict, List, Tuple

from products.base import BaseProduct
from svg_to_stl import build_color_meshes


class LogoPlateProduct(BaseProduct):
    name = "logo_plate"
    display_name = "Logo Plate"

    @classmethod
    def get_config(cls) -> Dict[str, Any]:
        return {
            "fields": [
                {
                    "key": "target_size",
                    "label": "Size (mm)",
                    "type": "select",
                    "options": [
                        {"value": "60", "label": "Small (60 mm)"},
                        {"value": "80", "label": "Medium (80 mm)"},
                        {"value": "100", "label": "Large (100 mm)"},
                        {"value": "120", "label": "X-Large (120 mm)"},
                    ],
                    "default": "80",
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
                        {"value": "1.5", "label": "1.5 mm (subtle)"},
                        {"value": "2.5", "label": "2.5 mm (standard)"},
                        {"value": "4.0", "label": "4.0 mm (bold)"},
                    ],
                    "default": "2.5",
                },
            ]
        }

    def generate(
        self,
        svg_path: str,
        png_path: str,
        config: Dict[str, Any],
    ) -> Tuple[List[dict], dict]:
        return build_color_meshes(
            svg_path,
            target_size_mm=float(config.get("target_size", "80")),
            base_thickness=float(config.get("base_thickness", "1.5")),
            logo_height=float(config.get("logo_height", "2.5")),
            margin=2.0,
            rdp_epsilon=0.3,
            png_path=png_path,
        )
