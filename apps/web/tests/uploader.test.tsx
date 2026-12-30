import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, expect, it, vi } from "vitest";

import { Uploader } from "@/components/uploader";

import en from "../messages/en.json";

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/lib/send-file", () => ({
  sendFile: vi.fn().mockResolvedValue({ dataset: { id: "d1", name: "sales" } }),
}));

afterEach(cleanup);

it("closes the window it stands in once the file opens, and is ready for the next one", async () => {
  const close = vi.fn();
  HTMLDialogElement.prototype.close = close; // jsdom has none
  render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="Asia/Tashkent">
      <dialog open>
        <Uploader projects={[]} maxBytes={1_000_000} />
      </dialog>
    </NextIntlClientProvider>,
  );

  const file = new File(["a\n1\n"], "sales.csv", { type: "text/csv" });
  fireEvent.change(screen.getByLabelText(en.upload.choose, { selector: "input" }), {
    target: { files: [file] },
  });

  await waitFor(() => expect(close).toHaveBeenCalled());
  expect(router.push).toHaveBeenCalledWith("/dashboard?file=d1");
  expect(screen.getByText(en.upload.drop)).toBeTruthy();
});
