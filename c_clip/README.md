# Parametric C-Clip

Parametric `build123d` snap-on C-clip for cylindrical rods and shafts—usable as a retaining clip (e.g., filament spool keeper, shaft collar) or axial spacer without requiring disassembly. Includes a smooth inside-edge cutout bordering the shaft for easy gripping and removal, with optional outer wall reinforcement for large finger-pull loops.

---

## Features

- **Parametric Clip Thickness**: Configure exact axial thickness (`core.thickness`, Z height) along the rod.
- **Parametric Shaft & Outer Diameters**: Independently specify `core.inside_diameter` (nominal rod/shaft size), `core.fit_clearance` (default `0.2 mm` diametral clearance for 3D printing), and `core.outside_diameter`.
- **Snap-On C-Opening**: Configurable `jaw.opening_angle` (`< 180°` so the clip wraps around and retains itself on the shaft), `jaw.jaw_flare_angle` (controls how straight/closed the outer jaw edges are relative to the inner rim), `jaw.jaw_curve_depth` (gently bows each jaw face inward into a smooth C-curve between the outer and inner points), and independent `jaw.inner_tip_fillet` / `jaw.outer_tip_fillet` jaw radii.
- **Inside-Edge Removal Cutout**: Smooth elliptical cutout bordering the shaft (defaulting to the spine opposite the C-opening at `180°`) with filleted entry corners to reduce bending stress risers while creating a pocket for a fingernail, finger, or small tool to grab and remove the clip. Optionally enable `removal_notch.reinforce_outer` to smoothly expand the outer profile into a G1-tangent reinforced lobe behind large cutouts—preserving spine strength even when `depth` exceeds the ring wall thickness.
- **Subtle Edge Chamfer**: Optional small bevel on the top and bottom perimeter edges to prevent print-bed elephant's foot and sharp edges.

---

## Parameter Reference (`CClipParams`)

`Auto` sizes follow the shaft diameter, so changing `core.inside_diameter` alone always gives a usable clip.

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `core.thickness` | `12.0` | Axial thickness along the shaft (mm) |
| `core.inside_diameter` | `44.0` | Nominal rod/shaft diameter (mm) |
| `core.outside_diameter` | `Auto` | Outer diameter. Auto adds a 3–10 mm wall to the shaft (64 mm at 44 mm) |
| `core.fit_clearance` | `0.2` | Diametral bore clearance (mm) |
| `jaw.opening_angle` | `120.0` | Inner C-opening angle (°, below 180 for retention) |
| `jaw.jaw_flare_angle` | `8.0` | Jaw cut angle (°, 0 = parallel slot) |
| `jaw.jaw_curve_depth` | `1.2` | Concave bow depth along each jaw face (mm) |
| `jaw.inner_tip_fillet` | `4.0` | Rounding where jaw meets bore (mm) |
| `jaw.outer_tip_fillet` | `2.4` | Outer jaw tip rounding (mm) |
| `removal_notch.enabled` | `True` | Inside-edge grab/remove cutout |
| `removal_notch.width` | `Auto` | Tangential cutout width. Auto scales with the shaft, up to 32 mm |
| `removal_notch.depth` | `Auto` | Radial cutout depth. Auto is 60% of the wall, up to 6 mm |
| `removal_notch.angle` | `180.0` | Cutout position (°, 180 = opposite the opening) |
| `removal_notch.fillet` | `0.6` | Transition fillet at the bore (mm) |
| `removal_notch.reinforce_outer` | `False` | Expand the outer profile behind the cutout |
| `removal_notch.spine_wall` | `Auto` | Wall behind the cutout when reinforced (Auto = ring wall) |
| `edge_chamfer.enabled` | `True` | Top and bottom edge bevel |
| `edge_chamfer.size` | `0.3` | Bevel size (mm) |

---

## Usage

Configure parameters in `CClipParams` at the top of `c_clip.py` and run:

```bash
python3 c_clip.py
```

### Export Configuration

Toggle export flags at the top of `c_clip.py` to generate STEP and STL files into the gitignored repo-root `exports/` folder:

```python
EXPORT_STL: bool = False      # Save .stl to repo-root exports/ (default: False)
EXPORT_STEP: bool = False     # Save .step to repo-root exports/ (default: False)
```

### Python API Example

```python
from c_clip import CClipParams, CoreParams, RemovalNotchParams, create_c_clip

# Compact spool-holder retaining clip with reinforced finger-pull loop
params = CClipParams(
    core=CoreParams(thickness=10.0, inside_diameter=25.0, outside_diameter=37.0),
    removal_notch=RemovalNotchParams(
        width=19.0,
        depth=14.0,
        reinforce_outer=True,
    ),
)

clip = create_c_clip(params)
```
