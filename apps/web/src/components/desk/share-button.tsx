"use client";

import { useState } from "react";

import { buttonClass } from "@/components/button";
import { Icon } from "@/components/icons";
import { findings } from "@/lib/desk";
import type { Dashboard } from "@dataanalix/shared-types";

import type { DeskWords } from "./words";

/** The desk in a few lines, for a message to a partner or to oneself. */
export function summaryOf(desk: Dashboard, name: string, words: DeskWords): string {
  const { t } = words;
  const [main, ...rest] = desk.cards;
  const time = desk.window ?? desk.span;
  const lines = [time ? `${name}, ${words.range(time, desk.monthly)}` : name];
  if (main) lines.push(`${t(`card_${main.id}` as "card_sales")}: ${words.number(main.value)}`);
  for (const card of rest) {
    if (card.id === "profit" || card.id === "receipts") {
      lines.push(`${t(`card_${card.id}`)}: ${words.number(card.value)}`);
    }
  }
  const told = findings(desk, 4).map((insight) => `• ${words.told(insight).text}`);
  return [...lines, ...(told.length ? ["", ...told] : []), "", "DATAANALIX"].join("\n");
}

/**
 * The person chooses where it goes: the phone's own sharing sheet, or a copy to paste. Nothing is
 * sent anywhere by the site.
 */
export function ShareButton({ desk, name, words }: { desk: Dashboard; name: string; words: DeskWords }) {
  const [copied, setCopied] = useState(false);

  async function share() {
    const text = summaryOf(desk, name, words);
    if (typeof navigator.share === "function") {
      try {
        await navigator.share({ text });
        return;
      } catch (error) {
        if ((error as Error).name === "AbortError") return; // closed without choosing
      }
    }
    await navigator.clipboard?.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 6000);
  }

  return (
    <>
      <button type="button" onClick={share} className={buttonClass("secondary")}>
        <Icon name="share" className="size-5" />
        {words.t("share")}
      </button>
      <span role="status" className="self-center text-sm text-muted">
        {copied ? words.t("shared") : ""}
      </span>
    </>
  );
}
