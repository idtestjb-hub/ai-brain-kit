# Test before handing over

## Checklist

- [ ] The main job works with a mouse, with the keyboard, and at 390 px wide.
- [ ] At 390 px: `document.documentElement.scrollWidth` equals the screen width, and labels on pictures do not overlap.
- [ ] Light and dark, one screenshot each.
- [ ] Click again while something moves: it turns around from where it is, without jumping back.
- [ ] Drag with a real mouse (not only synthetic events): a handle stays under the pointer, a block lands on the nearest step; dropping on an invalid place goes back and says why.
- [ ] Drag three times without reloading, one of them onto a clash: it works every time.
- [ ] Empty, loading and failed states can all be opened and seen.
- [ ] With reduced motion on, the main job still works.
- [ ] Touch targets are 44 px on a phone; buttons with a mouse from 36 px.
- [ ] The conclusion, the KPI and the table give the same number.
- [ ] No errors in the console. No `transition: all`, and no `transition` on `left`, `top`, `width` or `height`.
- [ ] What was not tested (usually a real phone) is named when you hand over.

## Traps met before

| You see | Cause | Do |
|---|---|---|
| The first drag works, later ones cancel themselves | Text got selected, the browser starts a text drag (`dragstart`) and fires `pointercancel` | `user-select: none` on the drag area |
| Measuring motion gives one unchanging value | The browser pane is hidden and the animation clock stands still | Bring the tab to the front, check `document.visibilityState`, measure again |
| A test passes but proves nothing | The element measured does not change in that case | Pick one that must change and sample several moments |
| Text stays hidden after boxes fly | The class that hides it waits for `finished`, and the animation clock stops in a hidden tab | Add a `setTimeout` as a fallback to remove the class |
| A new message box is far too tall | A flex rule written for descendants (`.row p { flex: 1 1 320px }`) also hits `p` in a nested column, where `flex-basis` becomes height | Write the rule for direct children (`.row > p`) and measure `offsetHeight` |
| Totals differ by 0.1 in a few rows | Browsers round 5 up; Python f-strings round to even | `Decimal(repr(v))` with `ROUND_HALF_UP` |
| On a phone the sticky footer covers content | Legend and slider are both in the sticky part | Keep only the slider sticky |
| Thin light lines between stacked blocks | 1-2 px gaps show the layer below | Make the front face exactly as high as the stacking step |
| A shape turns black after `polygon` became `path` | The CSS still selects the old tag name | Give shapes a class; do not select by tag |
| On a phone a button jumps to the end of the card | An `order` rule for the outer layout also hits elements inside the card | Use a direct-child selector: `.left > .seg` |
| Labels overlap on a phone | SVG text must grow when the picture shrinks | Below 820 px drop the number, keep the name |
| The page was changed but the browser shows the old one | Cache | Add `?2` to the address while testing |
| Accents look wrong in large headings | A font rendering fault that text extraction does not show | Zoom in and compare letter by letter |
| Keyboard test: typing lands in another field | `type="date"` has three Tab stops; `autofocus` gets no keys until the pane is clicked | Click the field first and check `document.activeElement.id` |
| A transparent secondary button becomes solid in dark mode | The dark rule of `.btn` in the shared CSS wins over `.ghost` | Use a longer selector for the secondary button; capture dark mode on the first run |
| A button added to a table is out of sight on a phone | The `grid` cell stretches to the width of the table | `min-width: 0` on children, columns `minmax(0,1fr)`; measure without an open overlay, because `overflow: hidden` hides the fault |
