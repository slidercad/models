"""Push-on end cap that stops spools and other parts sliding off a rod."""

import math
from dataclasses import dataclass
from typing import Literal

from build123d import *
from slidercad import export_layout, group, param, register_libraries

register_libraries(__file__)

from helpers.tslot import _floor_step

_MIN_WALL = 0.8  # plastic left around the vent channel, the vent hole and the grip grooves
_MIN_CHANNEL_WIDTH = 0.4
_MIN_CHANNEL_DEPTH = 0.2
_CHANNEL_OVERCUT = 0.18  # how far the vent channel runs on into the disc
_MIN_GRIP_COUNT = 4
_MIN_GRIP_RADIUS = 0.5


@dataclass
class CoreParams:
    """The rod and the collar that grips it."""

    shaft_diameter: float = param(
        12.0, description="Measure the diameter of the rod", unit="mm", min=4.0, max=150.0, step=0.1
    )
    fit_clearance: float = param(
        0.2,
        description="Added to the rod diameter; lower it if the cap is loose, raise it if it will not go on",
        unit="mm",
        min=-0.5,
        max=1.0,
        step=0.05,
    )
    collar_length: float = param(
        18.0, description="How far the cap slides onto the rod", unit="mm", min=5.0, max=120.0, step=1.0
    )
    collar_wall_thickness: float = param(
        2.4, description="Thickness of the sleeve around the rod", unit="mm", min=1.2, max=8.0, step=0.2
    )
    lead_in_chamfer: float = param(
        1.0,
        description="Bevel inside the mouth that guides the cap onto the rod",
        unit="mm",
        min=0.0,
        max=lambda p: _max_lead_in(p),
        step=0.1,
    )


@dataclass
class FlangeParams:
    """The disc that stops things sliding off."""

    diameter: float = param(
        40.0,
        description="Make it wider than the hole in whatever the cap holds back; a wide collar widens it too",
        unit="mm",
        min=lambda p: max(12, math.ceil(2.0 * p.collar_outer_radius)),
        max=250.0,
        step=1.0,
    )
    thickness: float = param(4.0, description="How thick the disc is", unit="mm", min=1.5, max=12.0, step=0.5)
    fillet: float = param(
        2.0,
        description="Rounds and strengthens the corner between the disc and the collar",
        unit="mm",
        min=0.0,
        max=lambda p: _max_flange_fillet(p),
        step=0.2,
    )
    front_radius: float = param(
        2.0,
        description="Rounds the rim of the front face (0 = sharp)",
        unit="mm",
        min=0.0,
        max=lambda p: _max_front_radius(p),
        step=0.2,
        when={"cap.style": "round"},
    )
    rear_radius: float = param(
        1.9,
        description="Rounds the rim on the collar side (0 = sharp); the front radius and the fillet limit it",
        unit="mm",
        min=0.0,
        max=lambda p: _max_rear_radius(p),
        step=0.1,
    )


@dataclass
class CapTipParams:
    """Shape of the front face."""

    style: Literal["round", "dome", "chamfer"] = param(
        "round", description="round: flat with a rounded rim. dome: a smooth dome. chamfer: flat with a beveled rim"
    )
    dome_height: float | None = param(
        None,
        description="How far the dome rises above the disc (Auto = a half-sphere); higher makes a ball wider than the disc",
        unit="mm",
        min=0.5,
        max=120.0,
        step=0.5,
        when={"style": "dome"},
    )
    chamfer_length: float = param(
        2.5,
        description="How far the 45° bevel extends in front of the disc",
        unit="mm",
        min=0.5,
        max=lambda p: _max_chamfer_length(p),
        step=0.5,
        when={"style": "chamfer"},
    )


@dataclass
class VentHoleParams:
    """Hole through the front face that lets trapped air out."""

    enabled: bool = param(False, description="Cut the hole through the middle of the face")
    diameter: float = param(
        2.0,
        description="How wide the hole is; it stays narrower than the rod",
        unit="mm",
        min=1.0,
        max=lambda p: _max_vent_hole(p),
        step=0.2,
        when={"enabled": True},
    )


@dataclass
class VentChannelParams:
    """Groove inside the collar that lets trapped air out and keeps the face solid."""

    enabled: bool = param(True, description="Cut the groove along the inside of the collar")
    width: float = param(
        1.0,
        description="How wide the groove is",
        unit="mm",
        min=_MIN_CHANNEL_WIDTH,
        max=lambda p: _max_channel_width(p),
        step=0.1,
        when={"enabled": True},
    )
    depth: float = param(
        0.6,
        description="How far the groove cuts into the collar wall",
        unit="mm",
        min=_MIN_CHANNEL_DEPTH,
        max=lambda p: _max_channel_depth(p),
        step=0.1,
        when={"enabled": True},
    )


@dataclass
class GripGroovesParams:
    """Grooves around the disc for turning the cap by hand."""

    enabled: bool = param(
        False, description="Cut the grooves", when=lambda p: _max_grip_radius(p, _MIN_GRIP_COUNT) >= _MIN_GRIP_RADIUS
    )
    count: int = param(
        12,
        description="Grooves spaced around the disc; larger grooves leave room for fewer",
        min=_MIN_GRIP_COUNT,
        max=lambda p: _max_grip_count(p),
        step=1,
        when=lambda p: _has_grip_grooves(p),
    )
    radius: float = param(
        1.2,
        description="Larger grooves are wider and deeper",
        unit="mm",
        min=_MIN_GRIP_RADIUS,
        max=lambda p: _max_grip_radius(p, _grip_count(p)),
        step=0.1,
        when=lambda p: _has_grip_grooves(p),
    )


@dataclass
class ShaftEndCapParams:
    """Parameters for the shaft end cap."""

    core: CoreParams = group(CoreParams)
    flange: FlangeParams = group(FlangeParams)
    cap: CapTipParams = group(CapTipParams)
    vent_hole: VentHoleParams = group(VentHoleParams)
    vent_channel: VentChannelParams = group(VentChannelParams)
    grip_grooves: GripGroovesParams = group(GripGroovesParams)

    @property
    def bore_radius(self) -> float:
        """Internal bore radius including fit clearance."""
        return (self.core.shaft_diameter + self.core.fit_clearance) / 2.0

    @property
    def collar_outer_radius(self) -> float:
        """Outer radius of the collar sleeve."""
        return self.bore_radius + self.core.collar_wall_thickness

    @property
    def flange_radius(self) -> float:
        """Outer radius of the retention flange, which is never narrower than the collar."""
        return max(self.flange.diameter / 2.0, self.collar_outer_radius)

    @property
    def effective_dome_height(self) -> float:
        """Resolved dome height above the front face of the flange."""
        return self.cap.dome_height or self.flange_radius


# The most each size can be. The sliders stop here and `create` clamps to it, so the two always agree.


def _max_lead_in(p: ShaftEndCapParams) -> float:
    return _floor_step(min(3.0, p.core.collar_wall_thickness - 0.2, p.core.collar_length * 0.4), 0.1)


def _max_flange_fillet(p: ShaftEndCapParams) -> float:
    """The fillet cannot reach the mouth of the collar or the rim of the disc."""
    room = min(8.0, p.core.collar_length - 0.2, p.flange_radius - p.collar_outer_radius - 0.2)
    return max(0.0, _floor_step(room, 0.2))


def _vent_hole_radius(p: ShaftEndCapParams) -> float:
    return min(p.vent_hole.diameter, _max_vent_hole(p)) / 2.0 if p.vent_hole.enabled else 0.0


def _max_front_inset(p: ShaftEndCapParams) -> float:
    """How far in from the rim the front face can start and still be flat around the vent hole."""
    return p.flange_radius - max(1.0, _vent_hole_radius(p) + _MIN_WALL)


def _max_front_radius(p: ShaftEndCapParams) -> float:
    return _floor_step(min(8.0, p.flange.thickness - 0.2, _max_front_inset(p)), 0.2)


def _front_radius(p: ShaftEndCapParams) -> float:
    return min(p.flange.front_radius, _max_front_radius(p)) if p.cap.style == "round" else 0.0


def _max_rear_radius(p: ShaftEndCapParams) -> float:
    fillet_radius = min(p.flange.fillet, _max_flange_fillet(p))
    underside = p.flange_radius - p.collar_outer_radius - fillet_radius
    return max(0.0, _floor_step(min(8.0, p.flange.thickness - _front_radius(p) - 0.1, underside - 0.1), 0.1))


def _max_chamfer_length(p: ShaftEndCapParams) -> float:
    return _floor_step(min(60.0, _max_front_inset(p)), 0.5)


def _max_vent_hole(p: ShaftEndCapParams) -> float:
    """The hole stays inside the bore, so it never cuts the collar."""
    return _floor_step(min(20.0, 2.0 * p.bore_radius - 0.4), 0.2)


def _channel_depth_beside(p: ShaftEndCapParams, width: float) -> float:
    """The deepest vent channel of this width whose corners leave enough of the collar wall."""
    reach = p.collar_outer_radius - _MIN_WALL
    return _floor_step(min(2.0, math.sqrt(reach**2 - (width / 2.0) ** 2) - p.bore_radius), 0.1)


def _max_channel_width(p: ShaftEndCapParams) -> float:
    """The widest vent channel that leaves room for its depth."""
    depth = min(p.vent_channel.depth, _channel_depth_beside(p, _MIN_CHANNEL_WIDTH))
    reach = p.collar_outer_radius - _MIN_WALL
    half_width = math.sqrt(reach**2 - (p.bore_radius + depth) ** 2)
    return _floor_step(min(4.0, 1.2 * p.bore_radius, 2.0 * half_width), 0.1)


def _channel_width(p: ShaftEndCapParams) -> float:
    return min(p.vent_channel.width, _max_channel_width(p))


def _max_channel_depth(p: ShaftEndCapParams) -> float:
    return _channel_depth_beside(p, _channel_width(p))


def _max_grip_radius(p: ShaftEndCapParams, count: int) -> float:
    """The largest grip groove that stays clear of the collar and of the grooves beside it."""
    beside_collar = p.flange_radius - p.collar_outer_radius - _MIN_WALL
    beside_groove = p.flange_radius * math.sin(math.pi / count) - _MIN_WALL / 2.0
    return _floor_step(min(5.0, beside_collar, beside_groove), 0.1)


def _has_grip_grooves(p: ShaftEndCapParams) -> bool:
    """Whether to cut the grooves; a disc barely wider than the collar has no room for them."""
    return p.grip_grooves.enabled and _max_grip_radius(p, _MIN_GRIP_COUNT) >= _MIN_GRIP_RADIUS


def _max_grip_count(p: ShaftEndCapParams) -> int:
    """The most grooves that leave room for their radius."""
    radius = min(p.grip_grooves.radius, _max_grip_radius(p, _MIN_GRIP_COUNT))
    counts = range(36, _MIN_GRIP_COUNT, -1)
    return next((count for count in counts if _max_grip_radius(p, count) >= radius), _MIN_GRIP_COUNT)


def _grip_count(p: ShaftEndCapParams) -> int:
    return min(p.grip_grooves.count, _max_grip_count(p))


def create(params: ShaftEndCapParams) -> Part:
    """Build the shaft end cap."""
    core = params.core
    flange = params.flange
    tip = params.cap

    # Input validation
    if core.shaft_diameter <= 0:
        raise ValueError(f"shaft_diameter must be positive, got {core.shaft_diameter}")
    if core.collar_length <= 0:
        raise ValueError(f"collar_length must be positive, got {core.collar_length}")
    if flange.thickness <= 0:
        raise ValueError(f"flange.thickness must be positive, got {flange.thickness}")

    r_bore = params.bore_radius
    r_collar = params.collar_outer_radius
    r_flange = params.flange_radius
    l_collar = core.collar_length
    t_flange = flange.thickness
    z_flange_front = l_collar + t_flange
    style = tip.style
    fillet_radius = min(flange.fillet, _max_flange_fillet(params))
    front_radius = _front_radius(params)
    rear_radius = min(flange.rear_radius, _max_rear_radius(params))
    lead_in = min(core.lead_in_chamfer, _max_lead_in(params))
    chamfer_length = min(tip.chamfer_length, _max_chamfer_length(params))
    # How far the dome or bevel stands in front of the disc.
    tip_height = {"dome": params.effective_dome_height, "chamfer": chamfer_length}.get(style, 0.0)

    with BuildPart() as cap:
        # 1. Base Collar Sleeve (Z = 0 to l_collar)
        Cylinder(radius=r_collar, height=l_collar, align=(Align.CENTER, Align.CENTER, Align.MIN))

        # 2. Retaining Flange Disc (Z = l_collar to z_flange_front)
        with Locations((0, 0, l_collar)):
            Cylinder(radius=r_flange, height=t_flange, align=(Align.CENTER, Align.CENTER, Align.MIN))

        # 3. Structural Fillet between collar outer diameter and flange underside
        if fillet_radius > 0:
            collar_flange_edges = cap.edges().filter_by(
                lambda e: (
                    e.geom_type == GeomType.CIRCLE
                    and abs(e.center().Z - l_collar) < 1e-2
                    and abs(e.radius - r_collar) < 1e-2
                )
            )
            fillet(collar_flange_edges, radius=fillet_radius)

        # 4. Cap Style Feature (extending forward from Z = z_flange_front)
        if style == "dome":
            h_dome = tip_height
            # R^2 = r_flange^2 + (R - h_dome)^2  =>  R = (r_flange^2 + h_dome^2) / (2 * h_dome)
            R = (r_flange**2 + h_dome**2) / (2.0 * h_dome)
            z_sphere_center = z_flange_front + h_dome - R

            with BuildPart() as dome_builder:
                with Locations((0, 0, z_sphere_center)):
                    Sphere(radius=R)
                split(bisect_by=Plane.XY.offset(z_flange_front), keep=Keep.TOP)
            insert(dome_builder.part)

        elif style == "chamfer":
            with Locations((0, 0, z_flange_front)):
                Cone(
                    bottom_radius=r_flange,
                    top_radius=r_flange - chamfer_length,
                    height=chamfer_length,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )

        elif style == "round":
            if front_radius > 0:
                front_rim_edges = cap.edges().filter_by(
                    lambda e: (
                        e.geom_type == GeomType.CIRCLE
                        and abs(e.center().Z - z_flange_front) < 1e-2
                        and abs(e.radius - r_flange) < 1e-2
                    )
                )
                fillet(front_rim_edges, radius=front_radius)
        else:
            raise ValueError(f"Unknown cap.style: '{tip.style}'. Supported styles are: 'dome', 'chamfer', 'round'")

        # 5. Flange Rear Rim Edge Fillet (Collar / Spool side) - applied across all styles
        if rear_radius > 0:
            under_rim_edges = cap.edges().filter_by(
                lambda e: (
                    e.geom_type == GeomType.CIRCLE
                    and abs(e.center().Z - l_collar) < 1e-2
                    and abs(e.radius - r_flange) < 1e-2
                )
            )
            fillet(under_rim_edges, radius=rear_radius)

        # 6. Optional Scalloped Grip Grooves around Flange Perimeter
        if _has_grip_grooves(params):
            count = _grip_count(params)
            z_groove = l_collar - fillet_radius - 1.0
            with Locations((0, 0, z_groove)), PolarLocations(radius=r_flange, count=count):
                Cylinder(
                    radius=min(params.grip_grooves.radius, _max_grip_radius(params, count)),
                    height=z_flange_front + tip_height + 1.0 - z_groove,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

        # 7. Internal Shaft Bore (Z = 0 to l_collar)
        with Locations((0, 0, 0)):
            Cylinder(radius=r_bore, height=l_collar, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)

        # 8. Lead-In Chamfer at Collar Bore Mouth (Z = 0)
        if lead_in > 0:
            mouth_edges = cap.edges().filter_by(
                lambda e: e.geom_type == GeomType.CIRCLE and abs(e.center().Z) < 1e-2 and abs(e.radius - r_bore) < 1e-2
            )
            chamfer(mouth_edges, length=lead_in)

        # 9. Coaxial Air-Relief Vent Hole (Z = 0 through full top of cap, optional)
        if params.vent_hole.enabled:
            with Locations((0, 0, l_collar - 1.0)):
                Cylinder(
                    radius=_vent_hole_radius(params),
                    height=t_flange + tip_height + 2.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

        # 10. Internal Axial Vent Channel along Collar Bore Wall (Invisible from outside)
        if params.vent_channel.enabled:
            width = _channel_width(params)
            depth = min(params.vent_channel.depth, _max_channel_depth(params))
            # A wide groove starts further in, where its sides meet the curve of the bore.
            x_start = min(r_bore - depth, math.sqrt(r_bore**2 - (width / 2.0) ** 2))
            with Locations((x_start, 0, 0)):
                Box(
                    r_bore + depth - x_start,
                    width,
                    l_collar + _CHANNEL_OVERCUT,
                    align=(Align.MIN, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

    assert cap.part is not None, "Shaft end cap generation failed"
    return cap.part


@export_layout("3D print")
def print_flat(parts: Part, params: ShaftEndCapParams) -> Part:
    """The front face on the bed; a dome has no flat face, so it stands on its collar."""
    return parts if params.cap.style == "dome" else Rot(X=180) * parts


def export_filename(params: ShaftEndCapParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    return f"shaft_end_cap_{params.core.shaft_diameter:.1f}mm_{params.cap.style}"


if __name__ == "__main__":
    from slidercad import main

    main()
