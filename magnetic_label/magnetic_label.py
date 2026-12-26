"""Text label for drawers and bins, held on by magnets in the back."""

from __future__ import annotations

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


def _text_fits(params: MagneticLabelParams) -> bool:
    """True if the text stays on the plate."""
    try:
        _place_text(params)
    except ValueError:
        return False
    return True


def _range(path: str, low: float, high: float, step: float) -> dict:
    """The ``min`` and ``max`` of a slider that stops where the text would run off the plate."""
    return fitting_range(_text_fits, path, low, high, step)


@dataclass
class TextParams:
    """What the label says and how it looks."""

    content: str = param("FASTENERS", description="The words on the label")
    font_size: float = param(
        12.0,
        description="Size of the letters; capitals come out about 3/4 as tall",
        unit="mm",
        min=4.0,
        max=_range("text.font_size", 4.0, 36.0, 0.5)["max"],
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
        **_range("text.offset_y", -10.0, 10.0, 0.2),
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
        min=_range("sizing.width", 20.0, 250.0, 1.0)["min"],
        max=250.0,
        step=1.0,
        when={"auto_size": False},
    )
    height: float = param(
        16.0,
        description="How tall the plate is",
        unit="mm",
        min=_range("sizing.height", 10.0, 80.0, 1.0)["min"],
        max=80.0,
        step=1.0,
        when={"auto_size": False},
    )
    padding_x: float = param(
        4.0,
        label="Horizontal Padding",
        description="Space to the left and right of the text",
        unit="mm",
        min=1.0,
        max=25.0,
        step=0.5,
        when={"auto_size": True},
    )
    padding_y: float = param(
        4.0,
        label="Vertical Padding",
        description="Space above and below the text",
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
        max=150.0,
        step=1.0,
        when={"auto_size": True},
    )
    min_height: float = param(
        16.0,
        description="The plate never gets shorter than this",
        unit="mm",
        min=_range("sizing.min_height", 10.0, 60.0, 1.0)["min"],
        max=60.0,
        step=1.0,
        when={"auto_size": True},
    )


@dataclass
class PlateParams:
    """Thickness and edges of the plate."""

    base_thickness: float = param(
        3.0,
        description="Thickness of the plate; it grows if the magnets or letters need more room",
        unit="mm",
        min=1.5,
        max=8.0,
        step=0.2,
    )
    corner_radius: float = param(
        3.0, description="Rounds the corners (0 = square)", unit="mm", min=0.0, max=15.0, step=0.5
    )
    top_chamfer: float = param(
        0.6, description="Bevel around the front edge (0 = none)", unit="mm", min=0.0, max=2.0, step=0.1
    )
    min_floor_thickness: float = param(
        0.8, description="Least plastic kept between the magnets and the face", unit="mm", min=0.4, max=3.0, step=0.1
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
    )
    clearance: float = param(
        0.0,
        description="Extra pocket diameter over the magnet (lower for a press fit, higher for glue)",
        unit="mm",
        min=-0.2,
        max=0.5,
        step=0.05,
    )
    pocket_depth_offset: float = param(
        0.2, description="Extra pocket depth so magnets sit just below the back", unit="mm", min=0.0, max=1.0, step=0.05
    )
    count: int | None = param(
        None, description="Magnets in the row (Auto = spaced to suit the plate's width)", min=1, max=10, step=1
    )
    edge_margin: float = param(
        8.0,
        description="Distance from each end of the plate to the center of the outer magnets",
        unit="mm",
        min=4.0,
        max=30.0,
        step=0.5,
    )
    positions: list[tuple[float, float]] | None = param(
        None, description="Exact magnet centers, measured from the middle of the plate (Auto = an even row)"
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


def _frame_margin(params: MagneticLabelParams) -> float:
    """Space between the plate's side and text aligned to it."""
    return params.sizing.padding_x + (params.border.width if params.border.enabled else 0.0)


def _place_text(params: MagneticLabelParams) -> tuple[float, Align]:
    """Return the x of the text's anchor and its alignment, raising ``ValueError`` if it runs off the plate."""
    text = params.text
    width, height, _ = calculate_dimensions(params)
    align = _text_align(text)
    pos_x = {Align.MIN: -width / 2.0 + _frame_margin(params), Align.MAX: width / 2.0 - _frame_margin(params)}.get(
        align, 0.0
    )
    left, right, bottom, top = _text_box(text.content, text.font_size, text.font, text.font_style, align)
    slack = 1e-6
    if (
        pos_x + left < -width / 2.0 - slack
        or pos_x + right > width / 2.0 + slack
        or text.offset_y + bottom < -height / 2.0 - slack
        or text.offset_y + top > height / 2.0 + slack
    ):
        raise ValueError(
            f"Text ({right - left:.0f} x {top - bottom:.0f} mm) runs off the "
            f"{width:.0f} x {height:.0f} mm plate. Enable sizing.auto_size, enlarge the "
            "plate, or reduce font_size / offset_y."
        )
    return pos_x, align


def calculate_dimensions(params: MagneticLabelParams) -> tuple[float, float, float]:
    """Return the plate's width, height and thickness, sized to the text and magnets where needed."""
    text = params.text
    left, right, bottom, top = _text_box(text.content, text.font_size, text.font, text.font_style, Align.CENTER)
    text_w = right - left
    text_h = top - bottom

    if params.sizing.auto_size:
        plate_w = max(params.sizing.min_width, text_w + 2 * params.sizing.padding_x)
        if _text_align(text) != Align.CENTER:
            # Text against one side sits inside the frame, which can be wider than the padding.
            plate_w = max(plate_w, text_w + _frame_margin(params))
        plate_h = max(params.sizing.min_height, text_h + 2 * params.sizing.padding_y)
    else:
        plate_w = params.sizing.width
        plate_h = params.sizing.height

    # Ensure base thickness is sufficient for magnet pocket + floor thickness
    pocket_depth = (
        (params.magnets.magnet.thickness + params.magnets.pocket_depth_offset) if params.magnets.enabled else 0.0
    )
    mode = TextMode.from_str(params.text.mode) if isinstance(params.text.mode, str) else params.text.mode

    # Engraved and inlaid letters both reach into the plate from the top face
    extra_recess = params.text.depth if mode in (TextMode.DEBOSSED, TextMode.FLUSH) else 0.0
    required_min_thick = pocket_depth + extra_recess + params.plate.min_floor_thickness
    plate_thick = max(params.plate.base_thickness, required_min_thick)

    return plate_w, plate_h, plate_thick


def calculate_magnet_positions(
    plate_width: float, plate_height: float, params: MagneticLabelParams
) -> list[tuple[float, float]]:
    """Return the magnet centers as (x, y), measured from the middle of the plate."""
    mag = params.magnets
    if not mag.enabled:
        return []

    if mag.positions:
        return list(mag.positions)

    if mag.count is not None:
        count = max(1, mag.count)
    else:
        if plate_width < 36.0:
            count = 1
        elif plate_width <= 75.0:
            count = 2
        else:
            span = plate_width - 2 * mag.edge_margin
            count = max(2, round(span / 40.0) + 1)

    if count == 1:
        return [(0.0, 0.0)]

    x_left = -plate_width / 2.0 + mag.edge_margin
    x_right = plate_width / 2.0 - mag.edge_margin
    step = (x_right - x_left) / (count - 1)

    return [(round(x_left + i * step, 3), 0.0) for i in range(count)]


def _magnet_solid(magnet: MagnetDiscParams) -> Solid:
    """Draw one magnet at its measured size, standing on z = 0."""
    return Solid.make_cylinder(magnet.diameter / 2.0, magnet.thickness)


def build_magnetic_label(params: MagneticLabelParams) -> GeneratedLabel:
    """Build the label, its flush letters if any, and its magnets for previews."""
    txt = params.text
    plate = params.plate
    border = params.border
    mag = params.magnets

    mode = TextMode.from_str(txt.mode) if isinstance(txt.mode, str) else txt.mode
    font_style = _resolve_font_style(txt.font_style)

    width, height, thickness = calculate_dimensions(params)
    magnet_coords = calculate_magnet_positions(width, height, params)

    pocket_radius = (mag.magnet.diameter + mag.clearance) / 2.0
    pocket_depth = mag.magnet.thickness + mag.pocket_depth_offset

    effective_corner_radius = min(plate.corner_radius, (height / 2.0) - 0.5)

    # 1. Main Base Plate
    with BuildPart() as base_builder:
        with BuildSketch():
            if effective_corner_radius > 0:
                RectangleRounded(width, height, radius=effective_corner_radius)
            else:
                Rectangle(width, height)
        extrude(amount=thickness)

        if (not border.enabled) and plate.top_chamfer > 0.0:
            top_face = base_builder.faces().sort_by(Axis.Z)[-1]
            max_chamfer = min(plate.top_chamfer, effective_corner_radius * 0.8, 1.5)
            if max_chamfer > 0.05:
                chamfer(top_face.edges(), length=max_chamfer)

        if magnet_coords:
            with Locations(magnet_coords):
                Cylinder(
                    radius=pocket_radius,
                    height=pocket_depth,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

        if border.enabled and border.width > 0:
            with BuildSketch(Plane.XY.offset(thickness)):
                if effective_corner_radius > 0:
                    RectangleRounded(width, height, radius=effective_corner_radius)
                    inner_r = max(0.5, effective_corner_radius - border.width)
                    RectangleRounded(
                        width - 2 * border.width, height - 2 * border.width, radius=inner_r, mode=Mode.SUBTRACT
                    )
                else:
                    Rectangle(width, height)
                    Rectangle(width - 2 * border.width, height - 2 * border.width, mode=Mode.SUBTRACT)
            extrude(amount=txt.depth, mode=Mode.ADD)

            if plate.top_chamfer > 0.0:
                rim_top_face = base_builder.faces().sort_by(Axis.Z)[-1]
                outer_edges = rim_top_face.outer_wire().edges()
                max_rim_chamfer = min(plate.top_chamfer, border.width * 0.45, 1.2)
                if max_rim_chamfer > 0.05:
                    chamfer(outer_edges, length=max_rim_chamfer)

        pos_x, align_x = _place_text(params)
        pos_y = txt.offset_y
        align_y = Align.CENTER

        with BuildSketch(Plane.XY.offset(thickness)):
            with Locations([(pos_x, pos_y)]):
                Text(
                    txt=txt.content,
                    font_size=txt.font_size,
                    font=txt.font,
                    font_style=font_style,
                    align=(align_x, align_y),
                )

        if mode == TextMode.EMBOSSED:
            extrude(amount=txt.depth, mode=Mode.ADD)
        elif mode in (TextMode.DEBOSSED, TextMode.FLUSH):
            extrude(amount=-txt.depth, mode=Mode.SUBTRACT)

    # 2. Text Inlay Body (for Flush / Multi-Color 3D Printing)
    text_inlay_part: Compound | Solid | None = None
    if mode == TextMode.FLUSH:
        with BuildPart() as inlay_builder:
            with BuildSketch(Plane.XY.offset(thickness - txt.depth)):
                with Locations([(pos_x, pos_y)]):
                    Text(
                        txt=txt.content,
                        font_size=txt.font_size,
                        font=txt.font,
                        font_style=font_style,
                        align=(align_x, align_y),
                    )
            extrude(amount=txt.depth)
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


def create_magnetic_label(params: MagneticLabelParams) -> Compound | Part | Solid:
    """Build the magnetic label; flush letters come out as a second body."""
    label = build_magnetic_label(params)
    if label.text_part is not None:
        return Compound(children=[label.base_part, label.text_part])
    return label.base_part


def preview_magnetic_label(params: MagneticLabelParams) -> Compound | None:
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
