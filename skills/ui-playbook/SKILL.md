---
name: ui-playbook
description: A way to design UI - choosing a layout, presenting figures, interaction and motion patterns that have been tried, a ready React 19 starter, and how to test. Use when starting, redesigning or reviewing a web page, dashboard, app or screen; when a specific interaction is needed (drag, rotate, split, compare); or when the user shows a UI site to learn from or asks whether to install or buy one.
---

# UI playbook

A good screen answers **one question** of the person who opens it. The layout is the shape of that answer; motion shows what just changed.

This skill holds the thinking and the tested patterns. For motion that is not covered here, load `emil-design-eng`. When skills disagree, the order is: the user's words, the user's brand guide, this skill, then the others.

## Pick a branch

- **New page or redesign:** do all the steps below.
- **Small edit on an existing page** (text, spacing, colour, a bug; no new screen, no new layout): follow the look that is there and go straight to steps 4, 5 and 6.
- **Review a page:** do step 5 with [`references/testing.md`](references/testing.md) and report each problem with its place and its fix. For motion, add `improve-animations`.
- **Learn from a site, or decide whether to buy or install:** follow [`references/learning-from-sites.md`](references/learning-from-sites.md).

## Steps

1. **Find the question.** Write one sentence: who opens this screen, to know or do what. Done when the sentence rules at least one thing off the page.
   If the page edits or books data, also list the rules to settle (who may edit, what happens on a clash, limits, history) and ask them together with step 2.
2. **Offer directions.** Load `antialgorithm` and offer 2-3 directions that differ in kind, each with a sketch, and say which one you would pick and why. For a dashboard or internal app, one is the familiar layout and one is new (see [`references/layout.md`](references/layout.md)). Done when the user has chosen.
3. **Draw it** with made-up data, one desktop frame and one phone frame, in the design tool the user works in, then check it with `ui-ux-pro-max`. Motion cannot be judged on a still picture: describe it in words and leave it for step 5.
4. **Build.** Choose the base from the table below and take patterns from [`references/interactions.md`](references/interactions.md) before writing your own. Do light and dark together, with colour variables.
5. **Test** with [`references/testing.md`](references/testing.md). Done when every item passes, or what does not pass is named when you hand over.
6. **Write it down.** A new pattern that works gets a line in `interactions.md`; a new mistake gets a line in the trap table of `testing.md`. Done when written, or when you looked and there was nothing new.

## Choose the base

| Case | Use |
|---|---|
| Landing page, single-topic page, small internal tool with one or two screens | Hand-written HTML, CSS and JS. One file, no library |
| New app with many tables, forms and filters | React 19 with the starter: [`references/react-starter.md`](references/react-starter.md) |
| An app that works | Keep what it is built on |
| Long story told by scrolling | GSAP, for that page only |

Smoothness comes from moving the right thing: the samples in `assets/` use only CSS and `element.animate()`.

## Seven principles

1. **The subject is the layout.** When the topic has a shape of its own (a building, a working day, a route), make that the page; cards and tables only support it.
2. **One number, one sentence, one action.** Each block gives the main number, a sentence that says whether it is good or bad against what, and a button if something must be done.
3. **Waiting work comes first**, with the button right there.
4. **Drag and see.** Numbers follow the hand, there is an Undo, and there is always a way without dragging.
5. **Motion answers "what changed, and where did it go".** If it does not, drop it. Keyboard use and filters are always instant.
6. **Draw every state:** with data, empty, loading, failed, and while a button is working.
7. **Few words.** A page title is a name, not a sentence. Long explanations go to a "How to read this" page.

## Working samples

- [`assets/building/index.html`](assets/building/index.html): one-file page with a rotating solid, a wall you drag to split a floor, a sliding pill, a two-ended range, a compare tray, and slow motion at a fifth of the speed.
- [`assets/reschedule/index.html`](assets/reschedule/index.html): moving a block on a time axis, with snapping, limits, clash warning, cancel and Undo.
- [`assets/full-screen-table.js`](assets/full-screen-table.js): a "Full screen" button for every data table.
- [`assets/react-starter/`](assets/react-starter/): React 19 starter with a sample income and spending page.

Copy a sample to a working folder before you change it. All data in the samples is made up.
