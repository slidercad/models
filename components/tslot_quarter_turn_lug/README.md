# T-Slot Quarter-Turn Lug

Drops into a T-slot and locks with a 90° turn. It is the shared part that holds the [Utility Hook](../../tslot_hook/) and [Panel Mount Block](../../tslot_panel_mount_block/) in place, and prints on its own as a test plug.

## Features

- Follows the shape of any extrusion in the [T-Slot Profile](../../specs/tslot_profile/) spec
- Self-locking axial wedge cam on the wings tightens as you turn to 90°
- Stops at 90°, turning either way to lock
- Prints on its side, so the layers run along the neck where the load is

## Measuring and Fit

Pick the **Fit Test Plug** preset (or set **Standalone Output** to **Test Plug**), print it, and try it in your extrusion. The grip is marked with the settings that change the fit, in millimeters:

- **W**, Slot Width Clearance: raise it if the plug will not drop in.
- **S**, Stop Clearance: raise it if the plug stops before 90°, or lower it if it turns too far.
- **N**, Neck Length Offset: raise it if the plug is too tight to turn, or lower it if it is loose once locked.

If the corners rub as it turns, raise **Sweep Clearance**, which is not marked. If the lug turns back too easily once locked, raise **Locking Cam Ramp** (or set it to `0` for a flat bearing face). Then use the same values under **Lug** in the hook or panel block.

## Notes

Print spare lugs from the hook or panel block, not from here, so the dovetail matches.
