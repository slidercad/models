"""Disc magnet, drawn at its measured size.

Models use it to show their magnets in previews. The size comes from the `magnet_disc` spec.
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


@dataclass
class MagnetParams:
    """The magnet to draw."""

    magnet: MagnetDiscParams = group(
        MagnetDiscParams,
        preset="disc_6x2",
        description="Pick a size, or add your own measured size to the Magnet Disc spec",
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
    from slidercad import main

    main()
