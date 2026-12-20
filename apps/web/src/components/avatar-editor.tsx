"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";

import { API_ERRORS } from "@/lib/api-errors";

import { buttonClass } from "./button";

const MAX_BYTES = 1024 * 1024;
const TYPES = ["image/png", "image/jpeg", "image/webp"];

type Props = { initial: string; version: string | null };

/** The user's picture. The file goes to our own route, which adds the token on the server. */
export function AvatarEditor({ initial, version }: Props) {
  const t = useTranslations("settings");
  const errors = useTranslations("errors");
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [done, setDone] = useState<"saved" | "removed" | null>(null);

  async function send(request: () => Promise<Response>, result: "saved" | "removed") {
    setBusy(true);
    setProblem(null);
    setDone(null);
    try {
      const response = await request();
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        setProblem(errors(API_ERRORS[String(body?.code)] ?? "generic"));
        return;
      }
      setDone(result);
      router.refresh();
    } catch {
      setProblem(errors("unavailable"));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  function choose(file: File | undefined) {
    if (!file) return;
    // Checked here for a quick answer; the server checks again and is the one that decides.
    if (!TYPES.includes(file.type)) return setProblem(errors("avatarType"));
    if (file.size > MAX_BYTES) return setProblem(errors("avatarTooLarge"));
    void send(
      () => fetch("/api/avatar", { method: "PUT", body: file, headers: { "Content-Type": file.type } }),
      "saved",
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-4">
      {version ? (
        // eslint-disable-next-line @next/next/no-img-element -- a private, per-user image from our own route
        <img
          src={`/api/avatar?v=${encodeURIComponent(version)}`}
          alt={t("avatarAlt")}
          width={72}
          height={72}
          className="size-18 rounded-full border border-line object-cover"
        />
      ) : (
        <span
          aria-hidden
          className="flex size-18 items-center justify-center rounded-full bg-brand-600 text-2xl font-semibold text-white"
        >
          {initial}
        </span>
      )}
      <div className="flex min-w-0 flex-col gap-2">
        <div className="flex flex-wrap gap-2">
          <input
            ref={input}
            id="avatar-file"
            type="file"
            accept={TYPES.join(",")}
            className="sr-only"
            onChange={(event) => choose(event.target.files?.[0])}
          />
          <label
            htmlFor="avatar-file"
            className={`${buttonClass("secondary")} ${busy ? "pointer-events-none opacity-55" : ""}`}
          >
            {version ? t("avatarReplace") : t("avatarUpload")}
          </label>
          {version && (
            <button
              type="button"
              disabled={busy}
              className={buttonClass("ghost")}
              onClick={() => send(() => fetch("/api/avatar", { method: "DELETE" }), "removed")}
            >
              {t("avatarRemove")}
            </button>
          )}
        </div>
        <p className="text-xs text-muted">{t("avatarHint")}</p>
        {problem && (
          <p role="alert" className="text-sm text-red-700">
            {problem}
          </p>
        )}
        {done && (
          <p role="status" className="text-sm text-brand-700">
            {t(done === "saved" ? "avatarSaved" : "avatarRemoved")}
          </p>
        )}
      </div>
    </div>
  );
}
