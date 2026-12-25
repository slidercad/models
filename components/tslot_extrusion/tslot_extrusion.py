"""Length of T-slot extrusion, drawn from the T-Slot Profile spec.

Models show it as the bar they mount to, and it prints as a test bar.
"""

from __future__ import annotations

__role__ = "component"
MODEL_NAME: str = "T-Slot Extrusion"

from dataclasses import dataclass

from build123d import (
    Align,
    BuildPart,
    BuildSketch,
    Circle,
    Mode,
    Part,
    Plane,
    PolarLocations,
    Polygon,
    RectangleRounded,
    extrude,
    fillet,
    insert,
)
from slidercad import group, param, register_libraries

register_libraries(__file__)
from helpers.tslot import compute_slot_geometry
from specs.tslot_profile import TSlotProfileParams


@dataclass
class TSlotExtrusionParams:
    """A length of T-slot extrusion."""

    profile: TSlotProfileParams = group(
        TSlotProfileParams,
        preset="15_series",
        description="Pick an extrusion, or add your own to the T-Slot Profile spec",
    )
    length: float = param(
        80.0, label="Length", description="Length of the bar along Z", unit="mm", min=10.0, max=1000.0, step=1.0
    )
    centered: bool = param(
        False, label="Centered", description="Center the bar on Z = 0 instead of standing it on the bed"
    )


def create_tslot_extrusion(params: TSlotExtrusionParams) -> Part:
    """Build an accurate 4-sided T-slot extrusion bar standing along +Z (Z=0..length by default)."""
    g = compute_slot_geometry(params.profile)
    length = params.length
    centered = params.centered

    with BuildSketch(Plane.XY) as slot_sk:
        if g.has_bead_step:
            pts = [
                (g.half + 1.0, g.slot_open / 2.0),
                (g.x_lip_tip, g.slot_open / 2.0),
                (g.x_lip_tip, g.lip_bead_half),
                (g.x_lip_back, g.lip_bead_half),
                (g.x_lip_back, g.inner_w / 2.0),
            ]
        else:
            pts = [(g.half + 1.0, g.slot_open / 2.0), (g.x_lip_tip, g.slot_open / 2.0), (g.x_lip_tip, g.inner_w / 2.0)]
        if g.has_side_wall:
            pts.append((g.x_web_end, g.inner_w / 2.0))
        pts.append((g.x_floor, g.floor_w / 2.0))
        pts.extend((x, -y) for x, y in reversed(pts))
        Polygon(*pts, align=Align.NONE)

        # 1. Floor-to-web sweep fillet (EX-1515 = R 4.76 mm / 3/16").
        v_floor = [v for v in slot_sk.vertices() if abs(v.X - g.x_floor) < 0.05]
        if v_floor and g.r_floor > 0.15:
            fillet(v_floor, radius=g.r_floor)

        # 2. Web-to-cavity-wall transition fillet.
        if g.has_side_wall:
            v_web = [
                v
                for v in slot_sk.vertices()
                if abs(v.X - g.x_web_end) < 0.05 and abs(abs(v.Y) - g.inner_w / 2.0) < 0.05
            ]
            if v_web and g.r_web > 0.15:
                fillet(v_web, radius=g.r_web)

        # 3. Outer cavity corner fillet (EX-1515 = R 1.27 mm).
        v_cav = [
            v for v in slot_sk.vertices() if abs(v.X - g.x_lip_back) < 0.05 and abs(abs(v.Y) - g.inner_w / 2.0) < 0.05
        ]
        if v_cav and g.r_cav > 0.15:
            fillet(v_cav, radius=g.r_cav)

        # 4. Bead step fillets.
        if g.has_bead_step:
            v_step_in = [
                v
                for v in slot_sk.vertices()
                if abs(v.X - g.x_lip_back) < 0.05 and abs(abs(v.Y) - g.lip_bead_half) < 0.05
            ]
            if v_step_in and g.r_step_in > 0.08:
                fillet(v_step_in, radius=g.r_step_in)
            v_step_out = [
                v
                for v in slot_sk.vertices()
                if abs(v.X - g.x_lip_tip) < 0.05 and abs(abs(v.Y) - g.lip_bead_half) < 0.05
            ]
            if v_step_out and g.r_step_out > 0.08:
                fillet(v_step_out, radius=g.r_step_out)

        # 5. Inner lip tip fillet (EX-1515 = R 1.50 mm).
        v_tip_in = [
            v for v in slot_sk.vertices() if abs(v.X - g.x_lip_tip) < 0.05 and abs(abs(v.Y) - g.slot_open / 2.0) < 0.05
        ]
        if v_tip_in and g.r_tip > 0.1:
            fillet(v_tip_in, radius=g.r_tip)

    # Corner hollow pockets (EX-1515: 1.77 mm outer wall, 1.61 mm inner wall, R 2.79 outer / R 0.25 inner).
    outer_wall = 1.77 * g.scale
    inner_wall = 1.61 * g.scale
    hollow_max = g.half - outer_wall
    hollow_min = max(g.inner_w / 2.0 + inner_wall, g.x_floor + 1.6 * g.scale)
    hollow_size = hollow_max - hollow_min
    hollow_sk = None
    if hollow_size > 2.2:
        with BuildSketch(Plane.XY) as hsk:
            Polygon(
                (hollow_min, hollow_min),
                (hollow_max, hollow_min),
                (hollow_max, hollow_max),
                (hollow_min, hollow_max),
                align=Align.NONE,
            )
            r_h_out = min(2.79 * g.scale, hollow_size * 0.52)
            r_h_in = min(0.25 * g.scale, hollow_size * 0.1)
            vo = [v for v in hsk.vertices() if abs(v.X - hollow_max) < 0.05 and abs(v.Y - hollow_max) < 0.05]
            vi = [v for v in hsk.vertices() if v not in vo]
            if vo and r_h_out > 0.1:
                fillet(vo, radius=r_h_out)
            if vi and r_h_in > 0.05:
                fillet(vi, radius=r_h_in)
            hollow_sk = hsk.sketch

    bore_r = min(3.265 * g.scale, max(0.0, g.x_floor - 2.0 * g.scale))

    with BuildSketch(Plane.XY) as sk_xy:
        RectangleRounded(g.width, g.width, g.corner_r)

        if g.tan_drop > 1e-4 and g.y_corner_tan > g.slot_open / 2.0 + 1.0:
            with PolarLocations(0, 4):
                for s in (-1.0, 1.0):
                    y0 = g.slot_open / 2.0 - 0.5
                    Polygon(
                        (g.half + 1.0, s * y0),
                        (g.half - (g.y_corner_tan - y0) * g.tan_drop, s * y0),
                        (g.half, s * g.y_corner_tan),
                        (g.half + 1.0, s * g.y_corner_tan),
                        align=Align.NONE,
                        mode=Mode.SUBTRACT,
                    )

        with PolarLocations(0, 4):
            insert(slot_sk.sketch, mode=Mode.SUBTRACT)
            if hollow_sk is not None:
                insert(hollow_sk, mode=Mode.SUBTRACT)

        if bore_r > 1.0:
            Circle(bore_r, mode=Mode.SUBTRACT)

        # Round the 8 outer lip mouth corners (match the exact outer mouth plane so thin lips
        # never pick up the inner lip fillet tangent vertices).
        x_mouth = g.half - max(0.0, (g.y_corner_tan - g.slot_open / 2.0) * g.tan_drop)
        mouth_verts = [
            v
            for v in sk_xy.vertices()
            if (abs(abs(v.Y) - g.slot_open / 2.0) < 0.05 and abs(abs(v.X) - x_mouth) < 0.15)
            or (abs(abs(v.X) - g.slot_open / 2.0) < 0.05 and abs(abs(v.Y) - x_mouth) < 0.15)
        ]
        if mouth_verts and g.r_tip > 0.1:
            fillet(mouth_verts, radius=g.r_tip)

    with BuildPart() as bar:
        with BuildSketch(Plane.XY):
            insert(sk_xy.sketch)
        if centered:
            extrude(amount=length / 2.0, both=True)
        else:
            extrude(amount=length)

    return bar.part


def reference_extrusion(profile: TSlotProfileParams, length: float) -> Part:
    """A bar of `length` centred on Z = 0, for the extrusion a part mounts on in its preview.

    Parents place and label it themselves; this only spares each preview the params wrapper.
    """
    return create_tslot_extrusion(TSlotExtrusionParams(profile=profile, length=length, centered=True))


def export_filename(params: TSlotExtrusionParams) -> str:
    profile = params.profile
    return f"tslot_extrusion_{profile.profile_width:g}mm_slot{profile.slot_opening:g}mm_{params.length:g}mm"


if __name__ == "__main__":
    from slidercad import main

    main()
