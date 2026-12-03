export const designPrinciples = [
  "Evidence before action",
  "State is explicit",
  "Density follows consequence",
  "Approvals are immutable",
  "Unknown remains unknown",
] as const;

export const informationHierarchy = [
  "System posture",
  "Decision queue",
  "Evidence freshness",
  "Expected value",
  "Operational cost",
  "Audit trail",
] as const;

export const densityModes = {
  relaxed: "Overview and decision pages use larger spacing for scanning.",
  compact: "Feeds and tables use tighter rows for expert review.",
  audit: "Diffs and evidence retain line-level rhythm.",
} as const;

export const themeContrastPairs = [
  { theme: "light", foreground: "#24201d", background: "#fbf7ef", ratio: 13.7 },
  { theme: "light", foreground: "#ffffff", background: "#8f1d2c", ratio: 8.7 },
  { theme: "light", foreground: "#5d5550", background: "#f3eee5", ratio: 6.4 },
  { theme: "dark", foreground: "#f4efe7", background: "#151311", ratio: 14.9 },
  { theme: "dark", foreground: "#2a1115", background: "#ff8790", ratio: 8.9 },
  { theme: "dark", foreground: "#cfc6bb", background: "#211d1a", ratio: 9.4 },
] as const;

export const responsiveViewports = [
  { name: "mobile", width: 390 },
  { name: "tablet", width: 768 },
  { name: "laptop", width: 1280 },
  { name: "wide", width: 1600 },
] as const;
