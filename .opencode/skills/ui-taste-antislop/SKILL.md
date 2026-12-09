---
name: ui-taste-antislop
description: Use when building, redesigning, implementing, or reviewing any web UI in this project. Combines ui-taste (design direction and workflow) with antislop (hard filter and Delivery Gate). Requires DESIGN.md for ship-ready UI and verifies accessibility, responsive layout, and visual evidence.
license: MIT
metadata:
  version: "1.0"
  project: asah-capstone
  combines: ui-taste, antislop
---

# UI Taste + Anti-Slop

This is the project-level orchestrator for UI work. It does not replace
`ui-taste` or `antislop`; it defines the order, the quality gate, and the
hand-off between them.

## When to use

Use this skill for:
- new pages, screens, dashboards, forms, and components
- redesigns and visual polish
- UI implementation from a screenshot or mockup
- final visual review before shipping
- responsive and accessibility checks on a UI change

## Dependencies

Required:
- `ui-taste` — design direction, hierarchy, layout, polish, visual review.
- `antislop` — core filter and mandatory Delivery Gate.

Load on demand:
- `antislop-ui` — layout, color, components, motion, performance.
- `antislop-human` — contrast, keyboard, focus, states, affordances.
- `antislop-layoutmobile` — reflow, breakpoints, overflow, tap targets.
- `antislop-copywriting` — headlines, CTAs, tone, fake statistics.
- `antislop-code` — comment hygiene.

If `ui-taste` or `antislop` is missing, stop and run
`docs/IMPLEMENTATION-PLAN-SKILLS.md` before continuing.

## Workflow

1. **Direction first.** Read `DESIGN.md` at the project root. If it is
   missing or has placeholders, draft it from the brief, show it to the user,
   and get approval before building.
2. **Load `ui-taste`.** Use its workflow to choose layout, hierarchy,
   typography, spacing, and the final visual review.
3. **Load `antislop` + the relevant skills.** Always load `antislop` and
   `antislop-ui` for visual work. Load `antislop-human` for any interactive
   UI, `antislop-layoutmobile` for responsive work, `antislop-copywriting`
   for UI copy, and `antislop-code` when comments change.
4. **Build.** Reuse existing components and tokens. Match the direction in
   `DESIGN.md`; do not invent a second visual language.
5. **Run the anti-slop Delivery Gate.** Produce the mandatory PASS/FAIL
   report. If it fails, fix the findings and rerun. Do not claim the work is
   done while the gate fails.
6. **Run the `ui-taste` final review.** Check desktop and mobile, inspect
   loading/error/empty states, and capture visual evidence when a browser or
   screenshot tool is available.
7. **Report.** Summarize what changed, the gate result, the visual evidence,
   and any remaining risks.

## Precedence

| Need | Source of truth |
| --- | --- |
| Visual direction and design workflow | `ui-taste` |
| Hard filter and Delivery Gate | `antislop` |
| Tailwind v4 tokens and implementation details | `ui-craft` (optional, if installed) |
| Data science workflows | `data-scientist`, `autonomous-clustering` |

If `ui-taste` direction and `antislop` rules conflict, the `antislop` Hard
Gate rules win. Direction stays; slop does not.

## Required `DESIGN.md` sections

- Product, audience, and the one job of the screen.
- Visual direction in three adjectives, with what each means in practice.
- Color tokens: background, surface, text, muted text, accent, danger,
  success, focus ring.
- Typography: families, scale, weights, line heights, usage.
- Layout: grid, spacing scale, breakpoints, max widths.
- Components and states: default, hover, focus, active, disabled, loading,
  empty, error.
- Motion: what moves, why, and the reduced-motion fallback.
- Accessibility: contrast targets, keyboard path, focus order, labels.
- Anti-slop constraints: patterns that are explicitly banned in this project.

## Verification

- [ ] `DESIGN.md` exists and has no placeholders.
- [ ] `ui-taste` and `antislop` were actually loaded.
- [ ] Anti-slop Delivery Gate ran and passed.
- [ ] Desktop and mobile layouts were checked.
- [ ] Keyboard focus is visible and the tab order is sensible.
- [ ] Loading, empty, and error states exist.
- [ ] No invented statistics, testimonials, or fake product data.
- [ ] `LICENSE` and `NOTICE` files from `ui-taste` were not removed.

## Do not

- Do not use generic gradient heroes, rounded-card grids, fake terminals,
  invented metrics, or "unlock the power" copy.
- Do not claim accessibility without checking contrast, focus, and keyboard use.
- Do not treat a passing build as a passing UI review.
- Do not let `ui-craft` or any other skill override the anti-slop gate.
- Do not modify the third-party skill folders; update them through their own
  installers.
