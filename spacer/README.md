# Spacer

Fills the gap between a drawer or enclosure and whatever sits inside it, so nothing slides around. It can be a straight bar, or a corner, T or cross.

## Features

- Straight, L, T and cross shapes
- Mirrored versions for opposite corners
- Any number of notches and holes, to clear locks, latches and bolts
- Hollow underside to save filament
- Scoop in the top for lifting the spacer out

## Measuring and Fit

Measure the gap at both ends, since drawers are rarely square, and use the smaller number for **Leg X Width** or **Leg Y Width**. Measure around locks and bolts before you add cutouts for them.

## Parameters

### Junction

The two leg lengths choose the shape. Set one to 0 for a straight spacer, or use both for a corner. A leg no longer than the other is wide would not stick out, so it is left out.

With both legs, **Leg X Align** and **Leg Y Align** set where they meet. Leave both at `start` for an L, set one to `center` for a T, or set both to `center` for a cross.

An offset slides a leg no further than the ends of the other one. A straight spacer hides the junction controls.

For the opposite corner, turn on **Mirror X**. Cutouts are mirrored too, so you do not need to move them.

### Edge Treatment

**Corner Radius** rounds a straight spacer. On a corner, T or cross, it only sets the corners left on Auto, and **Inner Corner Radius** goes up to half the length of the shortest arm.

**Edge Radius** stops where the walls, the corners or a short arm run out of room. For a larger bevel, raise the radius of the corners it goes around.

### Hollow

The walls keep their thickness around rounded corners, and the top keeps its thickness under the finger notch.

### Finger Notch

The scoop stays between the sides of the spacer. For a deeper scoop, lower its **Radius**.

### Cutouts

**Align** and **Offset** place a cutout along the leg, and **Vertical Align** and **Vertical Offset** place it up the side. A **Vertical Offset** of 0 leaves a notch open at the top or bottom edge, and a larger one makes a closed hole.

On a straight spacer, every cutout goes on its one leg.

Cutouts go all the way through unless you set a **Depth**. **Side** then picks which face the pocket is on.

A cutout must leave the spacer in one piece, so **Height** goes no lower than where a notch all the way through still leaves 1.5 mm above or below it. If a cutout still cuts the spacer apart, the model says so instead of building.
