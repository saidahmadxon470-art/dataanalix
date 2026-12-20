"use client";

import { useTranslations } from "next-intl";
import { useActionState } from "react";

import { signOutOtherDevices } from "@/actions/account";

import { buttonClass } from "./button";

export function SignOutOthers() {
  const t = useTranslations("settings");
  const messages = useTranslations("messages");
  const errors = useTranslations("errors");
  const [state, submit, pending] = useActionState(signOutOtherDevices, {});
  return (
    <form action={submit} className="flex flex-col gap-2">
      <button type="submit" disabled={pending} className={`${buttonClass("secondary")} self-start`}>
        {t("signOutOthers")}
      </button>
      {state.error && (
        <p role="alert" className="text-sm text-red-700">
          {errors(state.error)}
        </p>
      )}
      {state.message && (
        <p role="status" className="text-sm text-brand-700">
          {messages(state.message)}
        </p>
      )}
    </form>
  );
}
