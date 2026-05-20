# Session Handoff: `extract-style-system` Skill

**Created:** 2026-05-20
**Source session:** `claude/compare-cli-extensions-Auk82` branch on `jebenton2/bluesuitestudio`
**Continue from:** A Claude Code session opened in the **Relume React wireframe repo** (React + Vite/Next + Tailwind v4 + shadcn/ui). Not this repo.

---

## TL;DR for the next session

Build a Claude Code skill that:
1. Takes a reference website URL (e.g. a Webflow template demo)
2. Runs an existing `webflow-to-html` skill on it to get a local HTML export
3. Extracts a complete style system (design tokens, Tailwind config, shadcn theme, motion, voice, style guide)
4. Applies that style system to the Relume React wireframe in the current repo

The skill chains: `webflow-to-html` → `extract-style-system` → restyle pass.

---

## Decided approach (hybrid pipeline)

```
Reference Webflow template URL
        │
        ▼
[webflow-to-html skill]            ← already exists in user's setup
        │ ./reference-export/
        ▼
[serve locally + designlang MCP]   ← fast extraction (tokens, motion, voice, shadcn theme)
        │ ./design-system/
        ▼
[PostCSS-AST parse of export CSS]  ← verify exact token values
        │ tokens-verified.json
        ▼
[Chrome DevTools MCP]              ← capture hover/focus states the static CSS misses
        │
        ▼
Merge → tailwind.config.ts + app/globals.css + STYLE_GUIDE.md
        │
        ▼
[apply-style-system subagent]      ← rewrite Tailwind classes in src/components/sections/**
```

### Why this stack
- Pre-conversion to HTML gives exact hex/rem values from real CSS (no LLM eyeballing)
- `designlang` already emits shadcn-compatible CSS variables + Tailwind v4 config in one command
- Chrome DevTools MCP fills the one gap CSS-only can't cover: forced `:hover`/`:focus` states
- All free, all re-runnable, no API costs

---

## Setup steps for the next session

### 1. Install the two required MCPs
```bash
claude mcp add designlang npx designlang mcp
claude mcp add chrome-devtools npx chrome-devtools-mcp@latest
```

Verify with `claude mcp list`.

### 2. Confirm the `webflow-to-html` skill is present
The user mentioned they have an existing Webflow → HTML conversion skill. Locate it (likely in `~/.claude/skills/` or the project's `.claude/skills/`) and note its exact name. The new skill needs to invoke it in Phase 0.

### 3. Scaffold the new skill at project level
Create `.claude/skills/extract-style-system/SKILL.md` in the Relume repo with the contents in the **"Skill scaffold"** section below.

### 4. Add to project `CLAUDE.md`
Append:
```markdown
## Style system
- Source of truth: `STYLE_GUIDE.md` + `app/globals.css` + `tailwind.config.ts`.
- Never hard-code colors, font sizes, radii, or shadows in components — use token classes.
- To restyle from a reference URL, invoke the `extract-style-system` skill.
```

---

## Skill scaffold (paste into `.claude/skills/extract-style-system/SKILL.md`)

```markdown
---
name: extract-style-system
description: Derive a complete style system (Tailwind v4 + shadcn CSS variables + STYLE_GUIDE.md) from a reference website and apply it to the current Relume wireframe. Use when the user provides a reference URL (or a local Webflow HTML export) and asks to restyle, re-skin, or apply the visual identity of that site. Chains with the webflow-to-html skill upstream. Requires the designlang and chrome-devtools MCPs.
---

# Extract Style System

## When to use
User says one of:
- "make this look like <URL>"
- "steal the design from <URL>"
- "apply the style from this Webflow template to my wireframe"
- "restyle src/components/sections/** to match <URL>"

## Required MCPs
- `designlang` — `claude mcp add designlang npx designlang mcp`
- `chrome-devtools` — `claude mcp add chrome-devtools npx chrome-devtools-mcp@latest`

## Workflow

### Phase 0 — Acquire local HTML
- If input is a Webflow template URL → invoke the `webflow-to-html` skill first; output to `./reference-export/`.
- If input is already a local folder → skip.

### Phase 1 — Fast extraction with designlang
- `npx serve ./reference-export -p 4173 &` (note the PID and port)
- Call designlang MCP: extract `http://localhost:4173 --full -o ./design-system/`
- Read into context: `*-design-tokens.json`, `*-shadcn-theme.css`, `*-tailwind.config.js`, `*-motion-tokens.json`, `*-design-language.md`

### Phase 2 — Verify with CSS-AST parse
- Walk `./reference-export/css/*.css` with PostCSS (`npx postcss`).
- For each token category (colors, type, spacing, radius, shadow, motion), compare designlang's values against the literal CSS declarations.
- Where they disagree, trust the raw CSS.
- Write `./design-system/tokens-verified.json`.

### Phase 3 — Capture interactive states
- Chrome DevTools MCP: navigate to `http://localhost:4173`
- `evaluate_script` to:
  - Read `:root` custom properties via `getComputedStyle(document.documentElement)`
  - Force `:hover`/`:focus` on `button`, `a`, `[class*="card"]`, `[class*="cta"]` and capture computed styles
  - Enumerate `transition` and `animation` declarations across the stylesheet
- Append results to `tokens-verified.json` as `states.hover`, `states.focus`, `motion.*`.

### Phase 4 — Emit final artifacts
Overwrite if existing:

**`app/globals.css`** — shadcn-style `:root` block:
```css
:root {
  --background: <hsl>;
  --foreground: <hsl>;
  --primary: <hsl>;
  --primary-foreground: <hsl>;
  --secondary: <hsl>;
  --secondary-foreground: <hsl>;
  --muted: <hsl>;
  --muted-foreground: <hsl>;
  --accent: <hsl>;
  --accent-foreground: <hsl>;
  --destructive: <hsl>;
  --destructive-foreground: <hsl>;
  --border: <hsl>;
  --input: <hsl>;
  --ring: <hsl>;
  --radius: <rem>;
}
```

**`tailwind.config.ts`** — extend with:
- `colors` referencing CSS vars
- `fontFamily`, `fontSize` scale
- `borderRadius`, `boxShadow`
- `transitionTimingFunction`, `transitionDuration`
- `screens` (breakpoints from media queries)

**`STYLE_GUIDE.md`** — sections:
1. Source (URL + capture date)
2. Tokens (palette, type, spacing, radius, shadow)
3. Components (button/input/card/nav variants with hover/focus)
4. Layout (container max-widths, section padding, grid rhythm)
5. Motion (durations, easings, common transitions)
6. Voice (tone notes from designlang's `*-voice.json`)

### Phase 5 — Apply to Relume wireframe
For every file under `src/components/sections/**`:
- Replace literal Tailwind color utilities (`bg-blue-600`, `text-gray-900`) with token classes (`bg-primary`, `text-foreground`)
- Replace hard-coded sizes with token-aligned scale
- Apply container max-width and section padding from STYLE_GUIDE.md
- Add hover transitions on buttons/cards using captured duration/easing tokens
- **DO NOT** change semantic HTML, component structure, or copy

### Phase 6 — Visual diff
- `npm run dev`
- Chrome DevTools MCP: screenshot localhost at 360 / 768 / 1280 / 1920
- Compare to `./design-system/reference-screenshots/`
- Report mismatches as a checklist for human review

## Stop-and-ask conditions
- More than one plausible primary color → present candidates with screenshots, ask user to pick
- WCAG contrast below AA → flag, propose accessible alternative, do not silently change
- Reference uses CSS-in-JS with unstable class names → warn the user that hex values are estimated and recommend Method 3 (vision-only) instead
- Reference URL behind auth → ask for `--cookie` or a manual local export

## Outputs (must exist after run)
- `reference-export/` (Webflow→HTML output)
- `design-system/` (designlang outputs + `tokens-verified.json` + screenshots)
- `app/globals.css` (CSS variables)
- `tailwind.config.ts` (extended)
- `STYLE_GUIDE.md` (human-readable)

## Trigger prompt
"Use extract-style-system. Reference: <URL or ./reference-export>. Restyle src/components/sections/**."
```

---

## Test plan

Once installed:

1. **Smoke test the MCPs**
   - `claude mcp list` — confirm both `designlang` and `chrome-devtools` show as connected
   - Ask Claude: "Use designlang to extract tokens from https://stripe.com and write to /tmp/test-tokens/." Verify it produces files.

2. **Small section test**
   - Pick ONE component from `src/components/sections/` (e.g. the hero)
   - Pick a Webflow template demo URL (suggest: a minimalist one for first run — easier to validate)
   - Run the full skill scoped to just that one section
   - Visually compare before/after at 1280px width

3. **Token verification**
   - Open `design-system/tokens-verified.json` and `design-system/*-design-tokens.json`
   - Spot-check 3 colors against the live reference site using browser DevTools color picker
   - If hex values are within ΔE 2, the pipeline is working

4. **Full restyle**
   - Run against all of `src/components/sections/**`
   - Take the diff to the user for review before committing

---

## Open questions to confirm with the user in the next session

1. **What's the actual path of the Relume React wireframe?** Not in `bluesuitestudio` (that's a Webflow export).
2. **What's the exact name of the existing `webflow-to-html` skill?** Needed for the Phase 0 invocation.
3. **Is the Relume repo on a Syncthing-synced folder on the Mac mini?** Affects whether project-level skills travel automatically between machines or need git sync.
4. **Reference URL(s) for first test run?** User wanted to pick from "Webflow template demo sites" — get 1-2 concrete URLs.
5. **Tailwind v4 confirmed?** v4 uses `@theme` directive instead of `tailwind.config.ts` extension — adjust skill output if so.

---

## What was NOT done in the source session

- Skill files were **not** created in `bluesuitestudio` because that repo is the Webflow HTML export, not the React wireframe. Creating them there would have referenced paths that don't exist.
- MCPs were **not** installed (source session was the cloud sandbox; user runs on Mac mini)
- No SSH/Syncthing setup was possible from the cloud sandbox

---

## Background research summary

Methods evaluated (full research in source session conversation):

| Rank | Method | Why |
|---|---|---|
| 1 | designlang MCP on local HTML | One-shot extraction, shadcn-compatible output |
| 2 | PostCSS-AST parse of exported CSS | Highest fidelity on raw tokens |
| 3 | Chrome DevTools MCP for state capture | Fills hover/focus gap |
| 4 | Firecrawl branding API | Skip — local export is better data |
| 5 | Playwright vision-only | Fallback only when no export possible |

Honorable mention: [`JCodesMore/ai-website-cloner-template`](https://github.com/JCodesMore/ai-website-cloner-template) (13k stars) — useful reference implementation but clones whole site, overkill for restyling an existing wireframe.

### Key sources
- [design-extract / designlang](https://github.com/Manavarya09/design-extract)
- [chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp)
- [Playwright MCP](https://github.com/microsoft/playwright-mcp)
- [Firecrawl branding cookbook](https://docs.firecrawl.dev/developer-guides/cookbooks/brand-style-guide-generator-cookbook)
- [Anthropic skills repo](https://github.com/anthropics/skills)

---

## How to start the next session

In the Relume React wireframe repo:

```
/clear
```

Then paste this prompt:

> Read `HANDOFF-extract-style-system.md` (or paste this doc's contents). I want to execute the plan: install the two MCPs, scaffold the skill at `.claude/skills/extract-style-system/SKILL.md`, then we'll smoke-test against one Webflow template demo URL on one hero section. Confirm the open questions before scaffolding.
