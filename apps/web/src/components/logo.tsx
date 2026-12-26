/** The mark: three rising measurements, and one leaf of the atlas that the site is seen through. */
export function LogoMark({ className = "size-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <rect width="32" height="32" rx="9.5" fill="#0a6e72" />
      <path
        d="M16 3.5c6 5.5 6 19.5 0 25-6-5.5-6-19.5 0-25z"
        fill="#ffffff"
        opacity=".16"
      />
      <path d="M9 22.5v-5M16 22.5v-10M23 22.5v-14" stroke="#fff" strokeWidth="3.4" strokeLinecap="round" />
    </svg>
  );
}

export function Logo({ tagline }: { tagline?: string }) {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark />
      <span className="flex flex-col leading-tight">
        <span className="font-bold tracking-tight">DATAANALIX</span>
        {tagline && <span className="text-xs text-muted">{tagline}</span>}
      </span>
    </span>
  );
}
