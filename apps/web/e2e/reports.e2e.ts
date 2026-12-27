/** Reports through the web app: making one, the pages, the downloads and who may reach them. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser, seen } from "./browser";
import { accessToken, createUser, deleteUsers, loadKeys, logIn, upload } from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const person = () => ({
  address: `e2e-${randomUUID()}@example.test`,
  browser: new Browser(),
  project: "",
  dataset: "",
});
const owner = person();
const other = person();
const CSV =
  "sold_on,product,city,revenue\n" +
  "2026-01-02,Apple,Tashkent,100\n2026-01-20,Banana,Tashkent,200\n" +
  "2026-02-03,Apple,Samarkand,300\n2026-02-10,Cherry,Samarkand,400\n" +
  "2026-03-11,Apple,Bukhara,500\n2026-03-12,Banana,Bukhara,600\n";
// As a shop keeps it: a title, thousands with a dot, and no column for the money of a sale.
const LOOSE =
  "Kassa daftari\n\nSana;Mahsulot;Narx;Soni\n" +
  "05.01.2026;Un;310.000;2\n06.01.2026;Choy;12.500;4\n" +
  "07.01.2026;Un;310.000;1\n08.01.2026;Shakar;13.500;10\n";

// As a web shop keeps it, by the clocks of London: the second sale was on 1 November in Tashkent.
const ONLINE =
  "created_at,product,amount\n" +
  "2026-10-30T09:15:00Z,Choy,100000\n2026-10-31T20:00:00Z,Un,310000\n" +
  "2026-11-15T07:30:00Z,Shakar,13500\n";

async function prepare(user: typeof owner, rows?: string) {
  await createUser(user.address);
  const access_token = await accessToken(user.address);
  const post = async (path: string, name: string) => {
    const response = await fetch(`${API}${path}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${access_token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    return (await response.json()).id as string;
  };
  await logIn(user.browser, user.address);
  if (!rows) return;
  const workspace = await post("/workspaces", "Sales");
  user.project = await post(`/workspaces/${workspace}/projects`, "Q4");
  const uploaded = await upload(user.browser, user.project, "shop.csv", rows);
  user.dataset = JSON.parse(uploaded.html).id;
}

/** The new-report page, once the file has been read. */
async function formPage(browser: Browser, dataset: string, column = "sold_on") {
  for (let attempt = 0; attempt < 100; attempt++) {
    const page = await browser.get(`/datasets/${dataset}/reports/new`);
    // The button's text is also in the page's data while the file is still being read, so wait
    // for a column of the file itself.
    if (page.status === 200 && page.html.includes("Make the report") && page.html.includes(column)) {
      return page;
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error("the file was never read");
}

let report = "";

beforeAll(async () => {
  loadKeys();
  await prepare(owner, CSV);
  await prepare(other);
  // Reading the file starts when someone asks for it.
  await owner.browser.get(`/api/datasets/${owner.dataset}/preview`);
});
afterAll(async () => {
  if (report) await owner.browser.submit(`/reports/${report}`, "Delete for good", {});
  await owner.browser.submit(`/datasets/${owner.dataset}`, "Delete for good", {});
  await deleteUsers([owner.address, other.address]);
});

describe("reports", () => {
  it("makes a sales report from the form and opens it", async () => {
    const page = await formPage(owner.browser, owner.dataset);
    expect(page.html).toContain("sold_on");
    const made = await owner.browser.submit(`/datasets/${owner.dataset}/reports/new`, "Make the report", {
      title: "E2E sales",
      language: "en",
    });
    expect(made.status).toBe(303);
    report = /\/reports\/([0-9a-f-]{36})/.exec(made.location ?? "")?.[1] ?? "";
    expect(report).not.toBe("");

    const opened = await owner.browser.get(`/reports/${report}`);
    expect(opened.status).toBe(200);
    const html = seen(opened.html);
    expect(html).toContain("E2E sales");
    expect(html).toContain("Every figure was calculated twice, in two different ways, and matched.");
    expect(html).toContain("Sales came to 2,100: 6 rows, 350 each on average.");
    expect(html).toContain("The best seller is Apple: 900, or 42.9% of all sales.");
    expect(html).toContain("Tables show up to 20 rows"); // the limitation wording is filled in
    const list = await owner.browser.get("/reports");
    expect(list.html).toContain("E2E sales");
  });

  it("downloads the PDF and the Excel file", async () => {
    const pdf = await owner.browser.get(`/api/reports/${report}/file?format=pdf`);
    expect(pdf.status).toBe(200);
    expect(pdf.html.startsWith("%PDF-")).toBe(true);
    const xlsx = await owner.browser.get(`/api/reports/${report}/file?format=xlsx`);
    expect(xlsx.status).toBe(200);
    expect(xlsx.html.startsWith("PK")).toBe(true);
  });

  it("tells how a file was read, and takes its reader's word for it", async () => {
    const uploaded = await upload(owner.browser, owner.project, "kassa.csv", LOOSE);
    const dataset = JSON.parse(uploaded.html).id as string;
    await owner.browser.get(`/api/datasets/${dataset}/preview`);
    const form = seen((await formPage(owner.browser, dataset, "Mahsulot")).html);
    expect(form).toContain("How the file was read");
    expect(form).toContain("Narx × Soni"); // the calculated column
    expect(form).toContain("I looked at this");

    const open = async (values: Record<string, string>) => {
      const url = `/datasets/${dataset}/reports/new`;
      const made = await owner.browser.submit(url, "Make the report", { language: "en", ...values });
      expect(made.status).toBe(303);
      const html = seen((await owner.browser.get(made.location!)).html);
      expect(html).toContain("Sales came to 1,115,000"); // 620,000 + 50,000 + 310,000 + 135,000
      expect(html).toContain("A day brings 278,750 on average. Days that have sales: 4.");
      expect(html).toContain("310.000 was read as 310000");
      return html;
    };
    const guessed = await open({});
    expect(guessed).toContain("Partly checked");
    expect(guessed).toContain("Please check:");
    expect(guessed).toContain("could be read in more than one way");
    const confirmed = await open({ confirmed: "on" });
    expect(confirmed).not.toContain("Partly checked");
    expect(confirmed).not.toContain("Please check:");
    expect(confirmed).toContain("looked at this and confirmed it");

    await owner.browser.submit(`/datasets/${dataset}`, "Delete for good", {});
  });

  it("counts a night sale of a web shop on its day in Tashkent, and says so", async () => {
    const uploaded = await upload(owner.browser, owner.project, "online.csv", ONLINE);
    const dataset = JSON.parse(uploaded.html).id as string;
    await owner.browser.get(`/api/datasets/${dataset}/preview`);
    const form = seen((await formPage(owner.browser, dataset, "created_at")).html);
    expect(form).toContain("are told in Tashkent time");

    const url = `/datasets/${dataset}/reports/new`;
    const made = await owner.browser.submit(url, "Make the report", { language: "en" });
    expect(made.status).toBe(303);
    const html = seen((await owner.browser.get(made.location!)).html);
    expect(html).toContain("2026-10-30T09:15:00Z was read as 30.10.2026 14:15:00");
    expect(html).toContain("The best day: November 1, 2026, with 310,000.");
    await owner.browser.submit(`/datasets/${dataset}`, "Delete for good", {});
  });

  it("reports a chosen month beside the month before it, in Russian", async () => {
    const url = `/datasets/${owner.dataset}/reports/new`;
    // The desk leads here with the days it shows, and the form offers them.
    const form = await owner.browser.get(`${url}?from=2026-02-01&to=2026-02-28`);
    expect(form.html).toMatch(/<input type="hidden" name="first" value="2026-02-01"/);
    const fields = Browser.hiddenFields(form.html, "Make the report");
    const made = await owner.browser.post(url, [...fields, ["language", "ru"]]);
    expect(made.status).toBe(303);
    const html = seen((await owner.browser.get(made.location!)).html);
    expect(html).toContain("Всего продано на 700"); // 300 and 400
    expect(html).toContain("январь 2026"); // what it is compared with: 100 and 200
    await owner.browser.submit(made.location!, "Delete for good", {});
  });

  it("shows no private row of the file", async () => {
    const opened = await owner.browser.get(`/reports/${report}`);
    expect(opened.html).not.toContain("2026-03-12");
  });

  it("keeps the report from everyone else", async () => {
    // These pages stream behind a loading state, so "not found" is in the body, not the status.
    const NOT_FOUND = "NEXT_HTTP_ERROR_FALLBACK;404";
    expect((await other.browser.get(`/reports/${report}`)).html).toContain(NOT_FOUND);
    const download = await other.browser.get(`/api/reports/${report}/file?format=pdf`);
    expect(download.status).toBe(307);
    expect(download.location).toContain("download=failed");
    expect((await other.browser.get(`/datasets/${owner.dataset}/reports/new`)).html).toContain(
      NOT_FOUND,
    );
    expect((await other.browser.get("/reports")).html).not.toContain("E2E sales");
  });

  it("sends signed-out visitors to the login page", async () => {
    const stranger = new Browser();
    for (const url of ["/reports", `/reports/${report}`, `/api/reports/${report}/file`]) {
      const response = await stranger.get(url);
      expect([302, 303, 307]).toContain(response.status);
      expect(response.location).toContain("/login");
    }
  });
});
