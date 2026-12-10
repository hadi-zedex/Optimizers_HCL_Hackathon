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

## Worked examples from the live local rehearsal

| Ticket | Classification | Candidates and outcome |
| --- | --- | --- |
| Finance App 5.2, Production, FIN-SESSION-12, high impact, medium urgency | Application Failure / Login error after update, P2, 56% classifier score | TCK-002157 and KB-0001 were selected. Groq returned a Medium recommendation citing the procedure in TCK-002157 to clear the saved session and relaunch. The analyst confirmed the simulated outcome after recording the attempted step. |
| Same sign-in symptoms on version 0.1 | Application Failure / Login error after update, P2, 52% classifier score | TCK-000009, TCK-000015 and TCK-000008 were related. They did not establish a compatible fix. The system returned NO_EVIDENCE, with no action. |
| Broken monitor stand | Application Failure / Login error after update, 24% classifier score, priority unknown | TCK-001534, TCK-001531 and TCK-001548 were candidates. The taxonomy does not cover this hardware fault and the category prediction was wrong. The evidence gate returned NO_EVIDENCE, with no action. |

The separate holdout includes labeled different-root-cause cases. For example, the lightweight hybrid ranked designated look-alike TCK-002110 tenth for TCK-002505 and the gate still withheld a recommendation. The mismatch example in the live demo tests a different application version.

## Before sharing with panelists

Review and merge the combined integration, deploy the backend and Streamlit, verify PostgreSQL persistence and readiness after a restart, and open the public URL on a second device. The rehearsal is currently local and uses SQLite, TF-IDF plus BM25 and live Groq. BGE/Chroma was measured offline, and LangChain-to-Groq was verified separately. The production ticketing connector and authorization are outside the shared synthetic demo.
