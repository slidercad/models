"""Text label for drawers and bins, held on by magnets in the back."""

from __future__ import annotations

import math
import os
import sys
from collections.abc import Iterable
from dataclasses import dataclass, replace
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Literal

# Handle local repo folder shadowing the installed build123d site-package
if os.path.isdir("build123d") and sys.path and sys.path[0] in ("", "."):
    sys.path.pop(0)

from build123d import *
from slidercad import group, param, register_libraries

if TYPE_CHECKING:
    from slidercad import ExportFormat

register_libraries(__file__)

from helpers.limits import fitting_range
from helpers.tslot import _floor_step
from specs.magnet_disc import MagnetDiscParams


def _get_viewer():
    """Lazily import ocp_viewer or ocp_vscode only when interactive preview is requested."""
    try:
        from ocp_viewer import Camera, set_defaults, show

        return Camera, set_defaults, show
    except ImportError:
        try:
            from ocp_vscode import Camera, set_defaults, show

            return Camera, set_defaults, show
        except ImportError:
            return None


MODEL_NAME: str = "Magnetic Label"

# Optional batch generation list:
# Leave empty to generate/preview a single label defined by MagneticLabelParams defaults.
# Or populate with strings e.g. ["FASTENERS", "3D PRINTING"] to batch-generate multiple labels.
BATCH_LABELS: list[str | tuple[str, dict]] = []

# Letters that touch the frame or run onto the bevel leave edges that are not valid solids.
_TEXT_GAP = 0.2
# Plastic left around and between the magnet pockets: one line of a 0.4 mm nozzle.
_MIN_POCKET_WALL = 0.4
_MAX_MIN_FLOOR = 3.0
_MAX_MIN_WIDTH = 150.0
_MAX_MIN_HEIGHT = 60.0


# ==============================================================================
# PARAMETER DATA STRUCTURES & ENUMS
# ==============================================================================


class TextMode(str, Enum):
    EMBOSSED = "embossed"
    DEBOSSED = "debossed"
    FLUSH = "flush"

    @classmethod
    def from_str(cls, val: str) -> TextMode:
        norm = val.strip().lower()
        for member in cls:
            if member.value == norm:
                return member
        raise ValueError(f"Unknown TextMode: '{val}'. Expected one of: {[m.value for m in cls]}")


def _resolve_font_style(style_input: str | FontStyle) -> FontStyle:
    """Converts string name or FontStyle enum into build123d FontStyle."""
    if isinstance(style_input, FontStyle):
        return style_input
    norm = style_input.strip().lower()
    mapping = {
        "regular": FontStyle.REGULAR,
        "bold": FontStyle.BOLD,
        "italic": FontStyle.ITALIC,
        "bold_italic": FontStyle.BOLDITALIC,
        "bolditalic": FontStyle.BOLDITALIC,
    }
    if norm in mapping:
        return mapping[norm]
    raise ValueError(f"Unknown font style '{style_input}'. Expected one of {list(mapping.keys())}")


def _fits(params: MagneticLabelParams) -> bool:
    """True if the text and the magnets stay on the plate."""
    try:
        _place_text(params)
        calculate_magnet_positions(*calculate_dimensions(params)[:2], params)
    except ValueError:
        return False
    return True


def _range(path: str, low: float, high: float, step: float) -> dict:
    """The ``min`` and ``max`` of a slider that stops where the text or magnets would run off the plate."""
    return fitting_range(_fits, path, low, high, step)


def _ceil_step(value: float, step: float) -> float:
    return -_floor_step(-value, step)


def _max_top_chamfer(params: MagneticLabelParams) -> float:
    """Rounded up to the step, so the last one gives the largest bevel there is room for."""
    return min(_CHAMFER_FIT["max"](params), _ceil_step(_chamfer_limit(params), 0.1))


_CHAMFER_FIT = _range("plate.top_chamfer", 0.0, 1.5, 0.1)


def _magnet_problem(magnet: MagnetDiscParams, params: MagneticLabelParams) -> str | None:
    """Why this magnet does not fit the plate, or ``None`` if it does."""
    params = replace(params, magnets=replace(params.magnets, magnet=magnet))
    try:
        calculate_magnet_positions(*calculate_dimensions(params)[:2], params)
    except ValueError as error:
        return str(error)
    return None


@dataclass
class TextParams:
    """What the label says and how it looks."""

    content: str = param("FASTENERS", description="The words on the label")
    font_size: float = param(
        12.0,
        description="Size of the letters; capitals come out about 3/4 as tall",
        unit="mm",
        min=4.0,
        max=_range("text.font_size", 4.0, 60.0, 0.5)["max"],
        step=0.5,
    )
    font: str = param("Arial", description="Name of a font installed on this computer, such as Arial or FreeSans")
    font_style: Literal["regular", "bold", "italic", "bold_italic"] = param(
        "bold", description="Weight and slant of the letters"
    )
    align: Literal["center", "left", "right"] = param("center", description="Where the text sits across the plate")
    offset_y: float = param(
        0.0,
        label="Vertical Offset",
        description="Moves the text up or down from the middle",
        unit="mm",
        step=0.2,
        **_range("text.offset_y", -50.0, 50.0, 0.2),
    )
    mode: Literal["embossed", "debossed", "flush"] = param(
        "embossed",
        description="embossed: raised letters. debossed: engraved letters. flush: letters level with the face, as a separate body for two-color printing",
    )
    depth: float = param(
        1.2,
        description="How far the letters stand out from the face or cut into it; the border is this tall too",
        unit="mm",
        min=0.4,
        max=4.0,
        step=0.1,
    )


@dataclass
class SizingParams:
    """Size of the plate."""

    auto_size: bool = param(False, description="Size the plate to fit the text")
    width: float = param(
        100.0,
        description="How wide the plate is",
        unit="mm",
        min=_range("sizing.width", 20.0, 320.0, 1.0)["min"],
        max=320.0,
        step=1.0,
        when={"auto_size": False},
    )
    height: float = param(
        16.0,
        description="How tall the plate is",
        unit="mm",
        min=_range("sizing.height", 10.0, 120.0, 1.0)["min"],
        max=120.0,
        step=1.0,
        when={"auto_size": False},
    )
    padding_x: float = param(
        4.0,
        label="Horizontal Padding",
        description="Space between the text and the frame or bevel at the sides",
        unit="mm",
        min=1.0,
        max=_range("sizing.padding_x", 1.0, 25.0, 0.5)["max"],
        step=0.5,
        # On a fixed plate it still sets how far aligned text sits from the side.
        when=lambda p: p.sizing.auto_size or _text_align(p.text) != Align.CENTER,
    )
    padding_y: float = param(
        4.0,
        label="Vertical Padding",
        description="Space between the text and the frame or bevel above and below",
        unit="mm",
        min=_range("sizing.padding_y", 1.0, 25.0, 0.5)["min"],
        max=25.0,
        step=0.5,
        when={"auto_size": True},
    )
    min_width: float = param(
        30.0,
        description="The plate never gets narrower than this",
        unit="mm",
        min=15.0,
        max=_MAX_MIN_WIDTH,
        step=1.0,
        when=lambda p: p.sizing.auto_size and _content_size(p)[0] < _MAX_MIN_WIDTH,
    )
    min_height: float = param(
        16.0,
        description="The plate never gets shorter than this",
        unit="mm",
        min=_range("sizing.min_height", 10.0, _MAX_MIN_HEIGHT, 1.0)["min"],
        max=_MAX_MIN_HEIGHT,
        step=1.0,
        when=lambda p: p.sizing.auto_size and _content_size(p)[1] < _MAX_MIN_HEIGHT,
    )


@dataclass
class PlateParams:
    """Thickness and edges of the plate."""

    base_thickness: float = param(
        3.0,
        description="Thickness of the plate; it grows if the magnets or letters need more room",
        unit="mm",
        min=lambda p: _min_base_thickness(p),
        max=lambda p: max(12.0, _min_base_thickness(p)),
        step=0.2,
    )
    corner_radius: float = param(
        3.0,
        description="Rounds the corners (0 = square)",
        unit="mm",
        min=0.0,
        max=lambda p: _floor_step(min(15.0, _corner_limit(p)), 0.5),
        step=0.5,
    )
    top_chamfer: float = param(
        0.6, description="Bevel around the front edge (0 = none)", unit="mm", min=0.0, max=_max_top_chamfer, step=0.1
    )
    min_floor_thickness: float = param(
        0.8,
        description="Least plastic kept between the magnets and the face, or behind letters cut into it",
        unit="mm",
        # Not raised to what the plate already leaves: Base Thickness stops here, so neither could then go down.
        min=0.4,
        max=_MAX_MIN_FLOOR,
        step=0.1,
        when=lambda p: 0.0 < _cut_depth(p) and p.plate.base_thickness < _cut_depth(p) + _MAX_MIN_FLOOR,
    )


@dataclass
class BorderRimParams:
    """Raised frame around the face."""

    enabled: bool = param(True, description="Add the raised frame")
    width: float = param(
        1.2,
        description="How wide the frame is",
        unit="mm",
        min=0.6,
        max=_range("border.width", 0.6, 4.0, 0.2)["max"],
        step=0.2,
    )


@dataclass
class MagnetPocketParams:
    """Pockets for magnets in the back."""

    enabled: bool = param(True, description="Cut the magnet pockets")
    magnet: MagnetDiscParams = group(
        MagnetDiscParams,
        preset="disc_10x2",
        description="The magnets you are using: pick a size, or add your own measured size to the Magnet Disc spec",
        when={"enabled": True},
        compatible=_magnet_problem,
    )
    clearance: float = param(
        0.0,
        description="Extra pocket diameter over the magnet (lower for a press fit, higher for glue)",
        unit="mm",
        min=-0.2,
        max=_range("magnets.clearance", -0.2, 0.5, 0.05)["max"],
        step=0.05,
        when={"enabled": True},
    )
    pocket_depth_offset: float = param(
        0.2,
        description="Extra pocket depth so magnets sit just below the back",
        unit="mm",
        min=0.0,
        max=1.0,
        step=0.05,
        when={"enabled": True},
    )
    count: int | None = param(
        None,
        description="Magnets in the row (Auto = spaced to suit the plate's width)",
        min=1,
        max=lambda p: min(10, _most_magnets(p)),
        step=1,
        when=lambda p: p.magnets.enabled and not p.magnets.positions and _most_magnets(p) > 1,
    )
    edge_margin: float = param(
        8.0,
        description="Distance from each end of the plate to the center of the outer magnets",
        unit="mm",
        min=lambda p: _edge_margin_range(p)[0],
        max=lambda p: _edge_margin_range(p)[1],
        step=0.5,
        when=lambda p: p.magnets.enabled and not p.magnets.positions and _magnet_row(_plate_size(p)[0], p)[0] > 1,
    )
    positions: list[tuple[float, float]] | None = param(
        None,
        description="Exact magnet centers, measured from the middle of the plate (Auto = an even row)",
        when={"enabled": True},
    )


@dataclass
class MagneticLabelParams:
    """Parameters for the magnetic label."""

    text: TextParams = group(TextParams)
    sizing: SizingParams = group(SizingParams)
    plate: PlateParams = group(PlateParams)
    border: BorderRimParams = group(BorderRimParams)
    magnets: MagnetPocketParams = group(MagnetPocketParams)


@dataclass
class GeneratedLabel:
    """Holds the generated solid geometry and metadata."""

    base_part: Compound | Solid
    text_part: Compound | Solid | None
    magnet_solids: list[Solid]
    actual_width: float
    actual_height: float
    actual_thickness: float
    magnet_positions: list[tuple[float, float]]
    params: MagneticLabelParams


# ==============================================================================
# GEOMETRY GENERATOR
# ==============================================================================


@lru_cache(maxsize=256)
def _text_box(content: str, font_size: float, font: str, style: str, align: Align) -> tuple[float, float, float, float]:
    """The text's left, right, bottom and top around its anchor point. Cached, as sliders ask about it often."""
    with BuildSketch() as probe:
        Text(
            txt=content,
            font_size=font_size,
            font=font,
            font_style=_resolve_font_style(style),
            align=(align, Align.CENTER),
        )
    box = probe.sketch.bounding_box()
    return box.min.X, box.max.X, box.min.Y, box.max.Y


def _text_align(text: TextParams) -> Align:
    align = text.align.strip().lower()
    if align in ("left", "start"):
        return Align.MIN
    if align in ("right", "end"):
        return Align.MAX
    return Align.CENTER


def _edge_width(params: MagneticLabelParams) -> float:
    """How much of each side the frame or the bevel takes from the face."""
    return params.border.width if params.border.enabled else min(params.plate.top_chamfer, 1.5)


def _text_extent(params: MagneticLabelParams, align: Align) -> tuple[float, float, float, float]:
    text = params.text
    return _text_box(text.content, text.font_size, text.font, text.font_style, align)


def _text_layout(params: MagneticLabelParams) -> tuple[float, Align, float, float]:
    """The x of the text's anchor, its alignment, and the least space beside and above or below it on the face."""
    width, height = _plate_size(params)
    align = _text_align(params.text)
    edge = _edge_width(params)
    margin = params.sizing.padding_x + edge
    pos_x = {Align.MIN: -width / 2.0 + margin, Align.MAX: width / 2.0 - margin}.get(align, 0.0)
    left, right, bottom, top = _text_extent(params, align)
    space_x = width / 2.0 - edge - max(-(pos_x + left), pos_x + right)
    space_y = height / 2.0 - edge - max(-(params.text.offset_y + bottom), params.text.offset_y + top)
    return pos_x, align, space_x, space_y


def _place_text(params: MagneticLabelParams) -> tuple[float, Align]:
    """Return the x of the text's anchor and its alignment, raising ``ValueError`` if it runs off the face."""
    pos_x, align, space_x, space_y = _text_layout(params)
    if min(space_x, space_y) < _TEXT_GAP - 1e-6:
        width, height = _plate_size(params)
        left, right, bottom, top = _text_extent(params, align)
        raise ValueError(
            f"Text ({right - left:.0f} x {top - bottom:.0f} mm) runs into the edge of the "
            f"{width:.0f} x {height:.0f} mm plate. Enable sizing.auto_size, enlarge the "
            "plate, or reduce font_size / offset_y / border.width."
        )
    return pos_x, align


def _pocket_diameter(params: MagneticLabelParams) -> float:
    return params.magnets.magnet.diameter + params.magnets.clearance


def _content_size(params: MagneticLabelParams) -> tuple[float, float]:
    """The smallest plate that holds the text with its padding, and one magnet."""
    left, right, bottom, top = _text_extent(params, Align.CENTER)
    edge = _edge_width(params)
    pocket = _pocket_diameter(params) + 2 * _MIN_POCKET_WALL if params.magnets.enabled else 0.0
    return (
        max(pocket, right - left + 2 * (params.sizing.padding_x + edge)),
        max(pocket, top - bottom + 2 * (params.sizing.padding_y + edge)),
    )


def _plate_size(params: MagneticLabelParams) -> tuple[float, float]:
    sizing = params.sizing
    if not sizing.auto_size:
        return sizing.width, sizing.height
    width, height = _content_size(params)
    return max(sizing.min_width, width), max(sizing.min_height, height)


def _cut_depth(params: MagneticLabelParams) -> float:
    """How much of the thickness the pockets and the engraved or inlaid letters take together."""
    mag = params.magnets
    pocket = mag.magnet.thickness + mag.pocket_depth_offset if mag.enabled else 0.0
    return pocket + (0.0 if TextMode.from_str(params.text.mode) == TextMode.EMBOSSED else params.text.depth)


def _required_thickness(params: MagneticLabelParams) -> float:
    cut = _cut_depth(params)
    return cut + params.plate.min_floor_thickness if cut > 0.0 else 0.0


def _min_base_thickness(params: MagneticLabelParams) -> float:
    return max(1.6, _ceil_step(_required_thickness(params), 0.2))


def calculate_dimensions(params: MagneticLabelParams) -> tuple[float, float, float]:
    """Return the plate's width, height and thickness, sized to the text and magnets where needed."""
    return *_plate_size(params), max(params.plate.base_thickness, _required_thickness(params))


def _corner_limit(params: MagneticLabelParams) -> float:
    """The largest corner radius that keeps the corners of the face clear of the text."""
    *_, space_x, space_y = _text_layout(params)
    dx, dy = max(0.0, space_x - _TEXT_GAP), max(0.0, space_y - _TEXT_GAP)
    # The arc through a point dx, dy in from the corner of the face; the plate's own is wider by the edge.
    clear = _edge_width(params) + dx + dy + math.sqrt(2.0 * dx * dy)
    return min(min(_plate_size(params)) / 2.0 - 0.5, clear)


def _corner_radius(params: MagneticLabelParams) -> float:
    return min(params.plate.corner_radius, _corner_limit(params))


def _chamfer_limit(params: MagneticLabelParams) -> float:
    """The largest bevel the frame, or the plate without one, has room for."""
    if params.border.enabled:
        limit = min(params.border.width * 0.45, 1.2)
    else:
        limit = min(calculate_dimensions(params)[2] * 0.45, 1.5)
    radius = _corner_radius(params)
    # A bevel as wide as the corner's radius has no arc left to follow; a square corner has no such limit.
    return min(limit, radius * 0.8) if radius > 0.0 else limit


def _most_magnets(params: MagneticLabelParams) -> int:
    """How many magnets fit side by side between the edge margins."""
    pocket = _pocket_diameter(params)
    width = _plate_size(params)[0]
    pitch = pocket + _MIN_POCKET_WALL
    return max(1, int((width - 2 * _edge_margin(width, params)) / pitch + 1e-6) + 1)


def _edge_margin(width: float, params: MagneticLabelParams) -> float:
    """The edge margin, kept off the end of the plate and leaving room for two magnets where there is any."""
    pocket = _pocket_diameter(params)
    least = pocket / 2.0 + _MIN_POCKET_WALL
    return max(least, min(params.magnets.edge_margin, (width - pocket - _MIN_POCKET_WALL) / 2.0))


def _edge_margin_range(params: MagneticLabelParams) -> tuple[float, float]:
    """The edge margins that keep every magnet on the plate and none of them touching."""
    pocket = _pocket_diameter(params)
    width = _plate_size(params)[0]
    low = max(2.0, _ceil_step(pocket / 2.0 + _MIN_POCKET_WALL, 0.5))
    gaps = max(1, (params.magnets.count or 2) - 1)
    high = _floor_step((width - gaps * (pocket + _MIN_POCKET_WALL)) / 2.0, 0.5)
    return low, max(low, min(30.0, high))


def _magnet_row(width: float, params: MagneticLabelParams) -> tuple[int, float]:
    """How many magnets the row has, and how far its outer ones sit from the ends of the plate."""
    margin = _edge_margin(width, params)
    if params.magnets.count is not None:
        count = max(1, params.magnets.count)
    elif width < 36.0:
        count = 1
    elif width <= 75.0:
        count = 2
    else:
        count = max(2, round((width - 2 * margin) / 40.0) + 1)
    return min(count, _most_magnets(params)), margin


def calculate_magnet_positions(
    plate_width: float, plate_height: float, params: MagneticLabelParams
) -> list[tuple[float, float]]:
    """Return the magnet centers as (x, y), raising ``ValueError`` if a pocket does not fit."""
    mag = params.magnets
    if not mag.enabled:
        return []

    pocket = _pocket_diameter(params)
    keep_in = pocket / 2.0 + _MIN_POCKET_WALL
    half_w, half_h = plate_width / 2.0 - keep_in, plate_height / 2.0 - keep_in
    if min(half_w, half_h) < -1e-6:
        raise ValueError(
            f"A {pocket:g} mm magnet pocket does not fit the {plate_width:.0f} x {plate_height:.0f} mm plate"
        )

    if mag.positions:
        corner = max(0.0, _corner_radius(params) - keep_in)
        for i, (x, y) in enumerate(mag.positions):
            past_x, past_y = abs(x) - half_w, abs(y) - half_h
            in_corner = min(past_x, past_y) + corner > 0.0
            if max(past_x, past_y) > 1e-6 or (
                in_corner and math.hypot(past_x + corner, past_y + corner) > corner + 1e-6
            ):
                raise ValueError(f"The magnet at ({x:g}, {y:g}) breaks through the side of the plate")
            if any(math.dist((x, y), other) < pocket + _MIN_POCKET_WALL - 1e-6 for other in mag.positions[:i]):
                raise ValueError(f"The magnet at ({x:g}, {y:g}) overlaps another one")
        return list(mag.positions)

    count, margin = _magnet_row(plate_width, params)
    if count == 1:
        return [(0.0, 0.0)]

    x_left = -plate_width / 2.0 + margin
    step = (plate_width - 2 * margin) / (count - 1)
    return [(round(x_left + i * step, 3), 0.0) for i in range(count)]


def _magnet_solid(magnet: MagnetDiscParams) -> Solid:
    """Draw one magnet at its measured size, standing on z = 0."""
    return Solid.make_cylinder(magnet.diameter / 2.0, magnet.thickness)


def _rounded_rectangle(width: float, height: float, radius: float, mode: Mode = Mode.ADD) -> None:
    """Draw a rectangle in the current sketch, with square corners if there is no radius to speak of."""
    if radius > 0.05:
        RectangleRounded(width, height, radius=radius, mode=mode)
    else:
        Rectangle(width, height, mode=mode)


def build_magnetic_label(params: MagneticLabelParams) -> GeneratedLabel:
    """Build the label, its flush letters if any, and its magnets for previews."""
    txt = params.text
    plate = params.plate
    border = params.border
    mag = params.magnets

    mode = TextMode.from_str(txt.mode)

    width, height, thickness = calculate_dimensions(params)
    magnet_coords = calculate_magnet_positions(width, height, params)

    pocket_radius = _pocket_diameter(params) / 2.0
    pocket_depth = mag.magnet.thickness + mag.pocket_depth_offset

    corner_radius = _corner_radius(params)
    top_chamfer = min(plate.top_chamfer, _chamfer_limit(params))

    # 1. Main Base Plate
    with BuildPart() as base_builder:
        with BuildSketch():
            _rounded_rectangle(width, height, corner_radius)
        extrude(amount=thickness)

        if not border.enabled and top_chamfer > 0.05:
            top_face = base_builder.faces().sort_by(Axis.Z)[-1]
            chamfer(top_face.edges(), length=top_chamfer)

        if magnet_coords:
            with Locations(magnet_coords):
                Cylinder(
                    radius=pocket_radius,
                    height=pocket_depth,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

        if border.enabled:
            with BuildSketch(Plane.XY.offset(thickness)):
                _rounded_rectangle(width, height, corner_radius)
                _rounded_rectangle(
                    width - 2 * border.width,
                    height - 2 * border.width,
                    corner_radius - border.width,
                    mode=Mode.SUBTRACT,
                )
            extrude(amount=txt.depth, mode=Mode.ADD)

            if top_chamfer > 0.05:
                rim_top_face = base_builder.faces().sort_by(Axis.Z)[-1]
                chamfer(rim_top_face.outer_wire().edges(), length=top_chamfer)

        pos_x, align_x = _place_text(params)
        with BuildSketch(Plane.XY.offset(thickness)) as letters:
            with Locations([(pos_x, txt.offset_y)]):
                Text(
                    txt=txt.content,
                    font_size=txt.font_size,
                    font=txt.font,
                    font_style=_resolve_font_style(txt.font_style),
                    align=(align_x, Align.CENTER),
                )

        if mode == TextMode.EMBOSSED:
            extrude(amount=txt.depth, mode=Mode.ADD)
        else:
            extrude(amount=-txt.depth, mode=Mode.SUBTRACT)

    # 2. Text Inlay Body (for Flush / Multi-Color 3D Printing)
    text_inlay_part: Compound | Solid | None = None
    if mode == TextMode.FLUSH:
        with BuildPart() as inlay_builder:
            extrude(letters.sketch, amount=-txt.depth)
        text_inlay_part = inlay_builder.part

    # 3. Magnet Solids (for visual preview and fit verification)
    magnet_solids: list[Solid] = [_magnet_solid(mag.magnet).locate(Location((mx, my, 0.0))) for mx, my in magnet_coords]

    return GeneratedLabel(
        base_part=base_builder.part,
        text_part=text_inlay_part,
        magnet_solids=magnet_solids,
        actual_width=width,
        actual_height=height,
        actual_thickness=thickness,
        magnet_positions=magnet_coords,
        params=params,
    )


def create(params: MagneticLabelParams) -> Compound | Part | Solid:
    """Build the magnetic label; flush letters come out as a second body."""
    label = build_magnetic_label(params)
    if label.text_part is not None:
        return Compound(children=[label.base_part, label.text_part])
    return label.base_part


def reference(params: MagneticLabelParams) -> Compound | None:
    """Show the magnets seated in their pockets, as reference geometry only."""
    width, height, _ = calculate_dimensions(params)
    coords = calculate_magnet_positions(width, height, params)
    if not coords:
        return None
    magnet = _magnet_solid(params.magnets.magnet)
    magnet.label = "Reference Magnet"
    magnet.color = Color(0.55, 0.58, 0.64)  # solid: see-through magnets vanish inside their pockets
    return Compound(children=[Pos(x, y) * magnet for x, y in coords])


def export_filename(params: MagneticLabelParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    width, height, _ = calculate_dimensions(params)
    safe_text = "".join(c if c.isalnum() else "_" for c in params.text.content).strip("_").lower() or "label"
    dim_str = f"{width:.0f}x{height:.0f}mm"
    return f"magnetic_label_{dim_str}_{safe_text}_{params.text.mode.lower()}"


# ==============================================================================
# EXPORT HELPERS
# ==============================================================================


def export_label_files(
    label: GeneratedLabel,
    output_dir: str | Path | None = None,
    prefix: str = "magnetic_label",
    do_export_stl: bool = False,
    do_export_step: bool = False,
    stl_tolerance: float = 0.001,
) -> list[str]:
    """Export a label's parts to STL and/or STEP, in the library's ``exports/`` folder by default."""
    from slidercad import get_exports_dir

    out_path = get_exports_dir(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    saved_files: list[str] = []

    safe_text = "".join(c if c.isalnum() else "_" for c in label.params.text.content).strip("_").lower()
    dim_str = f"{label.actual_width:.0f}x{label.actual_height:.0f}mm"
    base_stem = f"{prefix}_{dim_str}_{safe_text}_{label.params.text.mode}"

    # Export base part
    if do_export_stl:
        stl_base = out_path / f"{base_stem}_base.stl"
        export_stl(label.base_part, str(stl_base), angular_tolerance=0.1, tolerance=stl_tolerance)
        saved_files.append(str(stl_base))

    if do_export_step:
        step_base = out_path / f"{base_stem}_base.step"
        export_step(label.base_part, str(step_base))
        saved_files.append(str(step_base))

    # Export flush text inlay if present
    if label.text_part is not None:
        if do_export_stl:
            stl_text = out_path / f"{base_stem}_text_inlay.stl"
            export_stl(label.text_part, str(stl_text), angular_tolerance=0.1, tolerance=stl_tolerance)
            saved_files.append(str(stl_text))

        if do_export_step:
            step_text = out_path / f"{base_stem}_text_inlay.step"
            export_step(label.text_part, str(step_text))
            saved_files.append(str(step_text))

            # Export unified multi-body assembly (loads into slicers with 1-click filament assignment)
            step_multi = out_path / f"{base_stem}_multibody_assembly.step"
            export_step(Compound([label.base_part, label.text_part]), str(step_multi))
            saved_files.append(str(step_multi))

    return saved_files


# ==============================================================================
# BATCH GENERATION HELPERS
# ==============================================================================


def batch_generate(
    labels: list[str | tuple[str, dict]],
    defaults: MagneticLabelParams | None = None,
    output_dir: str | Path | None = None,
    do_export_stl: bool = False,
    do_export_step: bool = False,
    preview_grid: bool = True,
    grid_gap: float = 6.0,
) -> list[GeneratedLabel]:
    """
    Generates multiple magnetic labels from a list of text strings using shared defaults.

    Args:
        labels: List of label strings e.g. ["M3 BOLTS", "M4 BOLTS"], or tuples with
                per-label override dictionaries e.g. [("BIG ITEM", {"font_size": 16.0})].
        defaults: Base MagneticLabelParams template. If None, uses default configuration.
        output_dir: Directory where exported STL/STEP files will be stored.
        do_export_stl: Whether to export STL files for all generated labels.
        do_export_step: Whether to export STEP files for all generated labels.
        preview_grid: Whether to arrange and preview all generated labels in the viewer.
        grid_gap: Vertical gap between labels when displayed in the 3D viewer (mm).

    Returns:
        List of GeneratedLabel objects.
    """
    if defaults is None:
        defaults = MagneticLabelParams()

    results: list[GeneratedLabel] = []

    print("=" * 65)
    print(f" BATCH GENERATING {len(labels)} MAGNETIC LABELS")
    print("=" * 65)

    for idx, item in enumerate(labels, start=1):
        if isinstance(item, tuple):
            text_val, overrides = item
            text_overrides = {k: v for k, v in overrides.items() if hasattr(defaults.text, k)}
            top_overrides = {k: v for k, v in overrides.items() if not hasattr(defaults.text, k)}
            item_params = replace(
                defaults, text=replace(defaults.text, content=str(text_val), **text_overrides), **top_overrides
            )
        else:
            item_params = replace(defaults, text=replace(defaults.text, content=str(item)))

        label = build_magnetic_label(item_params)
        results.append(label)

        print(
            f" [{idx:02d}/{len(labels):02d}] '{label.params.text.content}': "
            f"{label.actual_width:.1f} x {label.actual_height:.1f} x {label.actual_thickness:.1f} mm "
            f"({len(label.magnet_positions)} magnets)"
        )

        if do_export_stl or do_export_step:
            files = export_label_files(
                label, output_dir=output_dir, do_export_step=do_export_step, do_export_stl=do_export_stl
            )
            for f in files:
                print(f"       -> Saved: {f}")

    # Arrange and show all labels in ocp_viewer / ocp_vscode viewer
    viewer = _get_viewer() if preview_grid and results else None
    if viewer is not None:
        Camera, set_defaults, show = viewer
        set_defaults(orbit_control=True)
        print(f"\nArranging {len(results)} labels in viewer...")

        display_items = []
        current_y = 0.0

        for i, gen in enumerate(results):
            # Offset along Y so labels do not overlap in the viewer
            loc = Location((0.0, current_y, 0.0))
            offset_base = gen.base_part.locate(loc)

            color_base = (240, 240, 245) if gen.params.text.mode == "flush" else (65, 70, 75)
            display_items.append((offset_base, f"Label {i + 1}: {gen.params.text.content}", color_base))

            if gen.text_part is not None:
                offset_text = gen.text_part.locate(loc)
                display_items.append((offset_text, f"Text {i + 1}: {gen.params.text.content}", (230, 80, 20)))

            for j, mag in enumerate(gen.magnet_solids):
                display_items.append((mag.locate(loc), f"Mag_{i + 1}_{j + 1}", (190, 195, 200)))

            current_y += gen.actual_height + grid_gap

        show(
            *[item[0] for item in display_items],
            names=[item[1] for item in display_items],
            colors=[item[2] for item in display_items],
            reset_camera=Camera.KEEP,
        )
        print("All batch labels displayed in viewer!")

    print("=" * 65)
    return results


# ==============================================================================
# MAIN PREVIEW & EXECUTION
# ==============================================================================


def main(*, export: ExportFormat | Iterable[ExportFormat] | None = None) -> None:
    """Build the label, or every label in ``BATCH_LABELS``, and show it in the viewer.

    Pass ``export="stl"`` or ``export=("stl", "step")`` to also save files in ``exports/``.
    """
    from slidercad.runner import _normalize_export_formats

    formats = set(_normalize_export_formats(export))
    if "3mf" in formats:
        raise ValueError("magnetic_label.main() supports 'stl' and 'step' exports (not '3mf')")
    stl = "stl" in formats
    step = "step" in formats

    params = MagneticLabelParams()

    # If BATCH_LABELS has items, run in batch mode!
    if BATCH_LABELS:
        batch_generate(labels=BATCH_LABELS, defaults=params, do_export_stl=stl, do_export_step=step, preview_grid=True)
        return

    print("=" * 65)
    print(" PARAMETRIC BUILD123D MAGNETIC LABEL GENERATOR")
    print("=" * 65)
    print(f" Text:              '{params.text.content}'")
    print(f" Font:              {params.text.font} ({params.text.font_style}), Size: {params.text.font_size} mm")
    print(f" Alignment:         {params.text.align.upper()} (Y offset: {params.text.offset_y:+.2f} mm)")
    print(f" Rendering Mode:    {params.text.mode.upper()} (depth: {params.text.depth} mm)")

    # Build the label model
    label = build_magnetic_label(params)

    pocket_dia = params.magnets.magnet.diameter + params.magnets.clearance
    pocket_depth = params.magnets.magnet.thickness + params.magnets.pocket_depth_offset
    floor_thick = label.actual_thickness - pocket_depth

    print(f" Plate Dimensions:  {label.actual_width:.2f} x {label.actual_height:.2f} x {label.actual_thickness:.2f} mm")
    print(f" Magnet Pockets:    {len(label.magnet_positions)} x [Ø{pocket_dia:.2f} mm x {pocket_depth:.2f} mm deep]")
    print(f" Magnet Centers X:  {[x for x, y in label.magnet_positions]} mm")
    print(f" Floor Thickness:   {floor_thick:.2f} mm (behind magnets)")
    print(f" Base Volume:       {label.base_part.volume:.2f} mm³")
    if label.text_part is not None:
        print(f" Text Inlay Volume: {label.text_part.volume:.2f} mm³")

    # Export if requested
    if stl or step:
        files = export_label_files(label, do_export_stl=stl, do_export_step=step)
        print(f" Exported files:    {files}")

    # Preview in ocp_viewer / ocp_vscode
    viewer = _get_viewer()
    if viewer is not None:
        Camera, set_defaults, show = viewer
        set_defaults(orbit_control=True)
        print("\nSending 3D model to viewer...")

        display_items = []

        # Color styling
        if params.text.mode == "flush" and label.text_part is not None:
            # Multi-color contrast for flush inlay
            display_items.append((label.base_part, "Label Base (Body)", (240, 240, 245)))
            display_items.append((label.text_part, "Text Inlay", (230, 80, 20)))
        elif params.text.mode == "embossed":
            display_items.append((label.base_part, "Magnetic Label (Embossed)", (60, 60, 65)))
        else:
            display_items.append((label.base_part, "Magnetic Label (Debossed)", (70, 75, 80)))

        # Magnets shown inside pockets in metallic silver
        for i, mag in enumerate(label.magnet_solids):
            display_items.append((mag, f"Magnet {i + 1} (Press-fit)", (190, 195, 200)))

        # Show in viewer
        show(
            *[item[0] for item in display_items],
            names=[item[1] for item in display_items],
            colors=[item[2] for item in display_items],
            reset_camera=Camera.KEEP,
        )
        print("Model displayed in viewer!")
    else:
        print("\nNote: ocp_viewer / ocp_vscode is not installed; skipping interactive 3D preview.")

    print("=" * 65)


if __name__ == "__main__":
    main()
