"""
Dugout Organizer product — generates a logo-branded organizer tray.

Currently uses flat logo plate generation as a baseline placeholder.
Future: multi-compartment tray geometry with bat slots, ball holders,
glove hooks, and team-logo lid with living hinge.
"""

from typing import Any, Dict, List, Tuple

from products.base import BaseProduct
from svg_to_stl import build_color_meshes


class DugoutOrganizerProduct(BaseProduct):
    name = "dugout_organizer"
    display_name = "Dugout Organizer"

    @classmethod
    def get_config(cls) -> Dict[str, Any]:
        return {
            "fields": [
                {
                    "key": "target_size",
                    "label": "Logo Size (mm)",
                    "type": "select",
                    "options": [
                        {"value": "60", "label": "Small (60 mm)"},
                        {"value": "80", "label": "Medium (80 mm)"},
                        {"value": "100", "label": "Large (100 mm)"},
                    ],
                    "default": "80",
                },
                {
                    "key": "base_thickness",
                    "label": "Base Thickness",
                    "type": "select",
                    "options": [
                        {"value": "1.5", "label": "1.5 mm"},
                        {"value": "2.0", "label": "2.0 mm"},
                        {"value": "3.0", "label": "3.0 mm (heavy)"},
                    ],
                    "default": "2.0",
                },
                {
                    "key": "logo_height",
                    "label": "Logo Height",
                    "type": "select",
                    "options": [
                        {"value": "2.0", "label": "2.0 mm"},
                        {"value": "3.0", "label": "3.0 mm"},
                        {"value": "4.0", "label": "4.0 mm"},
                    ],
                    "default": "3.0",
                },
            ]
        }

    def generate(
        self, svg_path: str, png_path: str, config: Dict[str, Any],
    ) -> Tuple[List[dict], dict]:
        return build_color_meshes(
            svg_path,
            target_size_mm=float(config.get("target_size", "80")),
            base_thickness=float(config.get("base_thickness", "2.0")),
            logo_height=float(config.get("logo_height", "3.0")),
            margin=2.0,
            rdp_epsilon=0.3,
            png_path=png_path,
        )
