"use client"; // error boundaries must be Client Components

import { buttonClass } from "@/components/button";
import { ErrorState } from "@/components/states";

/** Unexpected failures only. Expected API failures are shown by each page. */
export default function AppError({ retry }: { error: unknown; retry: () => void }) {
  return (
    <ErrorState
      message="Xatolik yuz berdi. / Something went wrong."
      action={
        <button type="button" className={buttonClass("secondary")} onClick={() => retry()}>
          Qayta urinish / Try again
        </button>
      }
    />
  );
}
