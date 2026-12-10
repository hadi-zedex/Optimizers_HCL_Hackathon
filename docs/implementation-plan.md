# IT Ticket Analysis and Resolution Assistant implementation plan

## Goal and deliverables

Build a shared demo where an IT support analyst submits a ticket, reviews similar cases and cited resolution options, records an attempted action, and confirms the outcome. If evidence is insufficient or generation fails, the app provides a structured handoff that the analyst can use to continue the ticket. Ticket closure requires analyst confirmation. Escalation stays inside the app.

Deliver the hosted prototype, an evaluation report with manual and assisted MTTR measurements, three worked examples, and a README that explains setup, architecture, verification, and limitations. The five criteria in `Evaluation_criteria.md` define what the team must demonstrate before release. Task assignments come after the team agrees on the sequence and interfaces.

The requirements come from `ITTicketAnalysis_Resolution_AIEngineer_Usecase1.md`, the panel-reviewed `documentation_v1_mttr_end_to_end.md`, and `Evaluation_criteria.md`. The participant brief governs if the documents differ.

Build the first end-to-end path in Stages 2–4 with the small fixtures. Start full corpus generation as soon as the data fields are agreed, then load the corpus before tuning and evaluation.

## Stage 1 · Set up the application and agree on interfaces

1. Scaffold a **FastAPI** backend, a **Streamlit** analyst interface, and persistent **PostgreSQL** storage. Keep validation, access checks, analysis, and workflow state in the API. Keep the generation key and database credentials on the server. Deploy the skeleton early at one shared URL.
2. Define request and response examples for intake, run results, source details, search filters, analyst actions, review decisions, and audit export. Use stable ticket, run, source, and step IDs. Agree on missing fields, visible error messages, and the distinction between a recommendation and a handoff.
3. Create two demo identities with different source access. Prepare a small fixture set covering a directly applicable fix, a true duplicate and a look-alike with a different cause, a restricted source, a missing priority input, insufficient evidence, and conflicting fixes. Record the expected labels, relevant sources, allowed recommendation or escalation, and source permissions for each case. Verify that the approved free generation endpoint supports structured output and has enough quota for evaluation and rehearsal.

**Completion check.** Open the shared URL from a fresh session, submit a fixture, and read it back after restarting the app. Everyone can build against the same example payloads.

## Stage 2 · Classify tickets and make the knowledge searchable

1. Validate required title and description and accept optional context such as application/version, environment, exact error, impact, urgency, and actions tried. Record `received_at` and keep the original `created_at` when supplied. Use submission time as the labelled demo default.
2. Build the reproducible synthetic corpus in §8 of the design. Generate 2,300 historical, 100 tuning, 200 evaluation, and 10 demo tickets, plus 25 approved and two under-review articles. Store the seed and dataset version. Run the dataset checks and review a random 5% for realism. Keep answer keys available to offline training and scoring. Only historical tickets enter the initial ticket index. Keep tuning and evaluation clusters disjoint.
3. Train a TF-IDF linear classifier using historical text and reviewed labels. Predict a category/subcategory pair from the frozen taxonomy and show the classifier's model score. Derive priority from the impact/urgency matrix. A missing input produces `unknown` and a review flag. **FR-01**
4. Implement vector and BM25 keyword retrieval over the permitted source set. Apply access filters before both rankings. Start with ten results per ranking and RRF `c=60`, then retain up to three distinct sources based on visible procedure and applicability evidence. Approved knowledge articles can enter the index. Show related tickets as candidates and let the analyst confirm duplicates. Add text search and filters for application, category, date, status, assignment group, and environment. **FR-02, FR-07**

**Completion check.** The same seeded dataset can be regenerated. A missing urgency produces unknown priority. A hard negative can be distinguished from a true duplicate. An unauthorized source appears in neither ranking, and the search filters return only permitted records.

## Stage 3 · Deliver grounded recommendations and escalation

1. Evaluate applicability using the ticket's symptoms, error text, version, environment, prerequisites, and source status. Detect conflicting fixes. Continue to generation only when the gate finds applicable evidence. Tune retrieval and the gate using the tuning set.
2. Send the ticket facts and selected excerpts to one generation call. Treat incoming free text as data and mask sensitive identifiers while preserving technical error codes. Require every suggested action to reference a supplied procedure. Validate the response schema, source IDs, verbatim excerpts after whitespace normalization, and support for every action. Enforce the applicable T1–T7 checks on each output. The run ID and an idempotent submission prevent a page refresh or retry from making a second generation call. **FR-03, FR-04**
3. Display category, priority, candidate cases, and resolution cards with sources and excerpts. Assign High when there is direct evidence and the prerequisites are established. Assign Medium when the action is supported and the remaining uncertainty is noncritical. Record `recommendation_at` on the first successful display. **FR-04, FR-05, FR-09**
4. Build handoffs from a deterministic template with known facts, missing context, permitted references, attempted actions and outcomes, and a reason code. Include a routing suggestion when a rule supports one. Use the six reason codes in design §10. For provider failure or exhausted quota, show permitted evidence references and an outage notice, then create the handoff and record the operational failure. **FR-05**

**Completion check.** A strong match produces a cited recommendation in the hosted UI. Weak, incompatible, and conflicting evidence produces the expected handoff. An unsupported action fails validation even when its citation ID is genuine. A provider outage produces an operational failure record.

## Stage 4 · Complete the analyst, review, and audit workflows

1. Record Useful, Incorrect, or Unresolved feedback on individual candidates and suggestions. Record attempted steps and their outcomes. An analyst decision that the ticket remains unresolved creates a handoff with the attempted actions. Use an explicit analyst confirmation to set `resolved_at` and close the ticket, including after escalation. Retain the original resolution timestamp and append reopen events. **FR-06, FR-09**
2. Send a confirmed resolution to independent review when the analyst has recorded an action linked to a suggested step. A different reviewer checks the fix, application version, notes, and access scope. Publish approved entries in a new index version and record rejection reasons. Keep the historical snapshot fixed during evaluation and publish queued approvals afterward. Seeded reopened cases remain available as related cases when permitted. A reopened live entry returns to review before its fix can be trusted again.
3. Record run configuration, masked inputs, classification, candidate ranks, access results, citations, validation outcome, and analyst decisions. Recheck access when reading source details, handoffs, and exports. Omit inaccessible items and export authorized restricted ticket references by ID only. Log who exported and when. **FR-08**
4. Calculate end-to-end MTTR from `created_at` to the original `resolved_at`, including resolution after escalation. Count tickets without a resolution timestamp and measure assistant latency from `received_at` to `recommendation_at`. Report first-touch resolution, escalation by reason, feedback, and reopen rate. **FR-09**

**Completion check.** An escalated ticket can be worked and resolved later. Repeat submissions preserve one confirmation event. The resolving analyst cannot approve their own entry. A different reviewer can approve it and see the new index version. Audit and export respect both demo identities' permissions.

## Stage 5 · Evaluate the frozen build

Run these checks on fixtures during development and use the 100-ticket tuning set for adjustments. Freeze the dataset, classifier, index, prompt, and retrieval and gate settings before the final run on the 200-ticket holdout. Save results by case and run ID so the report can point to the underlying evidence.

| Evaluation criterion | Steps and evidence to deliver |
| --- | --- |
| **Classification quality** | Compare predicted category, subcategory, and rule-derived priority against the reviewed labels and expected priorities. Produce confusion matrices, per-class precision and recall for category and subcategory, and priority accuracy. Check all nine impact and urgency combinations, plus missing values. Report counts for operationally important pairs such as account locked versus password reset, and explain how any observed misclassifications affect triage. |
| **Duplicate retrieval quality** | Mark relevant historical tickets using offline cluster labels and the analyst's source permissions. Run hybrid and keyword-only retrieval with the same queries and permitted sources. On cases with an accessible true match, report precision and recall at 3 and 10 and mean reciprocal rank. Show a ranked example with a true duplicate and a hard negative. Report how often hard negatives rank in the top three or outrank the first true match. |
| **Resolution usefulness** | Select up to 20 displayed recommendations across High and Medium where available. Have two reviewers independently mark whether each recommendation addresses the ticket, states an action the analyst can take with the known prerequisites, and supports each action with the cited excerpt. Record each rating and its reason, review disagreements together, and report the denominators and a representative failure when observed. |
| **Confidence and fallback** | Check the expected outcome and reason for a strong match, weak evidence, no applicable evidence, conflicting fixes, critical ambiguity, and a version mismatch. Exercise all six design §10 reason codes, including validator rejection, provider failure, and an analyst decision that the ticket is unresolved. Record expected and observed outcomes. Insufficient or contradictory evidence must produce a handoff with no suggested fix. Count provider failures separately in the report. |
| **Traceability** | Run T1–T7 from design §9. For each worked example, trace the classification to the recorded input fields, classifier version, and priority rule. Trace displayed candidates to source IDs and ranks in the frozen index and every recommended action to an authorized source excerpt. Verify the restricted case with both demo identities and check the exported records. Save test results and sanitized run records. |

Run a timed manual baseline on five matched pairs of fresh synthetic scenarios. Each participant handles one manual and one assisted trial from different pairs. Use the same permitted references and a ten-minute cap. Time each trial from ticket creation to confirmed resolution, including any work after escalation. Report mean MTTR, resolved and unresolved counts, and the observed difference. Label the result as a small timed synthetic exercise.

Include the frozen versions, sample sizes, observed errors, synthetic label assumptions, and risk that newly indexed fixes favor recommendations the system already makes. Also verify under-review articles, repeated submissions, and the review and reopen rules.

**Completion check.** The report contains results and supporting evidence for all five criteria, plus the FR-09 manual comparison. Fix failed fallback, access, and traceability checks before release, and rerun the affected acceptance cases. Keep the original holdout results and record any changes made after that run.

## Stage 6 · Release and rehearse

1. Deploy reviewed `main` and verify the shared URL, database persistence, environment configuration, and generation endpoint from a second device or fresh browser session.
2. Prepare three worked examples covering a High recommendation, an escalation, and a restricted-access case. Show the input, classification, permitted candidates, and the outcome with source evidence or reason code. Use these examples to demonstrate the evaluation results during rehearsal.
3. Update the README with local setup, architecture, environment variable names, demo URL, verification results, contributions, and known limitations. Rehearse the demo so everyone can trace a ticket from intake through the recorded outcome.

**Completion check.** All five teammates can access and repeat the hosted demo. The prototype, report, examples, and README are ready for submission.
