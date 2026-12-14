/** The mark: three rising measurements and the point they start from. */
export function LogoMark({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="#0b1220" stroke="#2b3650" />
      <path d="M8 23v-6M16 23v-11M24 23V8" stroke="#5eead4" strokeWidth="3.5" strokeLinecap="round" />
      <circle cx="9" cy="10" r="2.25" fill="#fff" />
    </svg>
  );
}

export function Logo({ tagline }: { tagline?: string }) {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark />
      <span className="flex flex-col leading-tight">
        <span className="text-sm font-bold tracking-[0.14em]">DATAANALIX</span>
        {tagline && <span className="text-xs opacity-70">{tagline}</span>}
      </span>
    </span>
  );
}
