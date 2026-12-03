# Phase 15 product-quality audit

## Route and rendering review

Public `/` and `/demo` are static server-rendered pages. Authenticated opportunity, finance and
learning pages remain dynamic server routes. The finance workspace was moved back to a server
component; only the print button is a client component. No route uses remote images or web fonts,
which removes image-dimension and font-swap layout-shift sources. Stable scrollbar space is
reserved.

The public, demo, authenticated overview/feed/detail/settings, finance and learning states have
semantic snapshots. Automated WCAG A/AA checks cover the major public, demo, opportunity, finance
and learning states. Focus is visible, skip links are first, status is not communicated by color
alone and reduced-motion preferences suppress transitions/animations.

CSS checkpoints cover:

| View | Width | Behavior |
|---|---:|---|
| Mobile | 390 px | Single column, scrollable horizontal navigation, compact padding |
| Tablet | 768 px | Single-column content/status, collapsed multi-column panels |
| Laptop | 1440 px | Full shell and contextual status rail |
| Wide | 1920 px | Bounded reading width and dense tables without oversized copy |

## Performance budget

`scripts/check_web_budgets.mjs` reads the production Next app manifest and fails when:

- a route exceeds 160 KiB gzip transfer size;
- an individual JavaScript asset exceeds 90 KiB gzip;
- an individual CSS asset exceeds 45 KiB gzip;
- any individual raw asset exceeds 250 KiB.

The Phase 15 build measured 102–106 KiB Next first-load JavaScript. The manifest check measured the
largest route at 104.0 KiB gzip across 29 unique assets.

## Unevaluated browser measurements

Chrome DevTools MCP was unavailable, so LCP, INP, CLS, FCP, TBT, Speed Index, network waterfall and
runtime accessibility-tree measurements were not fabricated. Add:

```json
"chrome-devtools": {
  "type": "local",
  "command": ["npx", "-y", "chrome-devtools-mcp@latest"]
}
```

Then capture cold-load traces at the four responsive widths against a production build before
claiming the live performance portion of the exit gate.

