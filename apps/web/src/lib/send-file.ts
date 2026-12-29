import type { Dataset, UploadRequest, UploadStart } from "@dataanalix/shared-types";

import { apiErrorKey, type ErrorKey } from "./api-errors";
import { largest } from "./upload";

type Address = UploadStart & { url: string };
type Outcome = { dataset: Dataset } | { problem: ErrorKey | "cancelled" };

class Refused extends Error {
  constructor(readonly key: ErrorKey) {
    super(key);
  }
}

/** The connection was cut. Nobody has refused the file. */
class Cut extends Error {}

/** A phone loses its connection now and then: how long to wait, in ms, before the next try. */
const WAITS = [1000, 4000, 10_000];

async function call<T>(method: "POST" | "DELETE", path: string, body?: object): Promise<T> {
  // A page that is being closed still gets a DELETE out.
  const init = { method, body: JSON.stringify(body), keepalive: method === "DELETE" };
  const response = await fetch(path, { ...init, headers: { "Content-Type": "application/json" } });
  const answer = await response.json().catch(() => null);
  if (!response.ok) throw new Refused(apiErrorKey(String(answer?.error?.code ?? "")));
  return answer;
}

/** With XMLHttpRequest, because fetch cannot report how much has been sent. */
function put(to: Address, file: File, stop: AbortSignal, onSent: Progress, again: boolean) {
  return new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const fail = () => reject(new Refused("unavailable"));
    xhr.open("PUT", to.url);
    xhr.setRequestHeader("Content-Type", to.content_type);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onSent(event.loaded / event.total);
    };
    xhr.onload = () => {
      // The try before this one had arrived, and only the answer was lost. The server checks it next.
      const arrived = again && xhr.responseText.includes("KeyAlreadyExists");
      if (xhr.status === 200 || arrived) resolve();
      else fail();
    };
    xhr.onerror = () => reject(new Cut());
    xhr.onabort = fail;
    stop.addEventListener("abort", () => xhr.abort());
    xhr.send(file);
  });
}

const pause = (ms: number, stop: AbortSignal) =>
  new Promise<void>((resolve) => {
    setTimeout(resolve, ms);
    stop.addEventListener("abort", () => resolve(), { once: true });
  });

/** Sends it, and once more after each cut, so that nobody has to choose the file again. */
async function deliver(to: Address, file: File, stop: AbortSignal, onSent: Progress) {
  for (let tried = 0; ; tried += 1) {
    try {
      return await put(to, file, stop, onSent, tried > 0);
    } catch (error) {
      if (!(error instanceof Cut) || tried === WAITS.length) throw error;
      await pause(WAITS[tried], stop);
      stop.throwIfAborted();
    }
  }
}

/** A CSV file that is too large to send as it is goes compressed: the server unpacks it. */
async function fitted(file: File, maxBytes: number): Promise<File> {
  if (file.size <= maxBytes || largest(file.name, maxBytes) === maxBytes) return file;
  const packed = file.stream().pipeThrough(new CompressionStream("gzip"));
  const small = new File([await new Response(packed).blob()], file.name, { type: file.type });
  if (small.size > maxBytes) throw new Refused("fileTooLarge");
  return small;
}

/** How much of the file has been sent, from 0 to 1. */
type Progress = (part: number) => void;

/**
 * Uploads a file: asks where it goes, sends it straight to the storage, and asks the server to
 * check it. Once all of it has been sent the server finishes; there is nothing to stop.
 */
export async function sendFile(
  file: File,
  projectId: string,
  stop: AbortSignal,
  onSent: Progress,
  maxBytes = Infinity,
): Promise<Outcome> {
  let id: string | null = null;
  try {
    const body = await fitted(file, maxBytes);
    const about: UploadRequest = {
      filename: file.name,
      size_bytes: body.size,
      content_type: file.type,
    };
    const to = await call<Address>("POST", `/api/uploads/${projectId}`, about);
    id = to.dataset_id;
    stop.throwIfAborted();
    await deliver(to, body, stop, onSent);
    onSent(1);
    return { dataset: await call<Dataset>("POST", `/api/datasets/${id}/upload`) };
  } catch (error) {
    // What this misses, a later upload removes.
    if (id) void call("DELETE", `/api/datasets/${id}/upload`).catch(() => null);
    if (stop.aborted) return { problem: "cancelled" };
    return { problem: error instanceof Refused ? error.key : "unavailable" };
  }
}
