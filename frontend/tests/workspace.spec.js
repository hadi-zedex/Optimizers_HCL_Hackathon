import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
const spec = JSON.parse(
  readFileSync(new URL("../../docs/openapi.json", import.meta.url)),
);
const fixture = (name) => spec.components.examples[name].value;

test("drafts, delayed answers, follow-up and reviewed reply stay with their ticket", async ({
  page,
}) => {
  await page.goto("http://127.0.0.1:5174");
  const row = (title) => page.getByRole("button", { name: new RegExp(title) });
  const reply = page.getByLabel("Your reply");
  await expect(page.locator(".ticket-row")).toHaveCount(20);
  await expect(
    page.getByRole("button", { name: "Submit", exact: true }),
  ).toBeDisabled();
  await reply.fill("Hello Finance,");
  await row("Suggest a solution").click();
  await row("Outlook").click();
  await expect(reply).toHaveValue("");
  await row("Printer stuck offline").click();
  await expect(page.getByText("Source · Demo printer guide")).toBeVisible();
  await row("Copy to reply").click();
  await expect(reply).toHaveValue(/^Hello Finance,\n\nOpen/);
  await page.getByLabel("Ask a follow-up").fill("How can I verify this?");
  await page.getByLabel("Send follow-up").click();
  await expect(page.getByText(/The verification step/)).toBeVisible();
  await reply.fill("Please print a test page.");
  await row("^Submit$").click();
  await expect(page.getByText("Reply submitted.")).toBeVisible();
  await expect(reply).toHaveValue("");
  await page.reload();
  expect(
    await page.evaluate(
      () => JSON.parse(localStorage.getItem("ticket-desk.demo.replies"))[0],
    ),
  ).toMatchObject({ ticket_id: "IT-1042", text: "Please print a test page." });
  await page.setViewportSize({ width: 375, height: 720 });
  await row("Monitor flickers").click();
  await row("Suggest a solution").click();
  await expect(page.getByText("Needs review")).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
});

test("contract polling, versioned citation and retry of an uncertain reply save", async ({
  page,
}) => {
  let polls = 0,
    displayed = 0;
  const writes = [];
  const ticket = fixture("ticket");
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname.replace("/api/v1", "");
    let body;
    if (path === "/tickets")
      body = { items: [{ id: ticket.ticket_id, title: ticket.title }] };
    else if (path.endsWith("/replies")) {
      writes.push({
        key: req.headers()["idempotency-key"],
        payload: req.postDataJSON(),
      });
      if (writes.length === 1) return route.abort();
      body = { ticket_id: ticket.ticket_id, reply_id: "reply-1" };
    } else if (path.startsWith("/tickets/")) body = ticket;
    else if (path.endsWith("/display")) {
      displayed++;
      expect(req.method()).toBe("PUT");
      body = fixture("displayReceipt");
    } else if (path.startsWith("/runs/"))
      body = fixture(++polls === 1 ? "pending" : "recommendation");
    else if (path.startsWith("/sources/")) {
      expect(url.searchParams.get("index_version")).toBe(
        fixture("recommendation").index_version,
      );
      body = fixture("sourceDetail");
    } else throw Error(path);
    await route.fulfill({ json: body });
  });
  await page.goto("http://127.0.0.1:5175");
  await expect(page.getByRole("heading", { name: ticket.title })).toBeVisible();
  expect(polls).toBe(0);
  await page.getByRole("button", { name: "Suggest a solution" }).click();
  await page.locator("summary").click();
  await expect(page.locator("details small")).toContainText(
    fixture("sourceDetail").procedure,
  );
  expect(displayed).toBe(1);
  await page.getByRole("button", { name: "Copy to reply" }).click();
  const reply = page.getByLabel("Your reply");
  await reply.fill("Reviewed instructions");
  const submit = page.getByRole("button", { name: "Submit", exact: true });
  await submit.click();
  await expect(page.getByText(/available to retry/)).toBeVisible();
  await expect(reply).toHaveValue("Reviewed instructions");
  await submit.click();
  await expect(page.getByText("Reply submitted.")).toBeVisible();
  expect(writes).toHaveLength(2);
  expect(writes[1]).toEqual(writes[0]);
  expect(writes[0].payload).toEqual({
    text: "Reviewed instructions",
    client_request_id: writes[0].key,
  });
});
test("manually entered ticket survives refresh and keeps its description", async ({page}) => {
  await page.goto("http://127.0.0.1:5174");
  await page.getByRole("button", {name:"New ticket",exact:true}).click();
  await page.getByLabel("Title", {exact:true}).fill("VPN access fails");
  await page.getByLabel("Description", {exact:true}).fill("VPN stops with error 812 after signing in.");
  await page.getByRole("button", {name:"Create ticket",exact:true}).click();
  await expect(page.getByRole("heading",{name:"VPN access fails",exact:true})).toBeVisible();
  await expect(page.locator(".ticket-row")).toHaveCount(21);
  await page.reload();
  await expect(page.getByRole("heading",{name:"VPN access fails",exact:true})).toBeVisible();
  await expect(page.locator(".description p")).toContainText("error 812");
});
