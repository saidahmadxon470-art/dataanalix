export const CATEGORIES = ["statistics", "python", "sql", "visualization", "business"] as const;
export const DIFFICULTIES = ["beginner", "intermediate", "advanced"] as const;
export const LANGUAGES = ["en", "uz", "ru"] as const;
export const STATUSES = ["draft", "pending_review", "approved", "rejected", "archived"] as const;
export const KINDS = ["official_docs", "educational", "internal", "manual"] as const;

export const STATUS_TONE = {
  draft: "neutral",
  pending_review: "wait",
  approved: "good",
  rejected: "bad",
  archived: "neutral",
} as const;
