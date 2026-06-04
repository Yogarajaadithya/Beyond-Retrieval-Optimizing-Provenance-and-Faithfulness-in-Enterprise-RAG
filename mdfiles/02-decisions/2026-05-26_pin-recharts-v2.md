---
name: 2026-05-26-pin-recharts-v2
description: Pinned recharts to ^2 (2.15.4) instead of the latest ^3 (3.8.1) due to a Vite 8 + es-toolkit interop bug that broke the React app at runtime. Recharts 3.x depends on es-toolkit/compat which Vite 8's optimizer wraps incorrectly (`require_isUnsafeProperty is not a function`). Recharts 2.x uses lodash, which Vite handles cleanly. The Radar/Bar APIs we use are identical between 2.x and 3.x.
metadata:
  type: decision
---

# Decision: Pin Recharts to v2.x (not v3.x)

**Tags**: #decision #dependency-pin #frontend-tooling #vite-interop

## Status

✅ **Decided 2026-05-26.** `frontend/package.json` now resolves `recharts` to `2.15.4`. The Compare tab metrics visualization renders correctly with this version.

## Date

2026-05-26

## Context

A new metrics radar + flanking bar charts were added to the Compare tab visualization (mentioned only in passing per scope of today's documentation — UI redesign is intentionally not detailed here). The implementation used `recharts` as the chart library, installed via:

```
npm install recharts
```

…which fetched `recharts@^3` (3.8.1 at the time). On first browser load with the new components in place, the React app rendered **blank** — root `<div id="root">` never received any children.

Vite dev server logs showed a repeating runtime error:

```
[Unhandled error] TypeError: require_isUnsafeProperty is not a function
  > node_modules/es-toolkit/dist/compat/object/get.js:1:6
  > node_modules/.vite/deps/chunk-XXX.js
  > node_modules/es-toolkit/compat/get.js:1:7
  > node_modules/.vite/deps/recharts.js
```

Hard refreshes, `vite --force` rebuilds, and full `rm -rf node_modules/.vite` cache wipes all reproduced the same error. Not a stale-cache issue — a real interop bug.

## Root cause

`recharts@^3` depends on `es-toolkit/compat`, a CommonJS-style compatibility layer that mimics the lodash API surface. Vite 8's dependency optimizer pre-bundles CJS modules into ESM-compatible wrappers for browser use. For `es-toolkit/compat`, the wrapper generation drops one of the cross-chunk helper exports (`require_isUnsafeProperty`) — the generated chunk references it but never exports it, so the call site throws `TypeError: ... is not a function` at runtime.

This is a known incompatibility class — Vite 8's optimizer changed how it handles certain CJS compat layers, and es-toolkit's `compat` exports happen to trip it. Fixing it upstream means either Vite tightens the wrapper generation or recharts moves off es-toolkit (or es-toolkit fixes its module shape).

## Decision

**Downgrade `recharts` to the latest 2.x release (`2.15.4`).** Recharts 2.x predates the rewrite to es-toolkit and uses `lodash` instead. Vite's optimizer has handled lodash cleanly for years — no interop issue.

```bash
npm install recharts@^2
# resolved: recharts 2.15.4
# es-toolkit no longer present in node_modules
```

After downgrading + wiping `node_modules/.vite/`, the app renders correctly. No code changes needed in [frontend/src/components/MetricsRadar.tsx](../../frontend/src/components/MetricsRadar.tsx) — the `<RadarChart>` / `<Radar>` / `<PolarGrid>` / `<PolarAngleAxis>` / `<PolarRadiusAxis>` / `<BarChart>` / `<Bar>` / `<XAxis>` / `<YAxis>` / `<ResponsiveContainer>` / `<Tooltip>` / `<Legend>` APIs are identical between 2.x and 3.x for everything we use.

## Alternatives considered (and rejected)

1. **Add `optimizeDeps.exclude: ['recharts']` in vite.config.ts.** Untested — would make recharts load on-demand rather than via the optimizer. Risk: slow first-load + unknown how es-toolkit gets resolved without optimization. More risk than a clean version pin.

2. **Switch to `@nivo/radar` or build the radar directly in d3.** Both viable but heavier changes. Nivo has its own config-object idiom (less idiomatic React). D3 from scratch is ~200 lines for what recharts gives us in ~20.

3. **Switch to Chart.js + react-chartjs-2.** Mature, no es-toolkit, but config-driven API doesn't match the project's declarative React JSX style.

4. **Hold for upstream fix.** Indeterminate timeline; the project is in active demo prep.

The version pin is the smallest, lowest-risk change that makes the metrics visualization work today.

## Consequences

- `recharts@^2` will be retained in `package.json` until either the Vite/es-toolkit interop is fixed *or* recharts 3.x removes the es-toolkit dependency
- New chart types we might add later (e.g. heatmap, treemap, sunburst) must be checked against the recharts 2.x feature set — 2.x is feature-frozen, only receiving bug fixes
- If/when recharts 3.x becomes viable, the upgrade should be straightforward (no API changes for what we use)

## Revisit when

- Vite 9 releases (likely tightens the dep optimizer)
- Recharts 3.x switches off es-toolkit, or es-toolkit fixes the `compat` export shape
- A chart type only available in recharts 3.x becomes worth the migration

Until then, **stay on `^2`**.

## Related

- [frontend/src/components/MetricsRadar.tsx](../../frontend/src/components/MetricsRadar.tsx) — the only consumer of recharts in the project
- [frontend/package.json](../../frontend/package.json) — version pin lives here
