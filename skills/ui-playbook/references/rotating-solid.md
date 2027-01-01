# A solid that rotates, in SVG

Enough for a few hundred shapes, under 1 ms per drawing, no WebGL:

1. One function `P(X, Y, z)` projects a point using the rotation and the tilt.
2. Draw a face when its normal points to the viewer; mix its shade by direction with `color-mix`, so colours change gradually while turning.
3. Put all windows with the same status into one `path`.
4. Keep two jobs apart: `shape()` recalculates the shapes when turning, `paint()` only changes colour classes when selecting.
5. The click area is a transparent shape that stays still, outside the moving part, so hovering does not flicker.
