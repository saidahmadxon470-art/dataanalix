"use client";

import { useRouter } from "next/navigation";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { useEffect, useRef, useState, type DragEvent } from "react";

import type { ErrorKey } from "@/lib/api-errors";
import { fileSize } from "@/lib/format";
import { sendFile } from "@/lib/send-file";
import { EXTENSIONS, fileProblem, largest } from "@/lib/upload";

import { buttonClass, fieldClass } from "./button";
import { Icon } from "./icons";

type Phase =
  | { name: "idle" }
  | { name: "sending"; percent: number; file: string }
  | { name: "done"; id: string; dataset: string };

type Props = {
  /** Asked about only when there is a real choice; without any, a folder is made by itself. */
  projects: { id: string; name: string }[];
  maxBytes: number;
  /** The first screen of a new user: larger, and with the sample shop. */
  welcome?: boolean;
  /** Where to go with the file that was read. */
  open?: "home" | "file";
};

/** One step: the file that was dropped or chosen is sent at once, and opened when it is read. */
export function Uploader({ projects, maxBytes, welcome = false, open = "home" }: Props) {
  const t = useTranslations("upload");
  const errors = useTranslations("errors");
  const format = useFormatter();
  const locale = useLocale();
  const router = useRouter();
  const [projectId, setProjectId] = useState(projects[0]?.id ?? "new");
  const [phase, setPhase] = useState<Phase>({ name: "idle" });
  const [problem, setProblem] = useState<ErrorKey | "oneFile" | "cancelled" | null>(null);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const upload = useRef<AbortController | null>(null);

  // Leaving the page stops an upload that is still being sent.
  useEffect(() => () => upload.current?.abort(), []);

  const busy = phase.name !== "idle";

  async function send(file: File) {
    const stop = new AbortController();
    upload.current = stop;
    setProblem(null);
    setPhase({ name: "sending", percent: 0, file: file.name });
    const sent = (percent: number) => setPhase({ name: "sending", percent, file: file.name });
    const outcome = await sendFile(file, projectId, stop.signal, sent, maxBytes);
    if (input.current) input.current.value = "";
    if ("problem" in outcome) {
      setPhase({ name: "idle" });
      setProblem(outcome.problem);
      return;
    }
    const { id, name } = outcome.dataset;
    setPhase({ name: "done", id, dataset: name });
    router.push(open === "home" ? `/dashboard?file=${id}` : `/datasets/${id}`);
    router.refresh();
    // The file can open on the very page this window stands on, which would leave it open.
    const dialog = input.current?.closest("dialog");
    if (dialog) {
      dialog.close();
      setPhase({ name: "idle" });
    }
  }

  function choose(files: FileList | null) {
    if (busy || !files?.length) return;
    const reason = files.length > 1 ? "oneFile" : fileProblem(files[0], maxBytes);
    setProblem(reason);
    if (!reason) void send(files[0]);
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    choose(event.dataTransfer.files);
  }

  async function sample() {
    setProblem(null);
    const response = await fetch(`/sample-${locale}.csv`).catch(() => null);
    if (!response?.ok) return setProblem("unavailable");
    void send(new File([await response.blob()], `${t("sampleName")}.csv`, { type: "text/csv" }));
  }

  const message =
    problem === "oneFile" || problem === "cancelled"
      ? t(problem)
      : problem && errors(problem, { max: fileSize(format, maxBytes, locale) });

  return (
    <div className="flex flex-col gap-4">
      <div
        data-testid="dropzone"
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(!busy);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
        className={`flex flex-col items-center gap-4 rounded-card border-2 border-dashed px-5 text-center transition-colors ${
          welcome ? "py-12 sm:py-16" : "py-7"
        } ${dragging ? "border-brand-600 bg-brand-50" : "border-field/50"}`}
      >
        {phase.name === "idle" ? (
          <>
            <span
              className={`flex items-center justify-center rounded-full bg-brand-50 text-brand-700 ${
                welcome ? "size-20" : "size-12"
              }`}
            >
              <Icon name="upload" className={welcome ? "size-9" : "size-6"} />
            </span>
            <div>
              <p className={welcome ? "text-lg font-semibold" : "font-semibold"}>{t("drop")}</p>
              <p className="text-sm text-muted">{t("hint", {
                  size: fileSize(format, maxBytes, locale),
                  csv: fileSize(format, largest("a.csv", maxBytes), locale),
                })}</p>
            </div>
            <div className="flex flex-wrap justify-center gap-2">
              <button
                type="button"
                onClick={() => input.current?.click()}
                className={buttonClass("primary", welcome ? "!min-h-12 !px-7 !text-base" : "")}
              >
                {t("choose")}
              </button>
              {welcome && (
                <button
                  type="button"
                  onClick={sample}
                  className={buttonClass("secondary", "!min-h-12 !px-6 !text-base")}
                >
                  {t("sample")}
                </button>
              )}
            </div>
            {welcome && <p className="text-sm text-muted">{t("sampleNote")}</p>}
          </>
        ) : (
          <div className="flex w-full max-w-md flex-col gap-3" role="status">
            <p className="truncate font-semibold">
              {phase.name === "sending" ? phase.file : phase.dataset}
            </p>
            <progress
              max={1}
              value={phase.name === "sending" && phase.percent < 1 ? phase.percent : undefined}
              aria-label={t("progress")}
              className="h-2 w-full accent-brand-600"
            />
            <p className="text-sm text-muted">
              {phase.name === "done"
                ? t("done", { name: phase.dataset })
                : phase.percent < 1
                  ? t("sending", { percent: format.number(phase.percent, { style: "percent", maximumFractionDigits: 0 }) })
                  : t("checking")}
            </p>
            {/* Once everything has arrived the server finishes; there is nothing to stop. */}
            {phase.name === "sending" && phase.percent < 1 && (
              <div>
                <button
                  type="button"
                  onClick={() => upload.current?.abort()}
                  className={buttonClass("secondary")}
                >
                  {t("cancel")}
                </button>
              </div>
            )}
          </div>
        )}
        <input
          ref={input}
          type="file"
          accept={EXTENSIONS.map((e) => `.${e}`).join(",")}
          onChange={(event) => choose(event.target.files)}
          aria-label={t("choose")}
          className="hidden"
        />
      </div>

      {projects.length > 1 && (
        <label className="flex flex-wrap items-center gap-2 text-sm text-muted">
          {t("project")}
          <select
            value={projectId}
            disabled={busy}
            onChange={(event) => setProjectId(event.target.value)}
            className={`${fieldClass} !w-auto max-w-full`}
          >
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
        </label>
      )}

      {message && (
        <p role="alert" className="flex items-center gap-2 text-sm font-medium text-red-700">
          <Icon name="alert" className="size-5" />
          {message}
        </p>
      )}
    </div>
  );
}
