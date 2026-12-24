import type { TelegramStart } from "@dataanalix/shared-types";

/** Dark on white in both themes, with a margin: without them cameras do not find the code. */
export function QrCode({ qr, label }: { qr: TelegramStart["qr"]; label: string }) {
  const side = qr.size + 8;
  return (
    <svg
      viewBox={`-4 -4 ${side} ${side}`}
      role="img"
      aria-label={label}
      shapeRendering="crispEdges"
      className="size-36 shrink-0 rounded-lg"
    >
      <rect x="-4" y="-4" width={side} height={side} fill="#ffffff" />
      <path d={qr.path} fill="#000000" />
    </svg>
  );
}
