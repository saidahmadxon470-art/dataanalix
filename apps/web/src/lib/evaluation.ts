export const SUITES = [
  "analysis",
  "planner",
  "knowledge",
  "verification",
  "explanation",
  "safety",
] as const;
export const BREAKDOWNS = ["suite", "category", "language"] as const;
export const METRICS = [
  "intent_accuracy",
  "planner_validity",
  "numerical_correctness",
  "verification_correctness",
  "explanation_guards",
  "explanation_quality",
  "retrieval_recall",
  "retrieval_precision",
  "retrieval_top1",
  "safety_pass_rate",
  "overall_cases",
] as const;

export const isMetric = (name: string): name is (typeof METRICS)[number] =>
  (METRICS as readonly string[]).includes(name);

export const percent = (value: number) => `${Math.round(value * 1000) / 10}%`;

/** The metrics in reading order: stored JSON does not keep the order of its keys. */
export const ordered = <T>(metrics: Record<string, T>): [string, T][] => {
  const at = (name: string) => (isMetric(name) ? METRICS.indexOf(name) : METRICS.length);
  return Object.entries(metrics).sort(([a], [b]) => at(a) - at(b));
};
