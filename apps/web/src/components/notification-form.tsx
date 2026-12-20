"use client";

import { useTranslations } from "next-intl";
import { useActionState } from "react";

import { updateNotifications } from "@/actions/account";

import { buttonClass } from "./button";
import { LocalizedForm } from "./localized-form";

type Props = { product: boolean; usage: boolean };

function Choice(props: {
  name?: string;
  label: string;
  hint: string;
  checked?: boolean;
  disabled?: boolean;
}) {
  return (
    <label className="flex items-start gap-3 text-sm">
      <input
        type="checkbox"
        name={props.name}
        defaultChecked={props.checked}
        disabled={props.disabled}
        className="mt-1 size-4 accent-brand-600"
      />
      <span className="flex flex-col">
        <span className="font-medium">{props.label}</span>
        <span className="text-muted">{props.hint}</span>
      </span>
    </label>
  );
}

/** What the user wants once a channel exists. Nothing is sent today; the form says so. */
export function NotificationForm({ product, usage }: Props) {
  const t = useTranslations("settings");
  const messages = useTranslations("messages");
  const errors = useTranslations("errors");
  const [state, submit, pending] = useActionState(updateNotifications, {});

  return (
    <LocalizedForm action={submit} className="flex flex-col gap-4">
      <p
        className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900"
        data-testid="no-delivery"
      >
        {t("notifyNotice")}
      </p>
      <Choice label={t("notifySecurity")} hint={t("notifySecurityHint")} checked disabled />
      <Choice
        name="notifyUsage"
        label={t("notifyUsage")}
        hint={t("notifyUsageHint")}
        checked={usage}
      />
      <Choice
        name="notifyProduct"
        label={t("notifyProduct")}
        hint={t("notifyProductHint")}
        checked={product}
      />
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
      <button type="submit" disabled={pending} className={`${buttonClass()} self-start`}>
        {t("save")}
      </button>
    </LocalizedForm>
  );
}
