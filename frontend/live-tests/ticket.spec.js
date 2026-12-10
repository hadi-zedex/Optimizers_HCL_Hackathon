import { test, expect } from "@playwright/test";

test("analyst resolves a cited finance case and hands off an unsupported case", async ({ page, request }) => {
  expect((await request.get("/readyz")).ok()).toBeTruthy();
  await page.goto("/");
  await expect(page.getByText("Live workspace")).toBeVisible();
  await expect(page.locator(".queue .ticket-row")).toHaveCount(10);
  await page.locator(".queue .ticket-row", { hasText: "TCK-002601" }).click();
  await page.getByRole("button", { name: "Suggest a solution" }).click();
  await expect(page.getByRole("heading", { name: "Suggested reply" })).toBeVisible();

  async function intake(title, description, finance = false) {
    await page.getByRole("button", { name: "New ticket" }).click();
    await page.getByLabel("Title", { exact: true }).fill(title);
    await page.getByLabel("Description", { exact: true }).fill(description);
    if (finance) {
      await page.getByText("Diagnostic context (optional)").click();
      await page.getByLabel("Application", { exact: true }).fill("Finance App");
      await page.getByLabel("Application version").fill("5.2");
      await page.getByLabel("Environment", { exact: true }).fill("Production");
      await page.getByLabel("Exact error").fill("FIN-SESSION-12");
      await page.getByLabel("Impact").selectOption("high");
      await page.getByLabel("Urgency").selectOption("medium");
    }
    await page.getByRole("button", { name: "Create ticket" }).click();
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await page.getByRole("button", { name: "Suggest a solution" }).click();
  }

  await intake("Finance App login sends me back to sign-in",
    "Login loops after entering my password on version 5.2. FIN-SESSION-12.", true);
  await expect(page.getByRole("heading", { name: "Suggested reply" })).toBeVisible();
  await expect(page.getByText("P2", { exact: true })).toBeVisible();
  const auditPath = await page.getByRole("link", { name: "View run audit" }).getAttribute("href");
  const audit = async () => (await request.get(auditPath)).json();
  const { run } = await audit();
  const citation = run.suggestions[0].steps[0].citations[0];
  const sourceResponse = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname.endsWith("/sources/" + citation.source_id) &&
      url.searchParams.get("index_version") === run.index_version && response.ok();
  });
  await page.locator(".answer-card summary").first().click();
  const source = await (await sourceResponse).json();
  expect(source.procedure).toContain(citation.excerpt);
  await expect(page.locator(".answer-card details small").first()).toHaveText(source.procedure);
  await page.getByLabel("Analyst label").fill("Demo analyst");
  await page.getByLabel("Observed outcome or note").fill("Sign-in succeeded after the cited step.");
  await page.getByRole("button", { name: "Save feedback" }).click();
  await expect(page.getByText("Feedback saved.")).toBeVisible();
  await page.getByRole("button", { name: "Record attempted step" }).click();
  await expect(page.getByText("Attempt recorded.")).toBeVisible();
  await page.getByRole("button", { name: "Confirm resolution" }).click();
  await expect(page.getByText("Resolution confirmed.")).toBeVisible();
  await page.reload();
  await expect(page.locator(".ticket-meta .status")).toHaveText("resolved");
  const saved = await audit();
  expect(saved.actions[0].step_id).toBe(run.suggestions[0].steps[0].step_id);
  expect(saved.feedback[0].label).toBe("useful");
  expect(saved.ticket.resolved_at).toBeTruthy();
  expect(saved.run.recommendation_at).toBeTruthy();
  console.log("Verified recommendation", saved.configuration.generation_model, saved.configuration.embedding_model_revision);

  await intake("Broken monitor stand", "The monitor tilts left after a bracket snapped.");
  await expect(page.getByRole("heading", { name: "Needs review" })).toBeVisible();
  await expect(page.locator(".answer-card")).toContainText("NO_EVIDENCE");
  await expect(page.locator(".ticket-meta .status")).toHaveText("escalated");
});
