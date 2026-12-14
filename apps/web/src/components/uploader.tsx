"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useRef, useState, type DragEvent } from "react";

import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import { fileSize } from "@/lib/format";
import { EXTENSIONS, fileFormat, fileProblem } from "@/lib/upload";

import { buttonClass } from "./button";
import { Card } from "./card";
import { Icon } from "./icons";

type Phase =
  | { name: "idle" }
  | { name: "sending"; percent: number }
  | { name: "done"; id: string; dataset: string };

type Props = {
  projects: { id: string; name: string }[];
  maxBytes: number;
};

export function Uploader({ projects, maxBytes }: Props) {
  const t = useTranslations("upload");
  const errors = useTranslations("errors");
  const format = useFormatter();
  const router = useRouter();
  const [projectId, setProjectId] = useState(projects[0]?.id ?? "");
  const [file, setFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<Phase>({ name: "idle" });
  const [problem, setProblem] = useState<ErrorKey | "oneFile" | "cancelled" | null>(null);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const request = useRef<XMLHttpRequest | null>(null);

  // Leaving the page stops an upload that is still being sent.
  useEffect(() => () => request.current?.abort(), []);

  const size = (bytes: number) => fileSize(format, bytes);
  const sending = phase.name === "sending";

  function choose(files: FileList | null) {
    if (sending || !files?.length) return;
    const chosen = files[0];
    const reason = files.length > 1 ? "oneFile" : fileProblem(chosen, maxBytes);
    setPhase({ name: "idle" });
    setProblem(reason);
    setFile(reason ? null : chosen);
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    choose(event.dataTransfer.files);
  }

  function clear() {
    setFile(null);
    setProblem(null);
    setPhase({ name: "idle" });
    if (input.current) input.current.value = "";
  }

  // XMLHttpRequest, because fetch cannot report how much has been sent.
  function send() {
    if (!file || !projectId) return;
    const xhr = new XMLHttpRequest();
    request.current = xhr;
    xhr.open("POST", `/api/uploads/${projectId}`);
    xhr.setRequestHeader("X-File-Name", encodeURIComponent(file.name));
    xhr.setRequestHeader("Content-Type", file.type || "application/octet-stream");
    xhr.responseType = "json";
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        setPhase({ name: "sending", percent: event.loaded / event.total });
      }
    };
    xhr.onload = () => {
      if (xhr.status === 201) {
        setPhase({ name: "done", id: xhr.response.id, dataset: xhr.response.name });
        setFile(null);
        if (input.current) input.current.value = "";
        router.refresh();
      } else {
        setPhase({ name: "idle" });
        setProblem(apiErrorKey(String(xhr.response?.error?.code ?? "")));
      }
    };
    xhr.onerror = () => {
      setPhase({ name: "idle" });
      setProblem("unavailable");
    };
    xhr.onabort = () => {
      setPhase({ name: "idle" });
      setProblem("cancelled");
    };
    setProblem(null);
    setPhase({ name: "sending", percent: 0 });
    xhr.send(file);
  }

  const message =
    problem === "oneFile" || problem === "cancelled"
      ? t(problem)
      : problem && errors(problem, { max: size(maxBytes) });

  return (
    <Card className="flex flex-col gap-4">
      {projects.length > 1 && (
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          {t("project")}
          <select
            value={projectId}
            disabled={sending}
            onChange={(event) => setProjectId(event.target.value)}
            className="w-full rounded-lg border border-field bg-surface px-3 py-2 text-base font-normal"
          >
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
        </label>
      )}

      <div
        data-testid="dropzone"
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(!sending);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
        className={`flex flex-col items-center gap-2 rounded-card border border-dashed px-4 py-6 text-center transition-colors ${
          dragging ? "border-brand-600 bg-brand-50" : "border-field"
        }`}
      >
        <Icon name="upload" className="size-6 text-brand-600" />
        <p className="text-sm font-semibold">{t("drop")}</p>
        <p className="text-xs text-muted">{t("hint", { size: size(maxBytes) })}</p>
        <button
          type="button"
          disabled={sending}
          onClick={() => input.current?.click()}
          className={buttonClass("secondary")}
        >
          {t("choose")}
        </button>
        <input
          ref={input}
          type="file"
          accept={EXTENSIONS.map((e) => `.${e}`).join(",")}
          onChange={(event) => choose(event.target.files)}
          aria-label={t("choose")}
          className="hidden"
        />
      </div>

      {file && (
        <div className="flex flex-col gap-3 rounded-lg border border-line p-3">
          <div className="flex min-w-0 items-center gap-3">
            <Icon name="table" className="size-5 text-brand-600" />
            <span className="min-w-0">
              <span className="block truncate text-sm font-semibold">{file.name}</span>
              <span className="block text-xs text-muted">
                {[fileFormat(file.name)?.toUpperCase(), size(file.size)].join(" · ")}
              </span>
            </span>
          </div>
          {phase.name === "sending" && (
            <div className="flex flex-col gap-1">
              <progress
                max={1}
                value={phase.percent < 1 ? phase.percent : undefined}
                aria-label={t("progress")}
                className="h-2 w-full accent-brand-600"
              />
              <p role="status" className="text-xs text-muted">
                {phase.percent < 1
                  ? t("sending", { percent: format.number(phase.percent, { style: "percent" }) })
                  : t("checking")}
              </p>
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            {sending ? (
              // Once everything has arrived the server finishes; there is nothing to stop.
              <button
                type="button"
                disabled={phase.name === "sending" && phase.percent >= 1}
                onClick={() => request.current?.abort()}
                className={buttonClass("secondary")}
              >
                {t("cancel")}
              </button>
            ) : (
              <>
                <button type="button" onClick={send} className={buttonClass("primary")}>
                  {t("send")}
                </button>
                <button type="button" onClick={clear} className={buttonClass("ghost")}>
                  {t("remove")}
                </button>
              </>
            )}
          </div>
        </div>
      )}

      {message && (
        <p role="alert" className="flex items-center gap-2 text-sm text-red-700">
          <Icon name="alert" className="size-4" />
          {message}
        </p>
      )}

      {phase.name === "done" && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-800"
        >
          <span className="min-w-0 break-words">{t("done", { name: phase.dataset })}</span>
          <Link href={`/datasets/${phase.id}`} className="font-semibold underline">
            {t("open")}
          </Link>
        </div>
      )}
    </Card>
  );
}
