# Parametric 19-Inch Rackmount L-Brackets

Parametric 19-inch EIA-310 rackmount L-bracket model built with `build123d`.

---

## Features

- **Arbitrary Rack Units**: Fully parametric height supporting 1U, 2U, 3U, 4U, and arbitrary U heights with standard 1.2mm total stacking clearance (defaults to **2U Bracket - Hex Cutout**).
- **Standard EIA-310 Compliance**: Automatically places dual EIA-310 mounting slots at top and bottom edges (including 1U, spaced 31.75mm / 1.25in center-to-center) plus intermediate rack unit centers on 3U+.
- **Customizable Length & Reinforcements**: Side plate length, wall thickness, and bend/corner fillets can be customized.
- **Side Pilot Holes**: Repeating horizontal arrays of M4 thread-in pilot holes (3.3mm diameter for direct tapping into 3D prints) — centered vertically on 1U brackets and positioned within solid top/bottom margins on 2U+, with a master toggle (`side_holes.enabled`).
- **Stated Window Size & Position**: `cutout.width` is the overall window width and
  `cutout.offset_x` moves it; the two are independent. Width is decided first, then the window is
  placed and **slides** along the plate to stay on it, so asking for a width never costs you the
  ability to position it, and offsetting never shrinks it. The only automatic limit is the plate
  itself — the bend at the front and 2mm of material at either end.
- **Screw-Aligned Default**: with `cutout.width` left at `None` the window spans the end screw holes
  **outer edge to outer edge**, and `cutout.align_to_holes` centres it on the screw array rather than
  the plate's own midpoint (the array is rear-biased, so those are different). Set
  `align_to_holes=False` to anchor on the free plate span instead.
- **Clean Cell Edges** (`cutout.snap_to_cells`): the window shrinks, by at most one hex pitch, so its
  edges land cleanly on the honeycomb. Vertically the rows are discrete, so the edge sits tangent to
  the outermost tips and every row is whole. Horizontally that is impossible — a staggered lattice
  offsets alternate rows by half a pitch, and an odd row's cell always spans the gap between two
  even-row cells, so a straight edge must cut one parity. The width therefore snaps to a whole
  multiple of the hex pitch, which puts the edge through one parity's cell centres: clean half cells
  on those rows, whole cells on every other row. Raise `cutout.hex_min_cell` above `0.5` to drop the
  half cells for a ragged whole-cells-only edge instead.
- **Ventilation Styles**: Selectable center cutout styles:
  - `'hex'`: Honeycomb mesh grill for airflow (default on 2U+). The lattice is anchored on the
    window centre, so it clips symmetrically top-to-bottom and left-to-right at any `u_count`;
    `hex_stagger_z`, `hex_offset_x` / `hex_offset_z` reposition it and `hex_min_cell` drops
    unprintable edge slivers.
  - `'window'`: Clean rectangular opening.
  - `'none'`: Solid plate for maximum rigidity (used by the **1U Bracket - Solid** preset).

---

## Presets

- **2U Bracket - Hex Cutout** *(default)*: 2U 19-inch rackmount L-bracket with honeycomb ventilation, dual side M4 hole rows, and dual EIA-310 front slots.
- **1U Bracket - Solid** (`presets.json` → `1u_bracket_solid`): 1U 19-inch rackmount L-bracket with solid side plate, centered M4 side holes, and dual EIA-310 front slots.

---

## Parameter Reference (`RackBracketParams`)

| Group / Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `core.u_count` | `int` | `2` | Number of Rack Units (`1` for 1U, `2` for 2U, `3` for 3U, etc.) |
| `core.u_height_unit` | `float` | `44.45` | Nominal 1U rack height in mm ($1.75\text{ in}$) |
| `core.height_margin` | `float` | `1.2` | Subtracted height margin in mm for stacking clearance |
| `core.bracket_length` | `float` | `150.0` | Side plate depth/length in mm |
| `core.front_flange_width` | `float` | `20.0` | Front mounting ear width in mm |
| `core.thickness` | `float` | `3.0` | Bracket wall thickness in mm |
| `core.inner_bend_radius` | `float` | `1.5` | Inside L-corner fillet radius in mm |
| `core.outer_corner_radius` | `float` | `1.5` | Front ear and rear end corner radius in mm (limited by wall thickness) |
| `side_holes.enabled` | `bool` | `True` | Master toggle to enable/disable side M4 pilot hole arrays |
| `side_holes.diameter` | `float` | `3.3` | M4 thread-in pilot hole diameter in mm |
| `side_holes.spacing_x` | `float` | `25.0` | Horizontal spacing between side hole columns in mm |
| `cutout.style` | `str` | `"hex"` | Center cutout style: `"hex"`, `"window"`, or `"none"` |
| `cutout.align_to_holes` | `bool` | `True` | Centre the window on the side hole columns instead of the free plate span |
| `cutout.width` | `float?` | `None` | Overall window width in mm (`None` = outer edge to outer edge of the end screw holes) |
| `cutout.offset_x` | `float` | `0.0` | Shift the window along the bracket from its anchor, in mm |
| `cutout.snap_to_cells` | `bool` | `True` | Shrink the window, by at most one pitch, so its edges land cleanly on the lattice |
| `cutout.hex_radius` | `float` | `4.5` | Circumradius of honeycomb hex cutouts in mm |
| `cutout.hex_wall_thickness` | `float` | `1.5` | Wall thickness between adjacent hex cells in mm |
| `cutout.hex_stagger_z` | `bool` | `False` | Seat a row gap on the window centreline instead of a hex row |
| `cutout.hex_offset_x` | `float` | `0.0` | Shift the honeycomb lattice sideways from the window centre in mm |
| `cutout.hex_offset_z` | `float` | `0.0` | Shift the honeycomb lattice vertically from the window centre in mm |
| `cutout.hex_min_cell` | `float` | `0.25` | Discard edge cells below this fraction of a whole hex's area |
| `rack_slots.single_slot_1u` | `bool` | `False` | For 1U brackets: `False` for 2 EIA-310 end slots, `True` for 1 centered slot |

---

## Usage

Configure the parameters in `RackBracketParams` and run the script:

```bash
python3 rack_bracket.py
```

Generated `.step` and `.stl` files are saved to the gitignored repo-root `exports/` folder.

### Export Settings

At the top of `rack_bracket.py`, you can toggle exports using standard repo settings:

```python
EXPORT_STL: bool = False                # Save .stl to repo-root exports/ (default: False)
EXPORT_STEP: bool = False               # Save .step to repo-root exports/ (default: False)
```

### Python / Scripting API

```python
from rack_bracket import CoreParams, CutoutParams, RackBracketParams, create_rack_bracket

params = RackBracketParams(
    core=CoreParams(u_count=3, bracket_length=150.0),
    cutout=CutoutParams(style="hex"),
)

bracket = create_rack_bracket(params)
```
