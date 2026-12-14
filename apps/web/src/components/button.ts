/** One look for every button and button-like link. */
const BASE =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold " +
  "transition-colors disabled:cursor-not-allowed disabled:opacity-55";

const VARIANTS = {
  primary: "bg-brand-600 text-white enabled:hover:bg-brand-700 [a&]:hover:bg-brand-700",
  secondary: "border border-line bg-surface text-ink enabled:hover:bg-canvas [a&]:hover:bg-canvas",
  danger: "bg-red-700 text-white enabled:hover:bg-red-800",
  ghost: "text-muted enabled:hover:bg-canvas enabled:hover:text-ink",
};

export const buttonClass = (variant: keyof typeof VARIANTS = "primary", extra = "") =>
  `${BASE} ${VARIANTS[variant]} ${extra}`.trim();
