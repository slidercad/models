# Parametric Shaft End Cap

Parametric build123d end cap designed for rod and shaft assemblies, such as 1/2" rod shelf brackets used for filament spool storage. The cap presses onto the rod to prevent filament spools from sliding off while providing smooth, bump-safe outer profiles.

---

## Features

- **Parametric Shaft Dimensions**: Configurable shaft diameter (defaults to 12 mm; use the 1/2" preset for 12.7 mm) and dialed-in 3D print fit clearance (default 0.2 mm).
- **Customizable Collar**: Configurable press-fit collar sleeve length and wall thickness for sturdy grip strength.
- **Filament Retention Flange**: Wide flange with customizable diameter and thickness, reinforced with a stress-relief fillet to the collar body.
- **Multiple End Cap Styles**:
  - `'round'` *(default)*: Flat face with a rounded front rim (`flange.front_radius = 0` gives a crisp edge).
  - `'dome'`: Spherical dome protecting hands and heads from bumps. Full hemisphere or custom `cap.dome_height`.
  - `'chamfer'`: Conical beveled face with adjustable `cap.chamfer_length`.
- **Easy Press-Fit Lead-In**: 45° internal chamfer at the mouth of the collar bore for effortless alignment and insertion onto rods.
- **Invisible Internal Vent Channel**: Longitudinal groove along the internal collar bore vents trapped air backwards out the collar mouth, allowing a 100% solid, flawless front face.
- **Optional Air-Relief Vent Hole**: Optional coaxial through-hole if a through-bore or tap-out access is desired (off by default).
- **Optional Finger Grip Flutes**: Scalloped perimeter flutes around the flange for quick grip and twisting during removal.

---

## Parameter Reference (`ShaftEndCapParams`)

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `core.shaft_diameter` | `12.0` | Nominal shaft/rod diameter (mm; 12.7 = 1/2 in) |
| `core.fit_clearance` | `0.2` | Diametral clearance added to the bore (mm) |
| `core.collar_length` | `18.0` | Sleeve length pressing onto the shaft (mm) |
| `core.collar_wall_thickness` | `2.4` | Collar wall thickness (mm) |
| `core.lead_in_chamfer` | `1.0` | Bore mouth chamfer (mm) |
| `flange.diameter` | `40.0` | Retaining flange diameter (mm) |
| `flange.thickness` | `4.0` | Flange thickness (mm) |
| `flange.fillet` | `2.0` | Fillet between collar and flange (mm) |
| `flange.front_radius` | `2.0` | Front rim radius, `round` style only (mm) |
| `flange.rear_radius` | `2.0` | Rear rim radius (mm) |
| `cap.style` | `'round'` | `'round'`, `'dome'` or `'chamfer'` |
| `cap.dome_height` | `0.0` | Dome height (0 = full hemisphere) |
| `cap.chamfer_length` | `2.5` | 45° bevel length (mm) |
| `vent_hole.enabled` | `False` | Coaxial air-relief through-hole |
| `vent_hole.diameter` | `2.0` | Vent hole diameter (mm) |
| `vent_channel.enabled` | `True` | Internal vent channel along the bore |
| `vent_channel.width` | `1.0` | Channel width (mm) |
| `vent_channel.depth` | `0.6` | Channel depth (mm) |
| `grip_grooves.enabled` | `False` | Scalloped grip grooves around the flange |
| `grip_grooves.count` | `12` | Number of grooves |
| `grip_grooves.radius` | `1.2` | Groove cutter radius (mm) |

---

## Usage

Configure parameters in `ShaftEndCapParams` at the top of `shaft_end_cap.py` and run:

```bash
python3 shaft_end_cap.py
```

### Export Configuration

Toggle export flags at the top of `shaft_end_cap.py` to generate STEP and STL files into the gitignored repo-root `exports/` folder:

```python
EXPORT_STL: bool = False                # Save .stl to repo-root exports/ (default: False)
EXPORT_STEP: bool = False               # Save .step to repo-root exports/ (default: False)
```

### Python API Example

```python
from shaft_end_cap import (
    CapTipParams, CoreParams, FlangeParams, GripGroovesParams,
    ShaftEndCapParams, create_shaft_end_cap,
)

# 1/2" rod filament shelf cap with a bump-safe dome and grip grooves
params = ShaftEndCapParams(
    core=CoreParams(shaft_diameter=12.7),
    flange=FlangeParams(diameter=34.0),
    cap=CapTipParams(style="dome"),
    grip_grooves=GripGroovesParams(enabled=True),
)

cap = create_shaft_end_cap(params)
```
