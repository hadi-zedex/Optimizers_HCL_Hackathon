# IT Ticket Analysis and Resolution Assistant implementation plan

## Goal and deliverables

Build a shared demo where an IT support analyst submits a ticket, reviews similar cases and cited resolution options, records an attempted action, and confirms the outcome. If evidence is insufficient or generation fails, the app provides a structured handoff that the analyst can use to continue the ticket. Ticket closure requires analyst confirmation. Escalation stays inside the app.

Deliver the hosted prototype, an evaluation report with manual and assisted MTTR measurements, three worked examples, and a README that explains setup, architecture, verification, and limitations. The five criteria in `Evaluation_criteria.md` define what the team must demonstrate before release. Task assignments come after the team agrees on the sequence and interfaces.

V1 is a recommendation and evaluation demo. Authentication, access selectors, and permission-based filtering are future scope. All loaded synthetic sources share the same demo access. Retain access metadata for future implementation. Status, version, and applicability checks and FR-07 search filters remain in scope. T5 and the brief's access-restriction requirement are deferred. Report this coverage gap in evaluation.

The requirements come from `ITTicketAnalysis_Resolution_AIEngineer_Usecase1.md`, the panel-reviewed `documentation_v1_mttr_end_to_end.md`, and `Evaluation_criteria.md`. The access-control deferral is a team scope deviation from the participant brief, which is preserved for reference.

Build the first end-to-end path in Stages 2–4 with the small fixtures. Validate the supplied dataset and load it before tuning and evaluation.

## Confirmed RAG stack decisions

| Component | Decision |
| --- | --- |
| Application | FastAPI backend and Streamlit interface |
| Frontend hosting | Streamlit Community Cloud free hosting, calling the FastAPI backend |
| Backend hosting | Render Free provisionally. Verify FastAPI, the embedding runtime, and Chroma together within the free instance memory limit before full implementation. Test wake-up and restart behavior. |
| Vector database | Chroma, storing embeddings and source metadata |
| Backend database | PostgreSQL, storing tickets, runs, feedback, reviewer decisions, and audit records |
| Chroma recovery | PostgreSQL durably stores source text, metadata, embedding vectors, and index versions. Restore the active Chroma collection from these records after restart, including approved live additions. Keep retrieval unavailable until restoration completes. |
| PostgreSQL hosting | Neon Free, with account storage and compute allowances checked during setup |
| Orchestration | LangChain composing a fixed retrieval and generation pipeline, with explicit Python RRF, evidence gate, and output validation |
| Embeddings | `BAAI/bge-small-en-v1.5`, running on backend CPU through Sentence Transformers, with the same model configuration for sources and queries |
| Retrieval documents | One document per ticket or article by default, preserving its source ID, version, access metadata, and complete procedure. Check tokenizer lengths before embedding. Split oversized sources at section boundaries, retaining the parent source ID and citation text. |
| Privacy masking | Mask reporter names from structured fields and recognizable email addresses and phone numbers before classification, embedding, generation, and audit storage. Preserve application names, versions, and error codes. Use the same masked evidence text for indexing, displayed excerpts, and citation validation. |
| Generation | Groq free plan with `openai/gpt-oss-120b`, requesting strict JSON-schema output and validating source support afterward |
| Cost constraint | Free service tiers for model access, application hosting, and database hosting. Check account quotas before evaluation and schedule runs within them. |

Remaining workflow clarifications are pending discussion. Record provider limits and model revisions with the configuration used for evaluation. Each ticket permits one generation call. Exhausted quota follows `GENERATION_UNAVAILABLE` and creates a handoff.

Render Free has an ephemeral filesystem and sleeps after inactivity. Include restoration of the active Chroma index in the deployment readiness check. Verify actual free-tier resource limits and application memory use before accepting this deployment. [Render free hosting](https://render.com/docs/free) · [Compute plans](https://render.com/docs/compute-plans)

The selected embedding model supports local inference and uses the MIT license. Groq lists the selected generation model in its free-plan limits and strict structured-output support. Verify actual account access during setup. [Embedding model](https://huggingface.co/BAAI/bge-small-en-v1.5) · [Groq limits](https://console.groq.com/docs/rate-limits) · [Structured outputs](https://console.groq.com/docs/structured-outputs)

## Stage 1 · Set up the application and agree on interfaces

1. Scaffold a **FastAPI** backend, a **Streamlit** analyst interface, and persistent **PostgreSQL** storage. Keep validation, analysis, and workflow state in the API. Keep the generation key and database credentials on the server. Deploy the skeleton early at one shared URL.
2. Define request and response examples for intake, run results, source details, search filters, analyst actions, review decisions, and audit export. Use stable ticket, run, source, and step IDs. Agree on missing fields, visible error messages, and the distinction between a recommendation and a handoff.
3. Prepare a small fixture set covering a directly applicable fix, a true duplicate and a look-alike with a different cause, a missing priority input, insufficient evidence, and conflicting fixes. Record the expected labels, relevant sources, allowed recommendation or escalation, for each case. Verify that the approved free generation endpoint supports structured output and has enough quota for evaluation and rehearsal.

**Completion check.** Open the shared URL from a fresh session, submit a fixture, and read it back after restarting the app. Everyone can build against the same example payloads.

### API agreement before parallel implementation

The proposed routes, behavior, OpenAPI schemas, and shared example payloads are ready for frontend and backend review. [API contract](api-contract.md) · [OpenAPI and fixtures](openapi.json)

Document methods, routes, request and response fields, required and optional values, stable IDs, timestamps, allowed statuses, errors, idempotent submission, and recommendation-display acknowledgement before splitting frontend and backend work. Cover ticket submission, run polling/results, source details, search, feedback, attempted actions, resolution, review, and export.

Use FastAPI OpenAPI as the machine-readable contract and commit shared JSON fixtures for a recommendation, escalation, generation outage, and invalid input. The frontend builds its API client and screens against those fixtures while the backend implements the same contract. Agree interface changes together and integrate the first real submit-to-result path early. Task assignments follow team agreement on these boundaries.

## Stage 2 · Classify tickets and make the knowledge searchable

1. Validate required title and description and accept optional context such as application/version, environment, exact error, impact, urgency, and actions tried. Apply the confirmed privacy masking rule to intake and imported sources before downstream processing. Record `received_at` and keep the original `created_at` when supplied. Use submission time as the labelled demo default.
2. Validate and load the supplied 2,300 historical, 100 tuning, 200 evaluation, and 10 demo tickets, plus 25 approved and two under-review articles. Record the seed, dataset version, validation results, and realism review evidence. Use historical ticket IDs to join historical reviewed labels in offline training. Category columns in the supplied tickets are blank. Keep held-out labels out of training and all answer-key fields out of runtime retrieval and prompts. Only historical tickets enter the initial ticket index. Keep tuning and evaluation clusters disjoint.
3. Train a TF-IDF linear classifier using historical text and reviewed labels. Predict a category/subcategory pair from the frozen taxonomy and show the classifier's model score. Derive priority from the impact/urgency matrix. A missing input produces `unknown` and a review flag. **FR-01**
4. Ingest masked documents into PostgreSQL and Chroma using the confirmed document structure and BGE model. Persist vectors, source metadata, model revisions, and index versions for restoration. Exclude evaluator metadata such as related_clusters from runtime documents. Implement vector and BM25 keyword retrieval over the same eligible source set using LangChain. Use resolved historical tickets and approved articles as resolution evidence. Start with ten results per ranking and RRF `c=60`, then retain up to three distinct sources based on visible procedure and applicability evidence. Approved knowledge articles can enter the index. Show related tickets as candidates and let the analyst confirm duplicates. Add text search and filters for application, category, date, status, assignment group, and environment. **FR-02, FR-07**

**Completion check.** The same seeded dataset can be regenerated. A missing urgency produces unknown priority. A hard negative can be distinguished from a true duplicate. The active Chroma collection restores from PostgreSQL, and both rankings respect source status and the requested search filters.

## Stage 3 · Deliver grounded recommendations and escalation

1. Evaluate applicability using the ticket's symptoms, error text, version, environment, prerequisites, and source status. Detect conflicting fixes. Continue to generation only when the gate finds applicable evidence. Tune retrieval and the gate using the tuning set.
2. Send the masked ticket facts and selected excerpts through LangChain to one Groq generation call using the confirmed model and strict JSON schema. Treat incoming free text as data and mask sensitive identifiers while preserving technical error codes. Require every suggested action to reference a supplied procedure. Validate the response schema, source IDs, verbatim excerpts after whitespace normalization, and support for every action. Enforce applicable T1–T4, T6, and T7 checks on each output. Mark T5 deferred. The run ID and an idempotent submission prevent a page refresh or retry from making a second generation call. **FR-03, FR-04**
3. Display category, priority, candidate cases, and resolution cards with sources and excerpts. Assign High when there is direct evidence and the prerequisites are established. Assign Medium when the action is supported and the remaining uncertainty is noncritical. Record `recommendation_at` on the first successful display. **FR-04, FR-05, FR-09**
4. Build handoffs from a deterministic template with known facts, missing context, source references, attempted actions and outcomes, and a reason code. Include a routing suggestion when a rule supports one. Use the six reason codes in design §10. For provider failure or exhausted quota, show retrieved evidence references and an outage notice, then create the handoff and record the operational failure. **FR-05**

**Completion check.** A strong match produces a cited recommendation in the hosted UI. Weak, incompatible, and conflicting evidence produces the expected handoff. An unsupported action fails validation even when its citation ID is genuine. A provider outage produces an operational failure record.

## Stage 4 · Complete the analyst, review, and audit workflows

1. Record Useful, Incorrect, or Unresolved feedback on individual candidates and suggestions. Record attempted steps and their outcomes. An analyst decision that the ticket remains unresolved creates a handoff with the attempted actions. Use an explicit analyst confirmation to set `resolved_at` and close the ticket, including after escalation. Retain the original resolution timestamp and append reopen events. **FR-06, FR-09**
2. Send a confirmed resolution to independent review when the analyst has recorded an action linked to a suggested step. A different reviewer checks the fix, application version, notes, and retained access metadata for future use. Record analyst and reviewer names for the demonstration and reject matching names. Publish approved entries in a new index version and record rejection reasons. Keep the historical snapshot fixed during evaluation and publish queued approvals afterward. Seeded reopened cases remain available as related cases in the demo history. A reopened live entry returns to review before its fix can be trusted again.
3. Record run configuration, masked inputs, classification, candidate ranks, retained access metadata, citations, validation outcome, and analyst decisions. Export masked run records and log the export timestamp and self-declared operator label. Record access enforcement as deferred. **FR-08**
4. Calculate end-to-end MTTR from `created_at` to the original `resolved_at`, including resolution after escalation. Count tickets without a resolution timestamp and measure assistant latency from `received_at` to `recommendation_at`. Report first-touch resolution, escalation by reason, feedback, and reopen rate. **FR-09**

**Completion check.** An escalated ticket can be worked and resolved later. Repeat submissions preserve one confirmation event. Matching analyst and reviewer names are rejected in the demo. A different reviewer can approve it and see the new index version. Report reviewer identity as self-declared for this demo.

## Stage 5 · Evaluate the frozen build

Run these checks on fixtures during development and use the 100-ticket tuning set for adjustments. Freeze the dataset, classifier, index, prompt, and retrieval and gate settings before the final run on the 200-ticket holdout. Save results by case and run ID so the report can point to the underlying evidence.

| Evaluation criterion | Steps and evidence to deliver |
| --- | --- |
| **Classification quality** | Compare predicted category, subcategory, and rule-derived priority against the reviewed labels and expected priorities. Produce confusion matrices, per-class precision and recall for category and subcategory, and priority accuracy. Check all nine impact and urgency combinations, plus missing values. Report counts for operationally important pairs such as account locked versus password reset, and explain how any observed misclassifications affect triage. |
| **Duplicate retrieval quality** | Mark relevant historical tickets using offline cluster labels. Run hybrid and keyword-only retrieval with the same queries and eligible sources. On cases with an eligible true match, report precision and recall at 3 and 10 and mean reciprocal rank. Show a ranked example with a true duplicate and a hard negative. Report how often hard negatives rank in the top three or outrank the first true match. |
| **Resolution usefulness** | Select up to 20 displayed recommendations across High and Medium where available. Have two reviewers independently mark whether each recommendation addresses the ticket, states an action the analyst can take with the known prerequisites, and supports each action with the cited excerpt. Record each rating and its reason, review disagreements together, and report the denominators and a representative failure when observed. |
| **Confidence and fallback** | Check the expected outcome and reason for a strong match, weak evidence, no applicable evidence, conflicting fixes, critical ambiguity, and a version mismatch. Exercise all six design §10 reason codes, including validator rejection, provider failure, and an analyst decision that the ticket is unresolved. Record expected and observed outcomes. Insufficient or contradictory evidence must produce a handoff with no suggested fix. Count provider failures separately in the report. |
| **Traceability** | Run T1–T4, T6, and T7 from design §9 and mark T5 deferred. For each worked example, trace the classification to the recorded input fields, classifier version, and priority rule. Trace displayed candidates to source IDs and ranks in the frozen index and every recommended action to its source excerpt. Check masked exports and retain the citation chain. Save test results and sanitized run records. Record authentication and access filtering as future scope. |

Run a timed manual baseline on five matched pairs of fresh synthetic scenarios. Each participant handles one manual and one assisted trial from different pairs. Use the same source references and a ten-minute cap. Time each trial from ticket creation to confirmed resolution, including any work after escalation. Report mean MTTR, resolved and unresolved counts, and the observed difference. Label the result as a small timed synthetic exercise.

The original evaluator eligible_source_ids and expected outcomes assume standard-user access. For the unrestricted demo, derive separate offline relevance and applicability expectations over eligible sources without access filtering. Preserve the original answer key, report the benchmark policy, and report the restricted scenarios separately with access checks marked deferred. Keep answer-key information outside runtime inputs.

Include the frozen versions, sample sizes, observed errors, synthetic label assumptions, and risk that newly indexed fixes favor recommendations the system already makes. Also verify under-review articles, repeated submissions, and the review and reopen rules.

**Completion check.** The report contains results and supporting evidence for all five criteria, plus the FR-09 manual comparison. Fix failed fallback and implemented traceability checks before release, and rerun the affected acceptance cases. Keep the original holdout results and record any changes made after that run.

## Stage 6 · Release and rehearse

1. Deploy reviewed `main` and verify the shared URL, database persistence, environment configuration, and generation endpoint from a second device or fresh browser session.
2. Prepare three worked examples covering a High recommendation, an escalation, and a hard-negative look-alike case. Show the input, classification, retrieved candidates, and the outcome with source evidence or reason code. Use these examples to demonstrate the evaluation results during rehearsal.
3. Update the README with local setup, architecture, environment variable names, demo URL, verification results, contributions, and known limitations. Rehearse the demo so everyone can trace a ticket from intake through the recorded outcome.

**Completion check.** All five teammates can access and repeat the hosted demo. The prototype, report, examples, and README are ready for submission.
