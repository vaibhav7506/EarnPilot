# Phase 15 bounded learning loop

Historical scoring runs retain their rubric version and immutable input, prompt and output hashes.
Learning reads predictions, human time, outcomes, payouts and costs; it never rewrites them.

A proposal changes no dimension by more than two points, preserves a total weight of 100, declares
sample size, uncertainty and overfitting risk, and labels its same-sample simulation as not being a
holdout test. There is no API or interface action that applies proposed weights. Any experiment
requires a separately reviewed rubric version and rollback to `phase7-v1`.

```mermaid
flowchart LR
    A["Immutable score and evidence"] --> D["Deterministic cohort comparison"]
    B["Recorded outcomes and payout"] --> D
    C["Human time and cost logs"] --> D
    D --> E["Monthly rule evaluation"]
    D --> F["Bounded weight proposal"]
    E --> G["Continue / narrow / pause / pivot / stop"]
    F --> H["Human review required"]
    H -. "No automatic apply path" .-> I["Future versioned rubric"]
```

Comparisons cover platform, organization, repository, technology, task type, score band and
competition level. Missing effort, payout, FX conversion or outcome remains `null`/`Unknown`.
Model-cost share remains unknown until a planning USD/INR rate is configured; that rate is not an
accounting exchange rate.

Decision rules conservatively prefer collecting more data, stopping, changing source, narrowing
scope, adjusting scoring or focusing technology before recommending `CONTINUE`.
`PIVOT TO OPEN-SOURCE REPUTATION COPILOT` remains allowed for a future explicitly configured rule;
Phase 15 does not invent evidence to select it.

