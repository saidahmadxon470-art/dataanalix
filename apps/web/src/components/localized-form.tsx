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
    const choice = control instanceof HTMLSelectElement || control.type === "radio";
    control.setCustomValidity(
      validity.valueMissing ? t(choice ? "select" : "required") : t("invalid"),
    );
  }

  /** On every control: one pick in a group answers for all its buttons, and each has a message. */
  function clear(event: FormEvent<HTMLFormElement>) {
    for (const control of event.currentTarget.elements) {
      (control as Control).setCustomValidity?.("");
    }
  }

  return <form {...props} onInvalidCapture={explain} onInputCapture={clear} />;
}
