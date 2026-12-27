/**
 * The limited beta through the web app: accounts by invitation only, first-use guidance, Help and
 * feedback. Changes the local beta setting and puts it back.
 */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser, seen } from "./browser";
import {
  accountsOf, admin, askForCode, createUser, deleteUsers, loadKeys, logIn, needStandIn, newPerson, sql,
} from "./support"; // fmt: skip

const invited = `e2e-${randomUUID()}@example.test`;
const stranger = `e2e-${randomUUID()}@example.test`;
const member = `e2e-${randomUUID()}@example.test`;
const olim = newPerson("Olim", { username: `Olim_${randomUUID().slice(0, 8)}` });
const olimInvite = `@${olim.username!.toLowerCase()}`;
const browser = new Browser("en-US");

/** Supabase opening an account, as it does when someone signs in for the first time. */
const open = (email: string) =>
  admin("/users", { method: "POST", body: JSON.stringify({ email, email_confirm: true }) });

beforeAll(async () => {
  loadKeys();
  await createUser(member);
  await logIn(browser, member);
  sql(`insert into private.beta_invites (invitee) values ('${invited}')`);
  sql("update private.beta_settings set invite_only = true, max_users = 10000");
});
afterAll(async () => {
  sql("update private.beta_settings set invite_only = false, max_users = 10");
  sql(`delete from private.beta_invites where invitee in ('${invited}', '${olimInvite}')`);
  await deleteUsers([invited, stranger, member, ...accountsOf(olim)]);
});

describe("accounts by invitation only", () => {
  it("says so on the login page", async () => {
    const { html } = await new Browser("en-US").get("/login");
    expect(seen(html)).toContain("open to invited people for now");
  });

  it("opens an account only for someone who was invited", async () => {
    expect((await open(stranger)).ok).toBe(false);
    expect(sql(`select count(*) from auth.users where email = '${stranger}'`)).toBe("0");
    expect((await open(invited)).ok).toBe(true);
  });

  it("tells someone who was refused why", async () => {
    // What Supabase answers when the database refuses the account.
    const back =
      "/auth/callback?error=server_error&error_description=Database+error+saving+new+user";
    const guest = new Browser("en-US");
    const page = await guest.get((await guest.get(back)).location!);
    expect(page.html).toContain("This account was not invited.");
  });

  it("knows someone in Telegram by their username", async () => {
    await needStandIn();
    const guest = new Browser("en-US");
    const uninvited = await askForCode(guest, olim, "/datasets");
    const refused = await uninvited.type(uninvited.code);
    expect(refused.location).toBe("/login?problem=invitation&next=%2Fdatasets");
    const told = seen((await guest.get(refused.location!)).html);
    expect(told).toContain("This account was not invited.");
    expect(accountsOf(olim)).toEqual([]);

    sql(`insert into private.beta_invites (invitee) values ('${olimInvite}')`);
    const welcome = await askForCode(guest, olim, "/datasets");
    expect((await welcome.type(welcome.code)).location).toBe("/datasets");
    expect(accountsOf(olim)).toHaveLength(1);
  });

  it("still lets members in", async () => {
    const again = new Browser("en-US");
    expect((await logIn(again, member)).location).toBe("/dashboard");
    expect((await again.get("/dashboard")).status).toBe(200);
  });
});

describe("first use, help and feedback", () => {
  it("guides a user with no data", async () => {
    const html = seen((await browser.get("/dashboard")).html);
    expect(html).toContain("Drop in your sales file");
    expect(html).toContain("Where do I get the file?");
  });

  it("explains files, limits, privacy and what is missing", async () => {
    const page = await browser.get("/help");
    expect(page.status).toBe(200);
    const html = seen(page.html);
    for (const text of [
      "Excel (.xlsx) and CSV",
      "25 MB",
      "What does it not do yet?",
      "We never use your files to train AI.",
    ]) {
      expect(html).toContain(text);
    }
  });

  it("saves feedback, and asks for a message", async () => {
    const empty = await browser.submit("/feedback", 'name="message"', {
      category: "usability",
      message: "  ",
      mayContact: "no",
    });
    expect(empty.html).toContain("Write something first.");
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
