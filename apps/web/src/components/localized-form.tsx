"use client";

import { useTranslations } from "next-intl";
import type { ComponentProps, FormEvent } from "react";

type Control = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

/**
 * A form whose browser validation messages ("fill in this field") are in the interface's
 * language; by default the browser would use its own.
 */
export function LocalizedForm(props: ComponentProps<"form">) {
  const t = useTranslations("validation");

  function explain(event: FormEvent) {
    const control = event.target as Control;
    control.setCustomValidity("");
    const { validity } = control;
    if (validity.valid) return;
    control.setCustomValidity(
      validity.valueMissing
        ? t(control instanceof HTMLSelectElement ? "select" : "required")
        : validity.typeMismatch && control.type === "email"
          ? t("email")
          : validity.tooShort
            ? t("tooShort", { min: (control as HTMLInputElement).minLength })
            : t("invalid"),
    );
  }

  const clear = (event: FormEvent) => (event.target as Control).setCustomValidity?.("");

  return <form {...props} onInvalidCapture={explain} onInputCapture={clear} />;
}
