# Panel demo readiness

Status: the integrated local Streamlit and FastAPI workflow passed with live Groq. The shared deployment, database recovery on the host, independent usefulness review, and manual MTTR experiment are pending.

## Functional requirements

| Requirement | Verified evidence | Remaining limit |
| --- | --- | --- |
| FR-01 Classification | Streamlit shows category, subcategory, classifier score and priority. The 200-ticket evaluation scored 96.5%, 94%, and 100% respectively. | A low-score prediction may be wrong. The monitor case below illustrates it. |
| FR-02 Similar tickets | Ranked candidates and versioned evidence are visible. The analyst successfully recorded a duplicate decision. BGE/Chroma and keyword-only retrieval were compared on 140 eligible held-out queries. | Synthetic relevance and a fixed historical index. |
| FR-03 Recommendations | Live Groq produced a cited Finance App action, copied into the draft and linked to an attempted action. The LangChain Groq provider also passed a separate structured-response check. | Applicability coverage is conservative. |
| FR-04 Traceability | Candidate IDs resolved to the indexed versions, the excerpt matched the stored procedure, and the UI showed the support reason. | Permission-aware traceability is deferred. |
| FR-05 Fallback | Version mismatch and missing evidence returned handoffs with no resolution steps. Automated checks cover conflicts, an unsupported instruction and unavailable generation. | In the dense holdout run, all 20 ambiguous labels fell back as NO_EVIDENCE, and 79 expected recommendations were withheld. |
| FR-06 Analyst feedback | Saving Useful through Streamlit persisted a suggestion-level rating in the audit. Candidates and suggestions both support Useful, Incorrect and Unresolved. | Independent human usefulness ratings are still required. |
| FR-07 Search and filters | The Streamlit source search was tested with exact text, application, category, status and date filters. Assignment group, environment and source type are also available. | Corpus uses synthetic metadata. |
| FR-08 Audit | An audit export contained the classification, index configuration, candidate ranks, cited recommendation, analyst feedback, linked action, duplicate decision and resolution. | Exports use the team's shared-access demo policy. |
| FR-09 MTTR | Created, displayed, and first-confirmed timestamps are recorded. The dashboard reports measured MTTR, unresolved counts and recommendation latency. | Five matched manual and assisted trial pairs are still required to claim a difference. |

## Evaluation criteria

| Criterion | Status and evidence |
| --- | --- |
| Classification quality | Measured for 200 held-out tickets. The evaluator exports confusion matrices and per-class precision and recall. |
| Duplicate retrieval quality | Measured against keyword-only retrieval. BGE/Chroma hybrid recall at 10 was 39.2% versus 36.2% keyword-only. No designated look-alike appeared in the dense top ten across the 30 hard-negative queries. |
| Resolution usefulness | One scripted live review and a citation validation passed. Two analysts still need to independently rate relevance, actionability and support on real recommendations from the frozen demo. |
| Confidence and fallback | Live and automated fallback checks passed for the tested scenarios. The held-out gate agreed with the reference on 91 of 190 nonrestricted scenarios in dense mode. Diagnostic coverage and ambiguity labeling need tuning. |
| Traceability | Verified citation membership, source text, candidate lookup, classification shape, unresolved handoffs without steps, and the audit chain. T5 access filtering is deferred. T7 High evidence was not exercised because this demo issued Medium. |

For the measured results, evaluator commands and the manual MTTR protocol, see [the evaluation report](evaluation.md). For the two-person review, give each analyst the same fresh run IDs. Have them independently mark whether the step matches the ticket, can be attempted with the known prerequisites, and is supported by the cited text. Record each verdict and its reason before comparing notes. Use the **Save feedback** and **Download audit JSON** controls to preserve evidence.

## Worked examples from the final queue

All ten supplied tickets were checked with live Groq on a separate database. The four expected recommendations were cited and the six expected handoffs contained no proposed steps.

| Ticket | Classification | Evidence and outcome |
| --- | --- | --- |
| TCK-002601 | Application Failure / Login error after update, P4 | Medium recommendation: clear the saved session from Finance App settings and relaunch the app (source TCK-000005). Related: TCK-000005, TCK-000010, TCK-000027. |
| TCK-002603 | Application Failure / Crash on launch, P4 | Medium recommendation: have Endpoint Support disable the affected optional plug-in via approved recovery settings (source TCK-000980). Related: TCK-000980, TCK-000975, TCK-000985. |
| TCK-002607 | Network / VPN connectivity, P4 | NO_EVIDENCE; no action was proposed. Related: TCK-000876, TCK-000894, TCK-000874. |

On the final lightweight holdout rerun the gate allowed 67 of 124 expected recommendations. The dense figures above are the earlier comparison.

## Before sharing with panelists

Review and merge the combined integration, deploy the backend and Streamlit, verify PostgreSQL persistence and readiness after a restart, and open the public URL on a second device. The rehearsal is currently local and uses SQLite, TF-IDF plus BM25 and live Groq. BGE/Chroma was measured offline, and LangChain-to-Groq was verified separately. The production ticketing connector and authorization are outside the shared synthetic demo.
