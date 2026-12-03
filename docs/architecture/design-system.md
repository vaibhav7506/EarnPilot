# Phase 4 design system

EarnPilot uses a restrained editorial operations language: warm off-white and graphite
foundations, deep-crimson decision accents, subtle neutral borders, and typography-led
hierarchy. The interface is intentionally serious: it treats evidence, confidence, stale
state, and unknown values as first-class product content.

## Principles

1. Evidence before action.
2. State is explicit.
3. Density follows consequence.
4. Approvals are immutable.
5. Unknown remains unknown.

## Information hierarchy

1. System posture.
2. Decision queue.
3. Evidence freshness.
4. Expected value.
5. Operational cost.
6. Audit trail.

## Token model

Tokens are semantic rather than decorative: canvas, surface, raised, text, muted,
border, accent, success, warning, danger, spacing, radius, row density, motion and
shadow. Light and dark themes are independently chosen in `apps/web/app/globals.css`
rather than mechanically inverted.

The filesystem artifact adapter remains development-only. Phase 4 does not connect real
opportunity data, GitHub writes, R2, Fly, or production execution.
