# Rack Bracket

L-shaped bracket for holding equipment in a 19-inch or 10-inch rack. The front ear bolts to the rail, and the equipment screws to the side plate.

## Features

- Fits racks with cage nuts or threaded rails
- Front slots placed on the rail holes and sized for the rack's screws
- Side holes that M4 screws thread straight into
- Honeycomb, open or solid side plate
- Any length, from 1U up

## Measuring and Fit

Pick your rack under **Rack**. If it does not match one in the list, measure it, add it to the [Equipment Rack](../specs/equipment_rack/) spec, and pick that.

Check **Column Spacing (X)** and **Rear Offset** against the screw holes on your equipment.

## Parameters

### Window Width

The opening is as wide as the side holes and centered on them, unless you set a width. **Window X Offset** then slides it along the bracket. It stops at the ends of the plate and never gets narrower to fit.

Turn off **Align To Side Holes** to center the opening on the plate. The two differ because the holes start from the rear.

### Snap To Cells

This shrinks the opening slightly so the top and bottom rows are whole. Every other row still ends in half a hexagon at the sides, because the rows are staggered. To leave those halves out, raise **Min Cell Fraction** above 0.5.
