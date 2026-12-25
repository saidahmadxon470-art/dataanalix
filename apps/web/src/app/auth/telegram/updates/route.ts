import type { NextRequest } from "next/server";

import { passOn } from "@/lib/pass-on";

/**
 * Telegram brings the messages to our bot here, if the API gave it this address
 * (TELEGRAM_WEBHOOK_URL, docs/auth.md).
 */
export async function POST(request: NextRequest) {
  const proof = "x-telegram-bot-api-secret-token";
  const answer = await passOn(request, "/auth/telegram/updates", proof, 65_536);
  // Too long to be asking for a code. Without a success Telegram would bring it again and again.
  return answer.status === 413 ? new Response() : answer;
}
