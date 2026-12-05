# SpecForge — "THERMAL" Design & Architecture Specification (`DESIGN.md`)

## 1. Confirmed Diagnosis of `v1` (Superseded)

Reviewing the `v1` implementation (`_backup_v1/`):
1. **Default AI Editorial Template**: Beige paper + slate-navy button + serif heading with an italic last word (`Task *Factory*`, `One task at a *time*`, etc.) appeared on every section. Deleted completely.
2. **Narrow Column Inside Wide Viewport**: Content sat squeezed in a ~450–1200px column inside 1440–1920px screens with dead margins. Replaced with full-bleed `min(1680px, 100% - 10vw)`.
3. **Tiny Cramped UI Text**: Labels were 9–12px and crowded inside nested boxes. Enforced `>= 13px` minimum everywhere, `17–18px` body, and `clamp(3.5rem, 11vw, 12rem)` section display titles (hero up to `clamp(5rem, 22vw, 26rem)`).
4. **Nested Box Noise**: Cards inside cards (`exhibit > facts > stages > gates > quote > evidence`). Boxes banned by default; structure uses whitespace, hairlines, and scale.
5. **Text & Chrome Overload**: Eyebrows, intro paragraphs, helper sentences, breadcrumbs, status strip, legend, left text index, theme toggle, and repeated `"awaiting run"` strings crowded every viewport. Replaced with `<= 40` visible words per 100vh slice, moving explanations into one shared anchored popover (`?` pills + hover/focus) and slide-over drawers.
6. **Judge Tour Overlap**: Tour bar overlapped content. Replaced with a single-line bottom-center pill (`<= 10 words`), `scroll-margin-bottom: 140px`, upper-55% target alignment, and 25% page dim.
7. **Uniform Layout & Decorative Motion**: Every section followed heading-left / widget-below. Rebuilt so every section has a distinct layout, scale, and expressive physics-driven motion.

---

## 2. "THERMAL" Visual System

**Thesis**: SpecForge forges specifications; heat reveals what is weak. The entire site is neutral graphite, and **temperature (`--heat: 0..1`) is the only color system**.

### 2.1 Single Theme Tokens (Graphite Neutral + Heat Ramp)
```css
--ink:       #0a0a0b;                   /* neutral graphite ground */
--ink-2:     #111113;                   /* single raised surface, used sparingly */
--line:      rgba(255, 255, 255, 0.09);
--text:      #f3f1ec;
--text-dim:  rgba(243, 241, 236, 0.62); /* >= AA contrast on --ink */

/* 5-Stop Heat Ramp (the ONLY colors in the site) */
--h0: #3b4552; /* cold steel = pending / failed slash */
--h1: #7a2a10; /* dull red   = warming */
--h2: #e8501a; /* orange     = active / running */
--h3: #ffb347; /* amber      = nearly there */
--h4: #fff1d0; /* white-hot  = verified / passed */
```
Registered custom property `@property --heat { syntax: "<number>"; inherits: true; initial-value: 0; }` drives live color mixing via CSS `color-mix()` across the ramp.

### 2.2 Colorblind-Safe State Encoding (Shape + Glyph + Heat)
- **Pending**: cold steel (`--h0`), dotted outline, glyph `·` (never prints `"awaiting run"` in cells; detail lives in popover / `aria-label`).
- **Running**: orange (`--h2`) pulse while active.
- **Pass**: filled white-hot (`--h4`), glyph `●`.
- **Fail**: hollow with diagonal slash, cold steel (`--h0`), glyph `⁄`.

---

## 3. Typography (Self-Hosted `.woff2` in `/fonts/`)

- **Display + UI**: `Bricolage Grotesque` (variable `wght` 200–800, `wdth` 75–100, `opsz` 12–96, SIL OFL) — `bricolage-grotesque-latin.woff2` + metric-matched `Bricolage Fallback`. **No italics anywhere.**
- **Mono**: `Geist Mono` (`wght` 400–700, SIL OFL) — `geist-mono-latin.woff2` + `geist-mono-symbols.woff2` + `Geist Mono Fallback`. Tabular figures always; used only for numbers, commands, and file paths.
- **Scale**:
  - Hero `SPEC` / `FORGE`: `clamp(4.4rem, 19vw, 21rem)`, weight `300..800`, width `75..100` (variable-axis heat reactive).
  - Section headings: `clamp(3.25rem, 10vw, 10.5rem)`, weight `700`, tracking `-0.04em`, leading `0.88`.
  - Body: `clamp(1.0625rem, 1rem + 0.15vw, 1.125rem)` (`17–18px`). Minimum UI size: `13px` (`0.8125rem`).

---

## 4. Layout & Section Architecture

Container: `min(1680px, 100% - 10vw)`, 8px spacing rhythm, `min-height: 100svh` sections, radius `0` everywhere except pills/circles/cursor (`999px`).

| Section | Layout | Primary Interaction |
| :--- | :--- | :--- |
| **Header + Index** | Minimal top bar (logo mark, 4 links, `⌘K`), auto-hides down / returns up. Left edge `2px` heat-thread with 8 notches. Bottom-left fixed status dot + `0/5 verified`. | Scroll-direction hide/show; notch hover popover; status popover w/ 4-glyph legend. |
| **Hero** | Full-screen `SPEC` / `FORGE`, 1 line copy, `Enter` + `Tour` pills, giant `0.0 → 1.0` scroll counter. | Pointer heat-reactive variable font (`wght`/`wdth`/`--heat`) + `96×54` 2D LUT heat-field canvas + first-visit 900ms sweep. |
| **`01 Flow`** | Pinned sticky stage (`~300vh` wrapper), full-width horizontal wire with 9 circle nodes + sample diff below. | Scroll scrubs hot packet along wire; drops/fails/loops at `gauntlet ↔ repair_loop`; sample diff types at node 5. |
| **`02 Tasks`** | 5 tall vertical expanding slabs (`flex: 1 → 5`), collapsed = huge outlined number + rotated `vertical-rl` name. Mobile `<760px`: stacked accordion. | Hover (150ms intent) / click / arrows expand slab; `Details ↗` opens 520px right drawer (bottom sheet on mobile). |
| **`03 Gauntlet`** | Full-width draggable 7-notch rail (`G0–G6`) above borderless Mutation 40-square grid + Reward 8-pip toggle row. | Drag thumb / range input; click `G4` to crack rail with jagged SVG stroke (`spec_gap`, `attempt 1/3`) and auto-recover. |
| **`04 Matrix`** | Full-width 5×5 grid of large circles (`min(9vw, 120px)`). | Crosshair row/col lens + 25% dim on non-axis cells + `<=6px` magnetic pull + diagonal-outward entrance wave. |
| **`05 Ledger`** | 5 hairline-separated typographic rows with 5 glyph pips (`nop`, `oracle`, `×3`, `mutation`, `solvers`). | Row hover lifts heat + opens popover with exact values; click jumps to slab. |
| **`06 Replay`** | Giant single-line CLI command with `$`, blinking block cursor, `replay` / `live` tabs, `copy` button. | First-view typing animation + crossfade tab switch. |
| **`07 Scope` + Footer** | Single `Not yet verified · 5` trigger opening Scope drawer; single-line footer with logo, `BSD-3-Clause`, repo, 4-glyph legend. | Drawer lists honest verification caveats without crowding the canvas. |

---

## 5. Motion & Performance System

- Tokens: `--ease-out: cubic-bezier(.16, 1, .3, 1)`, `--ease-io: cubic-bezier(.65, 0, .35, 1)`, `--ease-spring: cubic-bezier(.34, 1.56, .64, 1)`, `--t-fast: 120ms`, `--t-base: 240ms`, `--t-slow: 600ms`, `--t-hero: 900ms`.
- **Single shared `requestAnimationFrame` loop** driving: hero letter lerp, `96×54` canvas diffusion/decay/LUT render, and custom context cursor (`view`, `drag`, `run`, `copy`, `open`). Paused automatically when offscreen (`IntersectionObserver`) or `document.hidden`.
- `prefers-reduced-motion: reduce`: disables canvas loop, custom cursor, pointer lerp, scroll-scrubbing, and transitions; renders complete static lit state.
- Components: `#custom-cursor`, `#shared-popover` (`<= 260px`), `#detail-drawer` (`520px` focus-trapped), `#cmd-palette` (`560px` centered), `#tour-pill` (single-line bottom-center).
