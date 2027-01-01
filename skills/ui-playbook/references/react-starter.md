# React 19 starter

React 19, Tailwind 4 and Vite, plus the free part (MIT) of [cottoncandy](https://github.com/stochastichimp/cottoncandy), pinned at commit `bcd3fa3`. For new apps with many tables and forms. It is about 208 KB of compressed code, so write single-topic pages by hand.

## Set up

```powershell
python -B "$HOME\.claude\skills\ui-playbook\assets\react-starter\create_app.py" <empty folder>
```

On a Mac: `python3 -B ~/.claude/skills/ui-playbook/assets/react-starter/create_app.py <empty folder>`. It needs Node.js.

The cottoncandy code is in `cottoncandy-bcd3fa3.zip`; the script checks its checksum before unpacking. Libraries are installed with `npm ci --ignore-scripts` from `package-lock.json`, so every setup gives the same versions. Only that step needs the network. Then, in the new folder: `npm run typecheck`, `npm run build`, `npm run dev`.

To upgrade: read what changed, zip `components`, `lib`, `styles.d.ts` and `LICENSE` (renamed `LICENSE-cottoncandy`) of the new commit, then change `COMMIT` and `SHA256` in the script. For other library versions, run `npm install --ignore-scripts` in a trial setup and copy `package-lock.json` back to `template/`. Keep `LICENSE-cottoncandy` with the code.

## Where to change things

- **Colours, text sizes, button sizes:** only `src/theme.css`. Leave `components/` as it is, so you can still upgrade.
- **Another language:** the library ships English, Japanese and Chinese. For others, pass a word pack through `LanguageProvider` (`core/language`), copying the `*_LABELS` of each component you use.
- **Status marks in tables:** `TableStatus mark` takes `done`, `failed`, `asking`, `running`, `skipped`.

## Components worth using

| Need | Use | Note |
|---|---|---|
| A number, a sentence, an action | `insight-card` | `kind="lead"` on one card per page; at most three `rows`; when `onAction` returns a promise the button locks until it is done |
| Table | `data-table` | becomes a list on a phone; has `loading`, `failed`, `onRetry`, `empty` |
| Compare two series by month | `mu-grouped-bars` | click the legend to hide or show a series |
| Filter on several conditions | `filter-bar` | shares `fields` with the table |

The full list is in `CATALOG.md` of the cottoncandy repo.
