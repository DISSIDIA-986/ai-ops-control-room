# Design System — AI Ops Control Room

## Product Context
- **What this is:** AI operations monitoring platform with LLM evaluation pipeline as the core feature
- **Who it's for:** AI operations teams (concept); course instructor and classmates (demo audience)
- **Space/industry:** AI/ML operations, monitoring dashboards (peers: Datadog, Grafana, Weights & Biases)
- **Project type:** Data dashboard / operations console

## Aesthetic Direction
- **Direction:** Industrial/Refined — function-first but with taste. Not Grafana's raw utilitarianism, not a marketing site's flash. A well-designed control console.
- **Decoration level:** Minimal — let data do all the visual work. No decorative patterns, no gradient backgrounds, no ornamental icons.
- **Mood:** Confident, precise, trustworthy. The product should feel like it was built by someone who cares about craft. "Seemingly simple, actually profound" (大巧若拙).
- **Reference sites:** Datadog (polished hierarchy), Weights & Biases (Source Serif Pro headlines), Grafana (data density benchmark)

## Typography
- **Display/Hero:** Satoshi (700, 900) — geometric, modern, confident. Immediately signals "this was designed." Sets us apart from the Inter/system-font crowd.
- **Body:** DM Sans (400, 500, 600) — clean, highly readable, pairs naturally with Satoshi's geometric shapes.
- **UI/Labels:** DM Sans (500, 600) — same as body for consistency.
- **Data/Tables:** Geist (400, 500, tabular-nums) — excellent numeric alignment for metrics, scores, and time values.
- **Code:** JetBrains Mono (400, 500) — industry standard for code display.
- **Loading:**
  - Satoshi: `https://api.fontshare.com/v2/css?f[]=satoshi@400,500,700,900&display=swap`
  - DM Sans: Google Fonts `family=DM+Sans:wght@400;500;600;700`
  - Geist: `https://cdn.jsdelivr.net/npm/geist@1.3.1/dist/fonts/geist-sans/style.min.css`
  - JetBrains Mono: Google Fonts `family=JetBrains+Mono:wght@400;500`
- **Scale:**
  - 3xl: 48px / 3rem (hero metrics)
  - 2xl: 36px / 2.25rem (large numbers)
  - xl: 24px / 1.5rem (section headings)
  - lg: 20px / 1.25rem (card titles)
  - base: 16px / 1rem (body text)
  - sm: 14px / 0.875rem (table cells, secondary text)
  - xs: 12px / 0.75rem (labels, captions)
  - 2xs: 11px / 0.6875rem (badges, fine print)

## Color
- **Approach:** Restrained — one primary + neutrals + semantic colors. Color is rare and meaningful.
- **Primary:** #0284C7 (sky-600) — professional, trustworthy, tech-forward. Not the AI slop purple gradient. Engineer's blue.
  - Light: #38BDF8 (sky-400)
  - Dark: #0369A1 (sky-700)
- **Neutrals:** Cool slate grays
  - Background: #FFFFFF (light) / #0F172A (dark)
  - Card: #F8FAFC (light) / #1E293B (dark)
  - Hover: #F1F5F9 (light) / #334155 (dark)
  - Border: #E2E8F0 (light) / #334155 (dark)
  - Text: #0F172A (light) / #F1F5F9 (dark)
  - Text secondary: #64748B
  - Text muted: #94A3B8
- **Semantic:**
  - Success: #16A34A (green-600)
  - Warning: #D97706 (amber-600)
  - Error: #DC2626 (red-600)
  - Info: #0284C7 (sky-600, same as primary)
- **Score colors:** green >0.8, amber 0.5-0.8, red <0.5
- **Dark mode:** Light mode is default (better for classroom demo). Dark mode supported via CSS custom properties — reduce saturation ~15%, use slate-900 backgrounds.

## Spacing
- **Base unit:** 8px
- **Density:** Comfortable — more spacious than Datadog/Grafana because our audience judges in 5 minutes, not 8 hours
- **Scale:** 2xs(2) xs(4) sm(8) md(16) lg(24) xl(32) 2xl(48) 3xl(64)

## Layout
- **Approach:** Grid-disciplined — strict columns, predictable alignment. Dashboards need order, not creativity.
- **Grid:** 12-column at desktop, 1-column at mobile
- **Max content width:** 1280px
- **Border radius:**
  - sm: 6px (inputs, badges)
  - md: 8px (cards, buttons)
  - lg: 12px (modals, panels)
  - full: 9999px (pills, score badges)

## Motion
- **Approach:** Minimal-functional — only transitions that aid comprehension
- **Easing:** enter(ease-out) exit(ease-in) move(ease-in-out)
- **Duration:** micro(50-100ms) short(150-250ms) medium(250-400ms)
- **Use cases:** progress bar fill, card hover shadow, score badge color transitions. No decorative animations.

## Decisions Log
| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-03-22 | Initial design system created | Created by /design-consultation based on competitive research (Datadog, Grafana, W&B) and "大巧若拙" design philosophy |
| 2026-03-22 | Satoshi as display font | Geometric feel signals intentional design, differentiates from Inter/system font crowd |
| 2026-03-22 | Light mode as default | Classroom demo environment — light mode is cleaner, higher contrast, more readable under fluorescent lighting |
| 2026-03-22 | Comfortable spacing (wider than industry) | Audience sees the product for 5 minutes, not 8 hours — optimize for first impression, not daily use |
