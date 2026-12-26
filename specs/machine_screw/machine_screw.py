"""Thread and head sizes of a machine screw.

Models read the thread, pilot hole, and optional head dimensions from here, so you pick a screw once.
"""

from __future__ import annotations

__role__ = "spec"

from dataclasses import dataclass

from slidercad import group, param


@dataclass
class ScrewHead:
    """Cylindrical or domed screw head dimensions."""

    diameter: float = param(description="Outer diameter of the head", unit="mm", min=2.0, max=25.0, step=0.05)
    height: float = param(
        description="Height of the head above the bearing surface", unit="mm", min=0.5, max=15.0, step=0.05
    )


@dataclass
class FlatHead:
    """Countersunk flat screw head dimensions."""

    diameter: float = param(
        description="Outer diameter at the top of the countersink", unit="mm", min=2.0, max=25.0, step=0.05
    )
    height: float = param(
        description="Total head depth from top face to shank", unit="mm", min=0.5, max=15.0, step=0.05
    )
    angle: float = param(
        description="Included countersink angle (90° metric, 82° inch)", unit="°", min=60.0, max=120.0, step=1.0
    )


@dataclass
class MachineScrewParams:
    """Thread and optional head dimensions of a machine screw."""

    major_diameter: float = param(description="Outer diameter of the thread", unit="mm", min=1.0, max=12.0, step=0.01)
    pilot_diameter: float = param(
        description="Hole diameter that lets the screw cut its own thread in printed plastic",
        unit="mm",
        min=1.0,
        max=10.0,
        step=0.05,
    )
    pitch: float | None = param(
        None,
        description="Coarse thread pitch (metric pitch, or 25.4 / TPI for inch)",
        unit="mm",
        min=0.2,
        max=3.0,
        step=0.01,
    )
    clearance_diameter: float | None = param(
        None, description="Close-fit through-hole diameter for the shank", unit="mm", min=1.0, max=14.0, step=0.05
    )
    socket: ScrewHead | None = group(
        ScrewHead, enabled=False, label="Socket Head (SHCS)", description="ISO 4762 / ASME B18.3 socket head cap screw"
    )
    flanged_button: ScrewHead | None = group(
        ScrewHead,
        enabled=False,
        label="Flanged Button Head",
        description="ISO 7380-2 button head with a built-in washer, common in T-slot kits; measure across the flange",
    )
    pan: ScrewHead | None = group(
        ScrewHead, enabled=False, label="Pan Head", description="ISO 7045 / ASME B18.6.3 pan head machine screw"
    )
    flat: FlatHead | None = group(
        FlatHead,
        enabled=False,
        label="Flat Head (Countersunk)",
        description="ISO 10642 / ASME B18.6.3 countersunk flat head screw",
    )
    cheese: ScrewHead | None = group(
        ScrewHead, enabled=False, label="Cheese Head", description="ISO 1207 / DIN 84 cylindrical cheese head screw"
    )
