/** One look for every button and button-like link. Wide enough for a thumb. */
const BASE =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 py-2 text-sm font-semibold " +
  "transition-[background-color,scale] active:scale-[0.97] motion-reduce:transition-none " +
  "disabled:cursor-not-allowed disabled:opacity-55";

const VARIANTS = {
  primary: "bg-brand-600 text-white enabled:hover:bg-brand-700 [a&]:hover:bg-brand-700",
  secondary:
    "border border-line bg-surface text-ink enabled:hover:bg-solid [a&]:hover:bg-solid",
  danger: "bg-red-700 text-white enabled:hover:bg-red-800",
  ghost: "text-muted enabled:hover:bg-surface enabled:hover:text-ink",
};

export const buttonClass = (variant: keyof typeof VARIANTS = "primary", extra = "") =>
  `${BASE} ${VARIANTS[variant]} ${extra}`.trim();

/** One look for every field that is filled in. */
export const fieldClass =
  "w-full min-h-11 rounded-lg border border-field bg-solid px-3 py-2 text-base font-normal text-ink " +
  "focus:border-brand-600 focus:outline-2 focus:outline-brand-600/40";
