# Interaction patterns

Running in [`../assets/building/index.html`](../assets/building/index.html) unless the row names another sample; search for the function or class. State changes take 300 ms or less, and nothing moves by itself when the page opens.

| Pattern | What the viewer learns | Time | Find it in the code |
|---|---|---|---|
| White pill slides between choices | which choice was left, which is next | 200 ms | `.seg i` |
| Opens in place, the part above lifts | where the item sits in the whole | 300 ms | `.lift.up` |
| Number rolls up or down | rising or falling | 240 ms | `card(dir)` |
| Item flies to the tray | where the thing you picked is kept | 300 ms | `fly()` |
| Button sinks when pressed | it was received | 120 ms | `.b:active` |
| Tray rises from the bottom | there is a new place to keep things | in 250, out 200 ms | `.trayb` |
| Dialog appears from `scale(.96)` | a new layer lies on top | in 250, out 200 ms | `dialog` |
| Move a block on a time axis | the new time, and whether it clashes | follows the hand; snaps in 200 ms | `reschedule`: `preview()`, `commit()` |
| Drag a wall to split in two | how big each part is | follows the hand | `wall()`, `setCut()` |
| Two-ended range | what still matches | follows the hand | `.track` |
| Rotate a solid | what is on the other side | follows the hand; buttons 300 ms | `shape()`, `turnTo()` |
| Each row is a ruler with the 100% marks aligned | which row is over; measured in % of its own row, not in money | 0 | no sample |
| Arrow keys jump straight there | arrived at once | 0 | class `.kb` |

## Shared frame

```css
:root { --slow: 1; --out: cubic-bezier(.22, 1, .36, 1); }
.x { transition: transform calc(300ms * var(--slow)) var(--out); }
.kb .x { transition: none; }                 /* came from the keyboard */
@media (prefers-reduced-motion: reduce) { .x { transition: none; } }
```

`--slow: 5` makes the whole page run slowly for inspection. The sample has a switch for it; on a real page set it in DevTools.

## Dragging

Two kinds: a **handle** (wall, slider) in `building`, search `closest('.wall')`; **moving a block** in [`../assets/reschedule/index.html`](../assets/reschedule/index.html), search `pointerdown`, `preview`, `commit`.

| | Handle | Block that can be clicked and dragged |
|---|---|---|
| Capture the pointer | on press | after 6 px of movement; until then listen to `pointermove` on `window` |
| `touch-action` | `none` | `pan-y` for a sideways drag, so the page still scrolls |
| After release | stays exactly under the pointer | snaps to the nearest step |

If a clickable block captures the pointer on press, the click lands on its parent and selecting breaks.

Both kinds: `user-select: none` on the drag area. A block that snaps moves with `transform`; a handle that follows the hand without a `transition` may use `left`.

- **Pixels to value:** HTML uses `distance / getBoundingClientRect().width`; SVG uses `getScreenCTM().a`, projected on the allowed direction.
- **Moving a block needs all of:** snapping, a stop at both ends, a clash warning while dragging, going back to the old time with a reason when dropped on a clash, and cancel on `Escape` and `pointercancel`.
- **Narrow axis on a phone:** one step must be at least 6 px wide. If not, turn the axis vertical or let the user zoom in.
- **A second way:** an `input type=range` with the same value, or plus and minus buttons; arrow keys on the block itself, jumping over taken slots.
- **Undo** sits next to the result and goes back step by step. Each drop is one step.

## Area map (treemap)

Fits when a few items hold most of the total and there are about 20 to 200 items. No sample is included.

- **Keep places:** divide the rows once, using the last period, and only resize for the others. Dividing again for each period makes the boxes jump while dragging.
- **One scale for all periods:** in a smaller period the whole map shrinks inside a dashed frame that marks the largest size.
- **Negative and zero values** have no area: show them as small squares in their own strip, all of them, with a count. With many negatives, take percentages of the positive part.
- **Boxes that are too small:** the card has buttons to the next larger and smaller item, arrow keys follow the ranking, and there is always a list view.
- **Text in a box:** show the name only when its longest word fits, otherwise only the number.

## Full-screen table

[`../assets/full-screen-table.js`](../assets/full-screen-table.js): add it at the end of the page and every `.wrap` that holds a table gets a button. It uses `popover`, so the table keeps its place in the page: sorting and clicks still work and no other layer covers it. It locks the rest of the page, closes on Esc and returns focus to the button.

## Stopping halfway

Use `transition` for anything that can be clicked again quickly: it turns around from the current position, while `@keyframes` starts over. With `requestAnimationFrame`, keep the target separately (`goal`) and start from the current value.

## Rotating solids

For a building, shelf or block that turns, read [`rotating-solid.md`](rotating-solid.md).

## A bar that splits one total and changes as you type

One `flex` row; each part has `flex-grow` equal to its amount, `flex-basis: 0`, `min-width: 3px`, 2px gaps. No `transition`: number and bar follow the key at once. Parts under 5% get no text on the bar; names and amounts are in the row below (on a phone, a vertical list). The result area has `aria-live="polite"`; the bar is `role="img"` with a label that reads all the figures.
