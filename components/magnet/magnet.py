"""
Disc magnet, drawn at its measured size.

The magnet itself, as geometry: a cylinder standing on z = 0. Models that pocket a magnet
read its size from the `magnet_disc` spec and use this component to draw it, for previews
and for checking how a pocket fits around it. The size comes from the spec's presets, so
a magnet you measured and saved there is drawn as measured.
"""

from __future__ import annotations

# ==============================================================================
# SliderCAD Discovery
# ==============================================================================
__role__ = "component"

from dataclasses import dataclass

from build123d import Align, Cylinder, Part
from slidercad import group

from specs.magnet_disc import MagnetDiscParams

# ==============================================================================
# Standardized Export Configuration
# ==============================================================================
EXPORT_STL: bool = False  # Save .stl to repo-root exports/ (default: False)
EXPORT_STEP: bool = False  # Save .step to repo-root exports/ (default: False)


@dataclass
class MagnetParams:
    """A disc magnet of a given size."""

    magnet: MagnetDiscParams = group(
        MagnetDiscParams,
        preset="disc_6x2",
        desc="The magnet to draw: pick a size, or add your own measured size to the Magnet Disc spec",
    )


def create_magnet(params: MagnetParams) -> Part:
    """Build the magnet, standing on z = 0, as reference geometry for model previews."""
    return Cylinder(
        radius=params.magnet.diameter / 2.0,
        height=params.magnet.thickness,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )


def export_filename(params: MagnetParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    return f"magnet_{params.magnet.diameter:g}x{params.magnet.thickness:g}mm".replace(".", "_")


if __name__ == "__main__":
    from slidercad import run_model

    params = MagnetParams()
    run_model(create_magnet(params), export_filename(params), stl=EXPORT_STL, step=EXPORT_STEP)
