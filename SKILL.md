---
name: icon-forge
description: Search Lucide, compose or draw icons, compare candidates in four styles, and export a chosen design as SVG or React TSX. Use for interface, document, and product icons.
---

# Icon Forge

Run from the user's project root. Set `FORGE` to the folder containing this `SKILL.md`. Replace `./icon-forge` in the example with your install path, such as `./.claude/skills/icon-forge` or `./.agents/skills/icon-forge`. Use a fresh review folder for each task.

## Find or make candidates

Search by concept first and inspect promising library icons. Pass their names directly to the sheet command. If a match fits, skip composition.

```sh
FORGE=./icon-forge
review=./icon-review/cat-task
mkdir -p ./icon-review
mkdir "$review"
python3 "$FORGE/scripts/icon_forge.py" search cat check --limit 8
python3 "$FORGE/scripts/icon_forge.py" show cat
```

If no match fits, compose from library parts. Draw new geometry only where the parts fall short. Copy and edit a spec in the review folder. Set its kebab-case name and ordered elements, then build the line SVG.

```sh
cp "$FORGE/examples/specs/cat-check-a.json" "$review/cat-check-a.json"
python3 "$FORGE/scripts/icon_forge.py" compose "$review/cat-check-a.json" --out "$review/cat-check-a.svg"
```

Append `--force` when rebuilding your own temporary candidate or sheet.

## Write spec elements

- Use one shape per object in `elements`. Later elements appear on top.

- Add a library part with `{"icon":"check","translate":[12,12],"scale":0.5}`. The optional positive scale acts around the origin before the optional translation in grid units.

- Prefer `{"icon":"map-pin"}` or another library part for Lucide geometry. If you trace a Lucide shape by hand, set `"credit": true` beside `name` in the spec to include the credit comment.

- Use `{"path":"M4 12L10 18L20 6"}` for SVG path data. Separate arc flags and coordinates with spaces.

- Give `circle` an array of `[cx, cy, r]`.

- Give `rect` an array of `[x, y, width, height, rx]`. Include the required `rx` even for square corners where it is zero.

- Give `line` an array of `[x1, y1, x2, y2]`.

- Give `polyline` at least two `[x, y]` points in an array and `polygon` at least three.

- Use `{"arc":{"cx":12,"cy":12,"r":8,"start":-30,"end":30}}` for a circular arc. Measure angles in degrees from the positive x axis, increasing clockwise. Use a nonzero sweep of up to 360 degrees in either direction.

- Set an optional positive `stroke_width` on an element only for optical adjustments.

## Drawing rules

- Draw on a 24x24 grid with `viewBox="0 0 24 24"`.

- Use `stroke="currentColor"` and `fill="none"` for the line source.

- Keep the rendered stroke width at 2 even when you scale a part.

- Set `stroke-linecap="round"` and `stroke-linejoin="round"`.

- Keep ink roughly inside 2..22 on both axes unless optical balance calls for a small exception.

- Prefer simple geometry that reads at 16px.

- Leave clear space between the main outline and a badge.

## Choose a style

- Keep a line source. Add `--style line` (default), `--style duotone`, `--style solid` or `--style solid-duotone` to `compose`, `sheet` or `export`. Sheet and export accept library names and SVG paths. Use distinct output names for variants.


- Check warnings from `sheet --styles all`. It skips SVGs it cannot convert and fails if no rows remain.

- Use duotone for 34% fills under outlines, solid for filled shapes with transparent cutouts and solid-duotone for muted shapes with strong details. Close the main contour for a predictable fill. Compact outlines with a gap can fill across it. Keep arcs and checks separate.

- When warned about a gap, inspect the straight fill edge at 16px and 24px. Exterior strokes stay open. If no suitable body exists or compound paths or heavy overlaps prevent a safe fill, the tool warns and uses strokes. Two-tone fallbacks add a single translucent rim behind all strokes. Simplify crowded shapes or split compound paths if details merge.

- Run `check` on styled SVGs too. Export a styled file as it stands by omitting `--style`. Return to the line source if conversion refuses an already styled file, unsupported transform, dash or opacity. React components with cutouts need React 18 or later.

- Use `<img>` or a sprite for repeated solid SVGs with masks. For inline copies, export each with a distinct `--mask-suffix` value to generate separate mask IDs. Pasting the same markup twice duplicates the ID.

- Recolor styled React components with the `color` prop or inherited CSS `color`. The cutout surface uses `currentColor` and ignores root `stroke` and `fill` props.

## Review and deliver

Check local candidates and compare them with library matches. Substitute the actual names and paths for this task. For a library-only review, skip the local file check and pass names to the sheet.

```sh
python3 "$FORGE/scripts/icon_forge.py" check "$review"/*.svg
python3 "$FORGE/scripts/icon_forge.py" sheet "$review"/*.svg cat --out "$review/options.html" --png "$review/options.png" --title "Icon options"
python3 "$FORGE/scripts/icon_forge.py" sheet "$review"/*.svg cat --styles all --out "$review/styles.html" --png "$review/styles.png"
```

Inspect each size on both backgrounds. Bounds checks are approximate. Show the PNG and ask which candidate and style to use. If the CLI reports `PNG skipped`, share the HTML sheet for review. Leave browser policy unchanged.

Export only the selected icon in the requested format. For example, if the user chooses the first cat design in line style, use the corresponding command below. For a library selection, substitute its name for the SVG path.

```sh
python3 "$FORGE/scripts/icon_forge.py" export "$review/cat-check-a.svg" --to icons --as cat-check
python3 "$FORGE/scripts/icon_forge.py" export "$review/cat-check-a.svg" --format react --to components --as CatCheck
```

Never overwrite a project icon without explicit approval for that file. Use `--force` only after approval.

For library icons and credited SVGs, export copies `vendor/lucide/LICENSE` to `LUCIDE-LICENSE.txt` in the destination if absent. Even `--force` leaves an existing notice unchanged. Ship the Lucide ISC and applicable Feather MIT notices with derived icons.
