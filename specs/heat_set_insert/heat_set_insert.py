"""Size of a brass heat-set threaded insert and of the hole it goes in.

The presets are Ruthex's published sizes. Other brands differ, so measure yours, print a test hole and
save the size as a preset; every model that uses inserts can then pick it.
"""

from __future__ import annotations

__role__ = "spec"

from dataclasses import dataclass

from slidercad import param


@dataclass
class HeatSetInsertParams:
    """Size of a brass heat-set threaded insert and of the hole it goes in."""

    thread_diameter: float = param(
        description="Outer diameter of the thread of the bolt the insert takes", unit="mm", min=1.0, max=12.0, step=0.01
    )
    hole_diameter: float = param(
        description="Hole to print, from the insert's maker or your own test print",
        unit="mm",
        min=1.5,
        max=16.0,
        step=0.05,
    )
    length: float = param(description="Length of the insert from end to end", unit="mm", min=1.0, max=20.0, step=0.1)
    outer_diameter: float = param(
        description="Measure across the widest knurls", unit="mm", min=2.0, max=18.0, step=0.05
    )
    min_wall: float = param(
        label="Minimum Wall",
        description="Least plastic the maker asks for around the hole",
        unit="mm",
        min=0.5,
        max=6.0,
        step=0.1,
    )
