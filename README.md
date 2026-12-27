# odv Grotesk

![odv Grotesk in Bold, with the names of its six styles and a line of Hungarian, Greek and technical text](preview/cover.svg)

A modified Schibsted Grotesk family, extended with Greek and maths characters.
Primarily designed for odv.hu and LaTeX writing.

The family has three members, released together under one version: **odv Grotesk** for text, **odv Grotesk Technical** for drawings and schedules, and **odv Math** for equations.

![Sizes, units and Greek letters set large, beside a wall build-up with thicknesses, conductivities and check marks](preview/use.svg)

![The outlines of a, g and S with their points and handles](preview/outlines.svg)

![The curvature of e, 3 and S drawn as teeth on the outline: where two curves meet, their curvatures meet](preview/curvature.svg)

![Four details enlarged: the eased corner of a, the level terminal of s, the square dot of i, and the join of n](preview/details.svg)

[Schibsted Grotesk](https://github.com/schibsted/schibsted-grotesk) covers Latin but has only eight Greek letters (Δ Π Σ Ω α β μ π) and a partial set of maths symbols.
That is enough for a website, not for technical writing with ζ, χ, κ and ∇ in it.
odv Grotesk adds the missing characters in the same style, and reshapes a few letters (below). 
Everything else is as it was (each release contains more and more personalisation).
It is an independent modified version under the Open Font License, not affiliated with Schibsted.

## What is added

![odv Grotesk: capitals, lowercase, accents, Greek, figures, punctuation and maths in a grid](preview/glyphs.svg)

| | |
|---|---|
| Greek capitals | Γ Θ Λ Ξ Φ Ψ, plus Α Β Ε Ζ Η Ι Κ Μ Ν Ο Ρ Τ Υ Χ (same shapes as the Latin letters) |
| Greek lowercase | γ δ ε ζ η θ ι κ λ ν ξ ο ρ σ ς τ υ φ χ ψ ω, plus ϵ and ϕ (the symbol forms LaTeX uses for `\epsilon` and `\phi`) and ϑ (temperatures) |
| Greek accents | ά έ ή ί ό ύ ώ ϊ ϋ ΐ ΰ, Ά Έ Ή Ί Ό Ύ Ώ Ϊ Ϋ, ΄ ΅ (monotonic). Combining accents sit on every Greek letter |
| Maths | ∇ ∈ ∉ ∀ ∃ ∓ ⋅ ∼ ⊥ ∩ ∪ ⊂ ⊃ ⊆ ⊇ ∧ ∨ ⇒ ⇔ ∝ ∥ ‖ ≅ ∠ △ |
| Figures | subscripts ₀–₉ (CO₂), the raised signs ⁺ ⁻ (m⁻¹, 10⁻³), ⅓ ⅔ ⅛ ⅜ ⅝ ⅞ |
| Technical | ⌀ (diameter sign: a circle as tall as the figures, struck through as Ø is, spaced like 0). For schedules and legends ✓ ☐ ☑ □ ■ ● ▲ ▼ |
| Spaces and hyphens | thin (U+2009), narrow no-break (U+202F), hair, figure, punctuation, en and em spaces; the hyphens U+2010 and U+2011 (no line break) |

Styles: Regular, Medium, Bold and their italics (Schibsted's static weights, not the variable font).
Still missing: the rest of the maths symbols (they come when a text needs them - we deal with mostly building physics-related problems, consider our use case limited).

## What is changed

| | |
|---|---|
| I | no serifs: a plain stem, spaced like the stem of H |
| e | the end of the lower stroke is cut level, so the opening is a horizontal slot |
| a | the top of the bowl runs flat out from the stem and turns down in a corner whose curvature eases in from the flat and out into the bowl, with no point where the bend starts. The terminal at the top is cut level at the height of its tip (upright styles. The italic a is single-storey and unchanged) |
| c | both terminals cut level |
| s | both terminals cut level at the height of their inner corners, like e and c, and 3% wider (its stroke weights kept), so it does not read small beside z |
| C G S J 2 3 5 6 9 | the same: every curved terminal cut level at the height of its inner corner, the outer edge carried on (the tabular figures, superiors and fractions follow). The 3 is cut at the height of its tips instead, so its ends do not hang towards the middle |
| terminals | a curved stroke cut level (c e s C G S J 2 3 5 6 9) does not swell into its end: from the top or bottom of its bowl the outer edge eases in, so the end is a little under halfway (0.45) from the thin to the side of o, O or 0 |
| r | the arm ends in a vertical cut, like the flags of f j y t. The cut stands at the tip of the arm, so the r keeps its reach and spacing |
| i j | square dot, top level with the top of l, overhanging the stem by the same amount on each side in every weight (so relatively less in heavier weights). It is the same glyph as the dot accent and the dieresis, so ä ö ü ż İ turn square too |
| i j | stems a touch heavier than n's (4.5%), so they don't read thin next to round letters: i and j match |
| u n h m | (upright) the bottom of the u's counter is symmetric about the middle of the two stems, instead of sitting low on one side and climbing high into the other stem. On the side where the bowl joins the stem, the outside follows the counter, keeping its old distance from it, so the join keeps its weight and drops a little with the counter. On the round side the outside keeps Schibsted's own curve, blended in around the extreme, so the shoulder keeps its fullness. The n, the h and each arch of the m are the u turned round and get the same; the m's arches meet in a point where their new outsides cross. In Medium and Bold they are drawn on the thinned stems, as smooth curves |
| p | counter moved right so stem and bowl are equally thick, which widens the join |
| joins | (n m h u r b d p q a þ, α η μ) where an arch or bowl runs into its stem, the stroke is never thinner than a set share of the stem: 0.64 in Regular, 0.59 in Medium and 0.48 in Bold, as in the upright n, and 0.57, 0.53 and 0.43 in the italics. The outside moves out at the stem and fades to nothing at the top or bottom of the arch ([`scripts/join_floor.py`](scripts/join_floor.py)) |
| f t (italics) | the upright f and t slanted, instead of the cursive forms, placed and spaced as the italic places its own letters |
| . , ! ? | square dots, the size of i's, and a comma with a square head and a straight tail leaning left, cut level (: ; … · ŀ and the quotes ‘ ’ “ ” ‚ „ are made of them and follow) |
| contrast | Medium and Bold (and their italics) have thinner verticals, so horizontals no longer look thin next to the stems: thin to thick is 0.87 in every weight, about what Schibsted drew its own Italic with. The tops and bottoms of rounds run into short smooth curves instead of the point the thinning would leave, and crotches (b d p q n h m u r a, 6 9 & $) stay a point instead of opening into a short flat. Where an arch or bowl meets a straight stem (n h m u r, b d p q), the arch is thinned less and less towards the stem, so the junction keeps Schibsted's weight |
| z E F T Z L H | in Medium and Bold the straight bars back to Schibsted's proportion to the thinned stem (about 0.85), so these letters are not darker than the rest |
| spacing | the bowls of b p þ and d q, and the shoulder of h, have the room Schibsted gave them only in kerned pairs in their sidebearings, so pairs it did not kern (`od`, `bd`, `hu`) sit like the rest. In the proportional figures (`pnum`) the 1 is a little tighter on the left: its light flag no longer leaves a hole before it, as in 1911 |
| figures | equal width by default, so columns of numbers line up even in programs that apply no OpenType features (CAD and drafting software, many table tools). Each is the proportional figure's own drawing in a narrower slot than Schibsted's tabular figures (1200 units instead of 1300), so running text is not spread out; the 1 keeps Schibsted's tabular 1, whose foot fills the slot. Regular and Medium share the width, so a total in Medium lines up under Regular rows; Bold's is 1260, so its 4 has the room Medium's has. The proportional figures are still there behind `pnum`, and fractions, superiors and ordinals work from either |
| kerning | no letter is kerned further from a round than from a stem: lowercase rounds (o b p e c s before o d c e q a s), capital rounds (O D Q C G S B P before O C G Q S) and the figures among themselves, so `pod`, `OCO` and `1960` sit evenly. z is pulled half as close to o c e s. The en dash keeps from a figure the distance one 0 keeps from the next, so year ranges such as 1967–2026 are not crowded, in both kinds of figures |
| corners | where a straight edge turns through a quarter into another by way of a curve (the hooks of f j t y l, g's ear, a's spur, { } ∫ ƒ, the drawn ζ ξ ς τ), the curve is redrawn so its curvature rises from nothing and falls back to nothing, with no point where the bend starts. It starts where the old curve did. The short flat that thinning leaves at the top of an arch or the bottom of a bowl is not an edge, so the arches of n h m u U J β ß ℓ μ keep their round shoulders |
| curves | Schibsted's own small kinks straightened and curvature steps between quadratic pieces evened out, in every glyph. Smooth points stay smooth when rounded to whole units, and curves that the reshaping leaves in many short pieces are fitted again with a few ([`scripts/polish.py`](scripts/polish.py)), within 1.4 units |

Accented forms (Í, é, ą, ç…), IJ, the fi ligatures and Greek Ι are built from these glyphs and follow them. Č č Ě ě ň ř Š š Ť Ž ž ǎ Ǧ, which Schibsted draws as single outlines, are rebuilt as the letter and its caron so they follow too.
The changes are recipes in [`scripts/modify.py`](scripts/modify.py) (the terminal taper in [`scripts/taper.py`](scripts/taper.py), the eased corners in [`scripts/fair.py`](scripts/fair.py)), applied to each style at build time.

## Download

Built fonts are on the [Releases page](https://github.com/odv-hu/odv-grotesk/releases), one release per version: `odvGrotesk-*.woff2` for the web, `odvGrotesk-*.ttf` for macOS and LuaLaTeX, `odvGroteskTechnical-*` for CAD (below), `odvMath-Regular.otf` / `.woff2` (the maths font, below), or a zip with all of them and their licences.
They are not kept in git.

To release a version: set `VERSION` in `scripts/build.py`, add its entry to `FONTLOG.txt`, commit, then push the tag `v<version>`.
[`.github/workflows/release.yml`](.github/workflows/release.yml) builds every style from the committed UFOs and publishes the release with the FONTLOG entry as notes.
It never replaces an existing release.
Alternatively, after merging the version bump, run Release on main with the new tag and the create_tag option checked. The workflow verifies the desktop and web fonts before tagging, then downloads and compares every published asset.

Pull requests touching the font sources or build scripts run Outline checks. The outlines.txt artifact lists changes in final TrueType contours and advance widths. New spurs and duplicate points fail the check, and so does any step, sliver, kink or short bend in any glyph, new or old (§, the italic g and the ogonek keep the kinks Schibsted drew), and any join thinner than its least share of the stem. In σ and ω a turn of a degree or more fails too. Near-smooth turns (0.5–15 degrees) and curvature ratios above 1.8 are advisory. The glyph-images artifact holds every redrawn glyph before and after ([`scripts/glyph_images.py`](scripts/glyph_images.py)), and a comment on the pull request sums up what changed, how far, and whether any advance width did. Branches named release-X.Y.Z also build odv Math and verify every font file.

## How it is made

### The drawings

The outlines are in [`drawings/`](drawings): four UFO fonts, Regular, Bold, Italic and Bold Italic, that open in any font editor (Glyphs, FontLab, RoboFont, FontForge). They are cubic curves with as few points as the shape needs, at the extremes. To change a letter, move its points there and build. Three things to keep:

- **The same points in Regular and Bold**, in the same order, and in Italic and Bold Italic. Medium has no drawings: [`scripts/drawings.py`](scripts/drawings.py) calculates it, a quarter of the way from Regular to Bold. A letter drawn too differently in the two gets a drawing of its own in `Medium.ufo` and `MediumItalic.ufo` (so far only the cedilla for capitals).
- **The width.** Widths come from the scripts below, and the build stops if a drawing has another.
- **No accented letters.** They are put together from these drawings when the fonts are built.
- **Even curves.** Where two curves meet, they have the same curvature, not only the same direction. A jump of more than 10 % fails the check.

![R, e and 5 in Regular and Bold on top of each other, their points joined by short lines](preview/weights.svg)

`python3 scripts/drawings.py` checks that the drawings fit together.

Subscripts, fractions, ✓ and the other signs that are plain shapes or parts of other characters are not in `drawings/`: [`scripts/characters.py`](scripts/characters.py) makes them from the finished outlines.

The drawings were made from the outlines of 0.5.1, which the recipes above and below produced. Those recipes still run first, because they also make the widths, the kerning and the features, but the outlines they draw are replaced at the end.

### The recipes

The new glyphs are drawn by [`scripts/draw.py`](scripts/draw.py) from recipes rather than by hand:
κ is k cut at the x-height, ρ is the bowl of p with a stem, ∇ is Δ turned over, ⇒ is → with the shaft doubled, and letters with no Latin relative (ζ, λ, ψ, Ψ…) are stroked along a centre line.
Stem widths, heights and sidebearings are measured from each style of the font, so the same recipes produce every weight and the italic.
The result goes into `sources/<style>.ufo`, which opens in any font editor.
A glyph finished by hand goes into `sources/hand-edited.txt`, and the script leaves it alone from then on.

The spacing is evened out from Schibsted's own numbers: where it kerns a letter further than its model against nearly everything (d 16-18 units further than o, h about 28 further than n), [`scripts/space.py`](scripts/space.py) moves that into the sidebearing and takes it off the kerning again, so the pairs it kerned look as before and the ones it missed open up to match. [`scripts/kern.py`](scripts/kern.py) then caps the kerning of rounds at what the same letter gets against a stem.

The Greek letters are kerned like Latin letters with the same sides: [`scripts/kern.py`](scripts/kern.py) puts Τ in T's kerning classes, Λ in A's, Γ in E's on the left and T's on the right, and so on, so `ΓΑΤΑ` sits like `AVATAR`.

Accented Greek is built by [`scripts/accents.py`](scripts/accents.py): every Greek letter gets a top anchor (the Latin twin's, or centred over the top of the drawn glyph), so combining accents land on it, and the monotonic letters ά…ώ, Ά…Ώ are composites of the letter and the font's own acute and dieresis. On the capitals the tonos stands to the left. In ΐ ΰ the dots spread to let the acute stand between them.

[`scripts/build.py`](scripts/build.py) downloads the pinned Schibsted Grotesk release, merges the glyphs from the UFOs, adds the Greek kerning, draws the outlines again from `drawings/`, renames the family and writes:

- `fonts/ttf/odvGrotesk-*.ttf` for macOS and LuaLaTeX,
- `fonts/webfonts/odvGrotesk-*.woff2` for the website,
- `odvGroteskTechnical-*` in both folders, made from the finished odv Grotesk by [`scripts/technical.py`](scripts/technical.py).

```sh
pip install -r requirements.txt
python3 scripts/build.py              # draw + build all styles
python3 scripts/build.py --no-draw    # build from the UFOs as they are (after hand edits)
python3 scripts/build.py Regular      # one style
python3 scripts/specimen.py           # redraw preview/glyphs.svg from the built fonts
python3 scripts/graphics.py           # and the other pictures in this file
```

The released fonts are unhinted (#6). To try TrueType hinting for Windows screens at
standard resolution (#20), build with `--hint`: [`scripts/hint.py`](scripts/hint.py) runs
ttfautohint over the finished `.ttf` files, with the same options for all six styles, and
leaves the webfonts unhinted. [`scripts/hintsheet.py`](scripts/hintsheet.py) draws small
text with and without hints, next to Schibsted Grotesk, for comparison:

```sh
python3 scripts/hint.py fonts/ttf/*.ttf -o hinted/        # hint an existing build
pip install -r requirements-check.txt                     # freetype-py, uharfbuzz, Pillow
python3 scripts/hintsheet.py fonts/ttf hinted preview/hinting.png upstream
```

## odv Grotesk Technical

For drawings, where notes, dimensions and room stamps have to stay where they were put. The letters, their widths and their kerning are odv Grotesk's, and so are the signs for drawings: the build stops if a shared character differs. What differs:

- **Four styles:** Regular, Bold and their italics. Windows puts Medium in a family of its own and macOS does not, so a drawing set in it could lose its font between the two; these four have the same family name on both.
- **Its own family name.** Both can be installed side by side, and a drawing set in Technical does not move when odv Grotesk is updated.
- **One line height.** odv Grotesk carries two, 2528 units and, for older Windows programs, 3070 (2048 to the em). Technical has 2528 everywhere. All Hungarian letters fit; only Ǻ ǻ ĺ ĥ, and Ọ in Bold, reach past it.

It is a trial version: until Technical 1.0 its widths and line height can still change, and line breaks in a drawing with them (#52). [`scripts/check_layout.py`](scripts/check_layout.py) compares every build with the last release: names, line height, widths, kerning, and where sample notes break into lines. It reports for now; from 1.0 on a change in Technical will fail.

```sh
python3 scripts/check_layout.py last-release fonts/ttf    # two folders of .ttf files
```

## odv Math

The equations go with odv Grotesk in Computer Modern. **odv Math** is New Computer Modern Math Book enlarged to 112 %, the size at which odv-latex sets it next to the grotesk, so Keynote and odv.hu (where it can be MathML's `math` font) get the same size from the same file at its nominal size. [`scripts/odvmath.py`](scripts/odvmath.py) downloads the pinned New Computer Modern and changes only `unitsPerEm` (1000 → 893): the outlines, metrics and `MATH` table are New Computer Modern's. It is renamed and keeps its own licence, the GUST Font License `GUST-FONT-LICENSE.txt` and `README-odvMath.txt` come with it in the release.

## Maths in LaTeX

odv Grotesk is a text font, not a maths font: it has no maths spacing, italic correction or script sizes, so equations stay in Computer Modern.
[odv-latex](https://github.com/odv-hu/odv-latex) (`odv.sty`) sets text in odv Grotesk and maths in Computer Modern enlarged to 112 %: odv Math when it is installed, New Computer Modern Book otherwise.
The Greek letters here are for running text, Keynote and the website.
[`preview/preview.tex`](preview/preview.tex) shows the glyphs, and equations in odv Math as `odv.sty` sets them.

## Licence

SIL Open Font License 1.1, see [OFL.txt](OFL.txt). Changes are logged in [FONTLOG.txt](FONTLOG.txt).
The original design is © 2023 The Schibsted-Grotesk Project Authors.
odv Math is under the GUST Font License, as New Computer Modern (© Antonis Tsolomitis, after Computer Modern by Donald E. Knuth) is.

### Comparing Greek spacing

Open the type-proof artifact from Outline checks and choose Greek. The proof embeds both builds. Select a flagged pair to enlarge it, or use the paragraph, word, accent, normalization and equation samples. The measurements use a fixed corpus even while you edit the preview.

To generate the same files locally, install NumPy and HarfBuzz's `hb-shape` command, then run `python3 scripts/weight_proof.py base/fonts/ttf fonts/ttf comparison.html`. The adjacent `comparison.greek.json` contains all pair measurements and style comparisons.

HarfBuzz shapes 2,360 ordered pairs per style with kerning enabled and disabled. The final Greek pass in `scripts/greek_finish.py` reserves 32 units of horizontal clearance for accents. Individual pair adjustments reclaim surplus space in kerned Greek text. The same pass fits the two bowls of ω with mirrored quadratic curves and joins the bowl of σ to its top bar with a horizontal tangent. The Curves and Clearance presets show both changes. At each integer row centre, sampled outlines give the signed horizontal gap and filled intervals confirm contact. Quadratics use 24 steps. A contact is a review flag, including mixed-case stress tests. Very small details can fall between samples. Extra space compares the median gap over 20–80% of x-height with the pair without accents. The report lists gaps over 0.1 em above the control and highlights increases over 0.025 em relative to the base build. These thresholds guide visual review. Ink percentages compare equally weighted lowercase alphabets. The NFC/NFD check compares glyphs, positions and advances after shaping.
