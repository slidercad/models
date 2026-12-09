# Parametric Spacer Generator

Parametric spacer generator built with `build123d`. Generates straight bars, L-corners, mirrored L-corners, T-shapes, and cross (`+`) spacers for filling gaps in drawers, enclosures, trays, and shelving—complete with configurable notches, pockets, and pass-through cutouts.

---

## Features

- **Intuitive Dimension-Driven Generation**:
  - Setting both `core.leg_x_length > 0` and `core.leg_y_length > 0` generates an **L-corner**, **T-shape**, or **Cross (`+`)** piece depending on `leg_x_align` / `leg_y_align` and offsets.
  - Setting `leg_y_length = 0` automatically generates a **straight Leg X spacer** (`leg_x_length` × `leg_x_width`).
  - Setting `leg_x_length = 0` automatically generates a **straight Leg Y spacer** (`leg_y_length` × `leg_y_width`).
- **Independent Leg Widths, Lengths & Mirroring**:
  - Set each leg's length, width, and junction alignment/offset independently.
  - Flip `mirror_x` or `mirror_y` to mirror asymmetric L-shapes (and their cutouts) for opposite corners.
  - Single shared height across both legs.
- **Corner & Edge Radius Control**:
  - `corner_radius`: Smooth vertical corners in the XY plane.
  - `outer_corner_radius` / `inner_corner_radius` / `end_corner_radius`: Independent control over outer junction corners, inside junction corners, and arm end faces.
  - `edge_radius` & `edge_treatment`: Selectable `'fillet'` (rounded) or `'chamfer'` (45° bevel) along the top perimeter.
- **Notches, Pockets & Pass-Through Cutouts (`cutouts.enabled`)**:
  - Add any number of `SpacerCutout` entries to `cutouts.items` along either leg using `align`/`offset` and `v_align`/`v_offset`.
  - Supports `"rectangle"`, `"circle"`, and `"chamfer"` profiles, optional `entry_radius` (`"fillet"` or `"chamfer"`) where edge cutouts meet the top/bottom border, full through-cuts or partial-depth pockets, and closed interior windows/bolt holes.
- **Hollow / Shell Mode** (`hollow.enabled`):
  - Hollows out the underside with customizable `wall_thickness` and `top_thickness`.
- **Finger-Lift Scoop** (`finger_notch.enabled`):
  - Optional top recess scoop for easy removal from tight spaces.

---

## Spacer Geometry

### Junction Piece (Both `leg_x_length > 0` and `leg_y_length > 0`)
```text
  Y (Side Wall)
   ^
Ly |   +------------+
   |   |            |  Leg Y
   |   |            |  Width: leg_y_width (in X)
   |   |            |  Length: leg_y_length (in Y)
   |   |            |
Wx |   |     (0,0)  +------------------------+
   |   |     Outer            Inner Corner   |  Leg X
   |   |    Corner            (inner_radius) |  Width: leg_x_width (in Y)
 0 +---+-------------------------------------+---> X (Front Wall)
       0     Wy                               Lx
```

### Straight Piece (`leg_y_length = 0` or `leg_x_length = 0`)
```text
         +---------------------------------------+
         |                                       |
  Width  |            Top Face                   |
         |   (filleted/chamfered perimeter)      |
         |                                       |
         +---------------------------------------+
                           Length
```

---

## Usage

Configure the parameters in `SpacerParams` at the top of [`spacer.py`](spacer.py) and execute the script:

```bash
python spacer.py
```

When enabled, `.stl` and `.step` files are saved to the gitignored repo-root `exports/` folder.

### Export Configuration

At the top of `spacer.py`, exports can be toggled using standard configuration variables:

```python
EXPORT_STL: bool = False  # Save .stl to repo-root exports/ (default: False)
EXPORT_STEP: bool = False  # Save .step to repo-root exports/ (default: False)
```

---

## Python / Scripting API

Run from the repository root.

```python
from spacer.spacer import (
    CoreParams,
    CutoutsParams,
    JunctionParams,
    SpacerCutout,
    SpacerParams,
    create_spacer,
)

# 1. Mirrored corner piece with a lock clearance notch
corner_spacer = create_spacer(
    SpacerParams(
        core=CoreParams(leg_x_length=180.0, leg_y_length=238.0),
        junction=JunctionParams(mirror_x=True),
        cutouts=CutoutsParams(
            enabled=True,
            items=[
                SpacerCutout(leg="x", align="end", offset=15.0, length=50.0, height=16.0, radius=3.0, entry_radius=3.0)
            ],
        ),
    )
)

# 2. Centered T-shape spacer
t_spacer = create_spacer(
    SpacerParams(
        core=CoreParams(height=40.0, leg_x_length=180.0, leg_y_length=120.0),
        junction=JunctionParams(leg_y_align="center"),
    )
)

# 3. Straight spacer (leg_y_length = 0 omits Leg Y)
straight_spacer = create_spacer(
    SpacerParams(
        core=CoreParams(height=12.0, leg_x_length=150.0, leg_x_width=15.5, leg_y_length=0.0),
    )
)
```

---

## Parameter Reference (`SpacerParams`)

The default preset is a straight 238 × 15 × 56 mm Leg Y spacer.

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `core.height` | `56.0` | Shared spacer height (mm) |
| `core.leg_x_length` | `0.0` | Length of Leg X (mm); 0 omits it |
| `core.leg_x_width` | `15.0` | Thickness of Leg X (mm) |
| `core.leg_y_length` | `238.0` | Length of Leg Y (mm); 0 omits it |
| `core.leg_y_width` | `15.0` | Thickness of Leg Y (mm) |
| `junction.mirror_x` | `False` | Mirror left ↔ right |
| `junction.mirror_y` | `False` | Mirror front ↔ back |
| `junction.leg_y_align` | `start` | Anchor for Leg Y along X: `start`, `center` (T-shape) or `end` |
| `junction.leg_y_offset` | `0.0` | Shift of Leg Y from its anchor (mm) |
| `junction.leg_x_align` | `start` | Anchor for Leg X along Y: `start`, `center` or `end` |
| `junction.leg_x_offset` | `0.0` | Shift of Leg X from its anchor (mm) |
| `edges.corner_radius` | `2.0` | General vertical corner radius (mm) |
| `edges.outer_corner_radius` | `Auto` | Outer junction corner radius (Auto = `corner_radius`) |
| `edges.inner_corner_radius` | `4.0` | Inside junction corner radius (mm) |
| `edges.end_corner_radius` | `0.0` | Radius on arm ends (mm) |
| `edges.edge_radius` | `1.0` | Top perimeter radius/bevel (mm) |
| `edges.edge_treatment` | `fillet` | `fillet` or `chamfer` |
| `hollow.enabled` | `False` | Hollow out the underside |
| `hollow.wall_thickness` | `2.0` | Side wall thickness when hollow (mm) |
| `hollow.top_thickness` | `2.0` | Roof thickness when hollow (mm) |
| `finger_notch.enabled` | `False` | Finger-lift scoop in the top face |
| `finger_notch.radius` | `12.0` | Scoop cutter radius (mm) |
| `finger_notch.depth` | `2.5` | Scoop depth (mm) |
| `cutouts.enabled` | `False` | Apply the entries in `cutouts.items` |
| `cutouts.items` | `one Leg X notch` | List of `SpacerCutout` notches, pockets or pass-throughs |

### Cutout Parameters (`SpacerCutout`)

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `leg` | `str` | `"x"` | Which leg to cut: `"x"` or `"y"` |
| `align` | `str` | `"start"` | Horizontal anchor along leg: `"start"` (corner), `"center"`, or `"end"` (far end) |
| `offset` | `float` | `0.0` | Distance inward from `"start"`/`"end"`, or `+/-` shift from `"center"` (mm) |
| `v_align` | `str` | `"top"` | Vertical anchor: `"top"`, `"center"`, or `"bottom"` |
| `v_offset` | `float` | `0.0` | Distance inward from `"top"`/`"bottom"` (`0` = edge notch; `> 0` = closed hole/window), or `+/-` shift from `"center"` (mm) |
| `length` | `float` | `50.0` | Length of the cutout along the leg (mm) |
| `height` | `float` | `20.0` | Vertical height of the cutout (mm) |
| `shape` | `str` | `"rectangle"` | `"rectangle"` (`"square"`), `"circle"` (`"arc"`), or `"chamfer"` (`"trapezoid"`) |
| `radius` | `float` | `0.0` | Inside corner fillet for `"rectangle"`, circle radius for `"circle"` (`0` = auto), or ramp width for `"chamfer"` (`0` = 45° ramp) |
| `entry_radius` | `float` | `0.0` | Rounds/bevels the 90° outer corners where an edge cutout meets the top or bottom border (mm) |
| `entry_treatment` | `str` | `"fillet"` | Treatment for `entry_radius`: `"fillet"` (smooth curve) or `"chamfer"` (45° bevel) |
| `depth` | `Optional[float]` | `None` | Cut depth through spacer thickness (mm). `None` = full through-cut |
| `side` | `str` | `"outer"` | Face to cut from when `depth` is set: `"outer"` (wall side) or `"inner"` (bin side) |
