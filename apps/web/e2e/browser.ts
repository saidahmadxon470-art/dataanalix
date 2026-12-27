/**
 * A minimal browser for end-to-end tests: keeps cookies and submits the server-rendered
 * forms the way a browser without JavaScript does.
 */
export const APP = process.env.E2E_APP ?? "http://localhost:3000";

const decode = (text: string) =>
  text
    .replace(/&quot;/g, '"')
    .replace(/&#x27;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&amp;/g, "&");

/** What a page shows: without its scripts, which carry every text of the app. */
export const seen = (html: string) => decode(html.replace(/<script[\s\S]*?<\/script>/g, ""));

export type PageResult = { status: number; location: string | null; html: string; url: string };

export class Browser {
  cookies = new Map<string, string>();
  setCookieHeaders: string[] = [];

  /** `language` is sent as Accept-Language, as a real browser does. */
  constructor(private language?: string) {}

  /** Any request, with this browser's cookies. */
  async request(url: string, init: RequestInit = {}): Promise<PageResult> {
    const cookie = [...this.cookies].map(([k, v]) => `${k}=${v}`).join("; ");
    const response = await fetch(new URL(url, APP), {
      ...init,
      redirect: "manual",
      headers: {
        ...init.headers,
        ...(cookie && { cookie }),
        ...(this.language && { "accept-language": this.language }),
      },
    });
    for (const header of response.headers.getSetCookie()) {
      this.setCookieHeaders.push(header);
      const [pair] = header.split(";");
      const at = pair.indexOf("=");
      const name = pair.slice(0, at);
      const value = pair.slice(at + 1);
      if (!value || /max-age=0|expires=thu, 01 jan 1970/i.test(header)) this.cookies.delete(name);
      else this.cookies.set(name, value);
    }
    const location = response.headers.get("location");
    return {
      status: response.status,
      location: location && location.replace(APP, ""),
      html: await response.text(),
      url,
    };
  }

  get(url: string) {
    return this.request(url);
  }

  /** Hidden inputs of the first form containing `marker`. */
  static hiddenFields(html: string, marker: string): [string, string][] {
    const form = (html.match(/<form[\s\S]*?<\/form>/g) ?? []).find((f) => f.includes(marker));
    if (!form) throw new Error(`No form containing ${marker}`);
    return [...form.matchAll(/<input type="hidden"([^>]*)\/?>/g)].map(([, attributes]) => [
      decode(/name="([^"]*)"/.exec(attributes)?.[1] ?? ""),
      decode(/value="([^"]*)"/.exec(attributes)?.[1] ?? ""),
    ]);
  }

  post(url: string, fields: [string, string][]) {
    const body = new FormData();
    for (const [name, value] of fields) body.append(name, value);
    return this.request(url, { method: "POST", body, headers: { origin: APP } });
  }

  /** Loads `url` and submits its form that contains `marker`. */
  async submit(url: string, marker: string, values: Record<string, string> = {}) {
    const page = await this.get(url);
    return this.post(url, [...Browser.hiddenFields(page.html, marker), ...Object.entries(values)]);
  }
}
