/**
 * The limited beta through the web app: invitation-only sign-up, first-use guidance, Help and
 * feedback. Changes the local beta setting and puts it back.
 */
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, loadKeys, logIn } from "./support";

const password = randomUUID();
const invited = `e2e-${randomUUID()}@example.test`;
const stranger = `e2e-${randomUUID()}@example.test`;
const member = `e2e-${randomUUID()}@example.test`;
const browser = new Browser("en-US");

const sql = (query: string) =>
  execFileSync(
    "docker",
    ["exec", "supabase_db_dataanalix", "psql", "-U", "postgres", "-tAc", query],
    { encoding: "utf8" },
  ).trim();

const signUp = (email: string) =>
  new Browser("en-US").submit("/signup", 'name="confirmPassword"', {
    fullName: "Beta Tester",
    email,
    password,
    confirmPassword: password,
  });

beforeAll(async () => {
  loadKeys();
  await admin("/users", {
    method: "POST",
    body: JSON.stringify({ email: member, password, email_confirm: true }),
  });
  await logIn(browser, member, password);
  sql(`insert into private.beta_invites (email) values ('${invited}')`);
  sql("update private.beta_settings set invite_only = true, max_users = 10000");
});
afterAll(async () => {
  sql("update private.beta_settings set invite_only = false, max_users = 10");
  sql(`delete from private.beta_invites where email = '${invited}'`);
  await deleteUsers([invited, stranger, member]);
});

describe("invitation-only sign-up", () => {
  it("says so on the sign-up page", async () => {
    expect((await new Browser("en-US").get("/signup")).html).toContain("limited beta");
  });

  it("refuses an address that was not invited, with a clear message", async () => {
    const answer = await signUp(stranger);
    expect(answer.html).toContain("This address cannot be registered");
    expect(sql(`select count(*) from auth.users where email = '${stranger}'`)).toBe("0");
  });

  it("lets an invited address register", async () => {
    expect((await signUp(invited)).location).toContain("/verify-email");
    expect(sql(`select count(*) from auth.users where email = '${invited}'`)).toBe("1");
  });
});

describe("first use, help and feedback", () => {
  it("guides a user with no data", async () => {
    const page = await browser.get("/dashboard");
    expect(page.html).toContain("No POS or ERP connection is needed");
  });

  it("explains files, limits and known limitations", async () => {
    const page = await browser.get("/help");
    expect(page.status).toBe(200);
    for (const text of ["CSV (UTF-8)", "25 MB", "known limitations", "not used to train"]) {
      expect(page.html).toContain(text);
    }
  });

  it("saves feedback, and asks for a message", async () => {
    const empty = await browser.submit("/feedback", 'name="message"', {
      category: "usability",
      message: "  ",
      mayContact: "no",
    });
    expect(empty.html).toContain("Write a short message first");
    const sent = await browser.submit("/feedback", 'name="message"', {
      category: "problem",
      message: "The chart did not open",
      mayContact: "yes",
    });
    expect(sent.html).toContain("Your message was saved");
    expect(
      sql(
        "select f.category, f.may_contact from public.feedback f join auth.users u" +
          ` on u.id = f.user_id where u.email = '${member}'`,
      ),
    ).toBe("problem|t");
  });

  it("is for signed-in users only", async () => {
    for (const path of ["/help", "/feedback"]) {
      expect((await new Browser().get(path)).location).toContain("/login");
    }
  });
});
