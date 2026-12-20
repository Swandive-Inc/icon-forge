# Icon Forge

Icon Forge is an agent skill and a local Python CLI for finding, drawing, and comparing icons. Start with the bundled Lucide library, try a few designs at actual interface sizes, then export the one you choose.

![Icon Forge — a flame over an anvil and a cube in four icon styles](examples/social-preview.png)

![Checkpoint and cat candidates at 16, 24 and 48 px on light and dark backgrounds](examples/candidates.png)

## Features

- Search 2,199 bundled Lucide icons by name, tag, or similar words.
- Combine scaled and translated library parts in a JSON spec. Draw missing details with paths, arcs, and simple shapes on a 24 × 24 grid.
- Preview line, duotone, solid, and solid-duotone variants. Compare candidates at 16, 24, and 48 px on light and dark backgrounds in HTML or PNG.
- Export the selected design as SVG or a React TypeScript component (`.tsx`).

## Requirements

Python 3.9 or newer with the standard library is enough for the CLI and HTML sheets. No pip packages are required.

For PNG sheets, install Chromium or Google Chrome on your PATH, or set `ICON_FORGE_CHROME` to the executable. On Linux the CLI can also use the librsvg and Cairo shared libraries. If PNG rendering fails, open the HTML sheet. React components that use masks for cutouts require React 18 or later.

## Installation

Clone the full repository so the scripts can find the bundled icon data.

```sh
git clone https://github.com/Swandive-Inc/icon-forge.git
cd icon-forge
```

Point your agent at [SKILL.md](SKILL.md). For automatic discovery, place the entire `icon-forge` directory in one of these locations.

| Agent | Within a project | For your user account |
| --- | --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/icon-forge/` | `~/.claude/skills/icon-forge/` |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills/icon-forge/` | `~/.agents/skills/icon-forge/` |

For other agents that read SKILL.md, keep the checkout anywhere accessible and give the agent the path to that file. Try this prompt.

> Use Icon Forge to design a verified cat profile icon. Show me a few options at small sizes on both backgrounds and wait for my choice before exporting a React component.

## CLI walkthrough

Run these commands from the repository root in a POSIX shell. Start with a library search and inspect an SVG.

```sh
python3 scripts/icon_forge.py search nfc checkpoint --limit 8
python3 scripts/icon_forge.py show nfc
```

To place an NFC signal inside a map pin, build a candidate from the [checkpoint spec](examples/specs/nfc-checkpoint-a.json). Compare it with two library icons.

```sh
mkdir -p icon-review
python3 scripts/icon_forge.py compose examples/specs/nfc-checkpoint-a.json --out icon-review/checkpoint.svg
python3 scripts/icon_forge.py check icon-review/checkpoint.svg
python3 scripts/icon_forge.py sheet nfc map-pin-check icon-review/checkpoint.svg --out icon-review/options.html --png icon-review/options.png
python3 scripts/icon_forge.py sheet icon-review/checkpoint.svg --styles all --out icon-review/styles.html --png icon-review/styles.png
```

Open the sheets and check that the signal stays legible at 16 px. If you choose the composed design, run the command for your target format. Replace the SVG path with a library name if you choose a stock icon.

```sh
python3 scripts/icon_forge.py export icon-review/checkpoint.svg --to icons --as nfc-checkpoint
python3 scripts/icon_forge.py export icon-review/checkpoint.svg --format react --to components --as NfcCheckpoint
```

Existing outputs are protected. Use a fresh review directory for another pass or append `--force` to replace a specific output intentionally.

## Tests

Run the regression tests from the repository root.

```sh
python3 -B scripts/test_styles.py
```

## Styles and limitations

Keep the line SVG as your source. Use `--style` with `compose`, `sheet`, or `export` to generate a variant. Use `sheet --styles all` to compare all four.

| Style | Appearance |
| --- | --- |
| `line` | Original outlines with rounded strokes |
| `duotone` | Outlines over a 34% opacity fill |
| `solid` | Filled shapes with transparent cutouts for details |
| `solid-duotone` | Muted shapes with stronger details |

![Four styles compared across checkpoint and cat designs](examples/styles.png)

Fills are heuristic. An open contour may acquire a straight fill edge across a gap. Compound paths or overlapping shapes may fall back to strokes, with a translucent rim in two-tone styles. Read the warnings and inspect both backgrounds. Close the main contour and keep separate details such as checks in their own elements.

An all-styles sheet skips candidates it cannot convert and fails if none remain. To preserve a styled SVG, omit `--style` on export. For repeated inline SVGs with masks, use a distinct `--mask-suffix` for each copy to avoid duplicate IDs.

## Licenses

Icon Forge is distributed under the [MIT License](LICENSE), copyright © 2026 Swandive Inc.

Icon Forge bundles 2,199 Lucide icons from the npm package `lucide-static` version 1.94.0. Bundled icons are credited to Lucide Icons and Contributors under ISC. Icons derived from Feather also carry the original MIT notice. See the [complete attribution and icon list](vendor/lucide/LICENSE). Exporting library icons or credited designs adds `LUCIDE-LICENSE.txt` to the destination if absent. Include that file when distributing those icons. For hand-traced Lucide geometry, set `"credit": true` at the top level of the spec.

## 日本語概要

Icon Forge は、同梱の Lucide アイコン 2,199 点を検索し、パーツの組み合わせや描画で新しいアイコンを作れるエージェント向けスキル兼 CLI です。4 種類のスタイルを明暗両方の背景で比較し、選んだ案を SVG または React（TSX）で書き出せます。Python 3.9 以上の標準ライブラリで HTML の比較表を作成できます。PNG 出力には Chromium などが必要です。Lucide 由来のアイコンを配布する際は、書き出し先の `LUCIDE-LICENSE.txt` を同梱してください。
