# API contract for the IT Ticket Assistant

This is the v1 implementation baseline for the Streamlit and FastAPI demo. The OpenAPI file defines every request, response, query parameter, and error body. Its `components.examples` contains ready-to-use JSON fixtures for frontend development and backend verification. Example IDs represent synthetic scenarios and can be reset between mock runs. [OpenAPI and fixtures](openapi.json)

## Endpoints

Application routes use `/api/v1`. The table lists paths relative to that prefix. The examples named below are keys under `components.examples`.

| Method and path | Success | Behavior and fixtures |
| --- | --- | --- |
| `GET /queue` | `200` | List incoming demo tickets and existing analyst tickets. Supports search, status, and pagination. |
| `POST /queue/{queue_id}/analysis` | `202` | Accept an incoming demo ticket and return its one analysis run. Repeated requests return the same ticket and run. |
| `POST /tickets` | `202` | Validate and mask intake, create a ticket and queue one analysis run. Return `ticket_id`, `run_id`, and `run_url`, with the run URL also in `Location`. Use `submitTicket` and `accepted`. |
| `GET /tickets/{ticket_id}` | `200` | Return the current ticket lifecycle state, the original run ID, timestamps, confirmed duplicate, and latest handoff. Use `ticket`, `resolvedTicket`, or `reopenedTicket`. |
| `GET /runs/{run_id}` | `200` | Poll analysis and read the result. Use `pending`, `recommendation`, `escalation`, `generationUnavailable`, and `failedRun`. |
| `PUT /runs/{run_id}/display` | `200` | Acknowledge that the UI rendered a recommendation. Return the first recorded `recommendation_at`. Use `displayReceipt`. |
| `GET /sources` | `200` | Browse or search masked sources and apply metadata filters. Use `sources`. |
| `GET /sources/{source_id}` | `200` | Read masked source text and citation material. Pass the run's `index_version` for a candidate or citation link. Use `sourceDetail`. |
| `POST /runs/{run_id}/feedback` | `201` | Record `useful`, `incorrect`, or `unresolved` for a displayed candidate or suggestion. Use `feedbackInput` and `feedbackRecorded`. |
| `PUT /tickets/{ticket_id}/duplicate` | `200` | Confirm a historical ticket candidate as a duplicate, or clear the confirmation with `source_id: null`. Use `duplicateInput` and `duplicateConfirmed`. |
| `POST /tickets/{ticket_id}/actions` | `201` | Record an attempted action and its outcome. Use `actionInput` and `actionRecorded`. |
| `POST /tickets/{ticket_id}/resolution` | `200` | Confirm resolution or record an analyst handoff. Use `resolutionInput`, `resolvedTicket`, and `analystEscalatedTicket`. |
| `POST /tickets/{ticket_id}/reopen` | `200` | Reopen a resolved ticket. Use `reopenInput` and `reopenedTicket`. |
| `GET /reviews` | `200` | List review records. The default filter shows pending reviews. Use `reviews`. |
| `GET /reviews/{review_id}` | `200` | Return the review, decision, and index publication status. Use `review` and `reviewApproved`. |
| `PUT /reviews/{review_id}/decision` | `200` | Approve or reject a proposed index entry. Use `reviewDecision` and `reviewApproved`. |
| `GET /runs/{run_id}/audit` | `200` | Return the masked intake, original analysis outcome, configuration, retrieval trace, analyst interactions, review records, and events. Use `audit`. |
| `POST /runs/{run_id}/exports` | `201` | Return a masked JSON snapshot with an export ID, operator label, and timestamp. Streamlit can offer the response as a download. Use `exportInput` and `exported`. |
| `GET /metrics` | `200` | Read demo workflow counts and durations. Use `metrics`. |

`GET /healthz` checks process liveness. `GET /readyz` returns the active index version when the backend can reach PostgreSQL and retrieval is ready. It returns `503` while a required dependency is unavailable or Chroma is being restored. Groq availability is handled per analysis run. The corresponding examples are `health`, `readiness`, and `serviceNotReady`.

## Shared ticket queue

`GET /queue` returns existing tickets and synthetic inbox entries. An incoming entry has status
`awaiting_analysis` and no `ticket_id`. Reading or previewing it does not queue analysis. Start
analysis explicitly with `POST /queue/{queue_id}/analysis` and an idempotency key. The backend creates
the ticket, reserves its queue mapping, and enqueues the run in one transaction. Repeat requests
reuse the existing IDs even when the key changes. Existing tickets are opened through their
`ticket_id`. Synthetic inbox tickets get a creation timestamp when accepted for processing.

## Intake, polling, and rendering

Send `title` and `description` plus known context. Trim strings and reject whitespace-only required fields. Optional scalar fields can be omitted or `null`. Supply arrays as arrays and omit them or send `[]` when their contents are unknown. The API rejects unknown fields and validates field types and sizes. It returns normalized values in the ticket response and masks text before analysis, storage, or display. `impact` and `urgency` use `low`, `medium`, and `high`. Missing either produces `unknown` priority with a review reason. The classification score is separate from the evidence strength shown on a recommendation.

IDs are opaque strings. All timestamps use RFC 3339 with an offset, and API responses use UTC. The server sets `received_at`. Use the original `created_at` when provided and reject dates later than receipt. When the caller omits it, copy `received_at`.

The backend saves the masked ticket and enqueues its analysis atomically before returning `202`. Streamlit polls the returned `run_url` about every two seconds while the response is `queued` or `running`. If polling is interrupted, preserve the run ID and resume the same run. Polling and page refreshes are read-only. Render `recommended`, `escalated`, or `failed` as terminal outcomes.

For a recommendation, show classification, related candidates, strength and rationale, suggestions, and citations. Each action has at least one citation pointing to a candidate and an excerpt from that version of the source. Hold links to the run's `index_version`. Acknowledge display once the UI renders the recommendation. The server stores the first acknowledgement time, and repeated acknowledgements return that time. A run without an acknowledgement has `recommendation_at: null`.

Escalated runs have a deterministic handoff and no recommendation steps. `NO_EVIDENCE`, `AMBIGUOUS`, `CONFLICT`, and `VALIDATION_FAIL` use the same result shape. `GENERATION_UNAVAILABLE` also returns `200` with run status `escalated` and available evidence so the UI can show the outage and the handoff. A terminal processing failure outside those domain outcomes uses `failed` with a safe error message. A `503` describes temporary API or service readiness and can be retried.

Only one generation attempt is permitted for a ticket. Reserve that attempt durably before calling Groq. If a worker stops before reservation, processing can resume. If reservation exists and its result was lost, recover with a `GENERATION_UNAVAILABLE` handoff. Persist terminal run results, handoffs, and corresponding ticket changes together. Terminal analysis status stays fixed while the analyst works on the ticket.

## Source search and ticket actions

- Search supports `q`, `source_type`, `application`, `category`, `created_from`, `created_to`, `status`, `assignment_group`, `environment`, and `index_version`. Combine filters with AND. Match text filters and metadata case-insensitively. The date range starts inclusively and ends exclusively. Reject inverted or empty ranges. A date filter excludes rows with absent source dates. Results use keyword relevance when `q` is present, then newest date first with null dates last, then `source_id` ascending. `limit` defaults to 20 and is capped at 100. `offset` defaults to zero. `total` counts matches before pagination, and an empty page has `items: []`.
- Browse history can include non-resolved tickets for inspection. Resolution analysis uses resolved historical tickets, approved knowledge articles, and eligible reviewed additions. Ingestion, retrieval, and source detail preserve versioned masked evidence. Keep held-out rows, evaluator labels, and cluster IDs outside the runtime evidence corpus. For results and audit, keep earlier source versions readable after a new version is published.
- Each ticket starts `open`. An analysis handoff or an analyst `unresolved` decision sets it `escalated`. A `resolved` decision can close an `open`, `escalated`, or `reopened` ticket. Require a terminal run before a resolution decision. Preserve the first `resolved_at` for MTTR even after reopening and re-resolving. The ticket's current status expresses whether it is presently resolved. Reopen is allowed from `resolved` and appends a server timestamp. It keeps the original analysis and citation history.
- Feedback references a candidate by `source_id` or a suggestion by `suggestion_id` from the run. The duplicate confirmation accepts a displayed historical or reviewed ticket candidate. When all three of `run_id`, `suggestion_id`, and `step_id` are supplied for an action, verify that they belong together and to the same ticket. With all three omitted or null, the action is a manual attempt. Keep every recorded action and its outcome in audit.
- An `unresolved` decision creates a ticket-level `ANALYST_NOT_RESOLVED` handoff that includes attempted actions. Read it from `latest_handoff`. Keep the original run result stable for evaluation. Feedback and display acknowledgements do not change ticket status.
- After confirmed resolution, queue one review for that resolution cycle if an attempted action is linked to a suggested step. Sort the queue by `created_at` and then `review_id` ascending. Compare trimmed, case-insensitive reviewer and resolver labels and reject a match. These labels are self-declared for the demo. Repeating the same decision returns the stored review. A conflicting second decision returns `409`.
- Approval records `index_publication: pending` until a new index version is ready, then records `published` and `published_index_version`. Rejection records `not_applicable`. Keep the evaluation index frozen until the evaluation finishes. Reopening cancels outstanding reviews for that resolution cycle and removes a previously approved entry from eligibility for future recommendation runs until a new review. Preserve frozen evaluation snapshots and the source versions cited by earlier runs.

## Errors and retry behavior

All errors except framework-generated documentation responses use `{ "error": { "code": "...", "message": "...", "fields": [], "retryable": false } }`. Normalize FastAPI request validation to this shape. For field errors, return the field name or dotted path and a short message. Streamlit displays the safe message, maps field errors to inputs, and keeps entered values for correction.

| HTTP | Use |
| --- | --- |
| `404` | Ticket, run, review, source, or requested index version is absent. |
| `409` | Write conflicts with current state or an idempotency key belongs to a different normalized payload. |
| `422` | Invalid body, path, query, missing idempotency key, or invalid cross-reference among action fields. |
| `503` | Required backend capability is temporarily unavailable. Honor `Retry-After` when supplied. |
| `500` | Unexpected error before a safe domain response is available. |

All POST routes require `Idempotency-Key`. The client creates it once per user action and keeps it through refreshes and network retries. Scope persistence to method, route including resource IDs, and key. Compare normalized validated request bodies. Replaying the same request returns the original status and body, with no new analysis, feedback, action, state transition, or export. Return `409 IDEMPOTENCY_CONFLICT` for a different request with the same key. Store successful writes and their replay records atomically. Retry transient or lost responses with the same key. Use a new key only for a new action or corrected request. The PUT operations are naturally idempotent for repeated identical requests.

## Audit and evaluation metrics

Audit snapshots record intake, classifications, retrieval ranks, gate reasons, validation outcomes, and analyst activity. Use `events` in ascending timestamp and event ID order. The retrieval trace can include candidates that did not make the final three. Mask all human-entered text using the agreed rules. The current demo uses shared synthetic data and defers authentication, access selectors, permission-based filtering, and T5. Access metadata remains available for future enforcement. [Current demo scope](implementation-plan.md)

Metrics cover submitted demo tickets, selected by `created_from` and `created_to` with the same bounds as search. Include tickets without a confirmed resolution in their own count. MTTR averages `resolved_at - created_at` across tickets with a first confirmed resolution. Mean recommendation latency averages `recommendation_at - received_at` across displayed recommendations. Return `null` for a mean with no observations. First-touch resolved counts tickets that reached their first resolution before any escalation. Reopen counts distinct tickets with one or more reopen events. Escalation counts handoff events by reason, including operational failures under `GENERATION_UNAVAILABLE`. Suggestion feedback counts recorded suggestion feedback by label. The manual MTTR comparison remains an offline evaluation activity.

## Parallel development and first integration

1. Both teams review this document and the OpenAPI diff. Agree which mock responses and status branches Streamlit will render for the first demo. Begin with submission, polling, display acknowledgement, and source detail.
2. The frontend loads examples by name from `components.examples[name].value`. It can start with `accepted` → `pending` → `recommendation` → `displayReceipt`. Exercise the equivalent escalation, provider outage, and invalid-input cases with the matching fixtures. Keep the same API-client methods when switching to the real backend URL.
3. The backend implements the schemas and paths in FastAPI. Compare the served `/openapi.json` with the checked-in contract for route, status, field, and type compatibility. Cover submission replay, polling, provider failure, evidence citations, and first-display timing in the first integration. Add analyst, review, export, and reporting routes in subsequent slices against the same contract.
4. Integrate one live recommendation and one live handoff early. Then verify action logging, resolution and reopening, review, and metrics. Update the OpenAPI contract and fixtures in the same PR whenever a public request or response changes. [Implementation stages](implementation-plan.md) · [Evaluation criteria](Evaluation_criteria.md)
