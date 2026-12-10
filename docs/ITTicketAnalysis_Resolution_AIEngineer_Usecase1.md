**HCLTech | Future Ready AI Engineer Hackathon**

**Intelligent IT Ticket Analysis and Resolution Assistant**

*Problem Statement and Participant Brief*

| **Use case** | Intelligent IT Ticket Analysis and Resolution Assistant |
| --- | --- |
| **Industry** | Enterprise IT / Service Management |

# 1. Problem Statement

Enterprise IT support systems receive large volumes of tickets involving access issues, application failures, configuration problems and recurring incidents. Manual classification, duplicate detection and resolution lookup increase handling time and can lead to inconsistent outcomes, directly driving up Mean Time to Resolve (MTTR), a critical service management measure.

Build an assistant that analyzes incoming tickets, identifies similar historical cases and recommends an evidence-backed resolution that a support analyst can review and act on, with the goal of measurably reducing MTTR.

# 2. Functional Requirements

| **ID** | **Capability** | **Requirement** |
| --- | --- | --- |
| **FR-01** | Ticket classification | Assign a category, subcategory, priority or intent using a defined taxonomy, and expose a confidence score. |
| **FR-02** | Duplicate and similarity detection | Retrieve and rank similar historical tickets using title, description, symptoms, affected service and available metadata. |
| **FR-03** | Resolution recommendation | Recommend one or more likely resolution paths based on resolved historical cases or approved knowledge. |
| **FR-04** | Evidence and traceability | Show the source ticket or knowledge reference, relevant excerpt and reason each item supports the recommendation. |
| **FR-05** | Confidence and fallback | Flag low-confidence results, avoid unsupported conclusions and provide a clear human-review or escalation path. |
| **FR-06** | Analyst feedback | Allow the reviewer to mark a match or recommendation as useful, incorrect or unresolved. |
| **FR-07** | Search and filtering | Support filters such as application, category, date, status, assignment group or environment where the seed data permits. |
| **FR-08** | Audit-friendly output | Capture the input, predicted classification, retrieved evidence, recommendation and reviewer decision for evaluation. |
| **FR-09** | MTTR measurement | Capture ticket creation, recommendation and resolution timestamps to calculate Mean Time to Resolve (MTTR), and report MTTR with the assistant against a manual-handling baseline. |

# 3. Expected Submission

- **Working prototype:** A usable ticket-analysis interface or API that demonstrates the end-to-end flow on the supplied or candidate-created sample data.

- **Evaluation report:** A concise report describing the dataset, evaluation method, results, observed errors and known limitations.

- **Evidence-backed examples:** At least three worked examples showing the input ticket, classification, similar cases, recommended resolution and source evidence.

- **Technical documentation:** A README with setup and run instructions, architecture summary, key assumptions and design trade-offs.

# 4. Evaluation Guidance

| **Dimension** | **What good looks like** |
| --- | --- |
| **Classification quality** | Evaluate category, subcategory and priority predictions against labelled tickets, including confusion between operationally important classes. |
| **Duplicate retrieval quality** | Measure whether genuinely related historical tickets appear near the top of the ranked results and distinguish them from superficial keyword matches. |
| **Resolution usefulness** | Use analyst review to assess whether the recommended resolution is relevant, actionable and supported by source evidence. |
| **Confidence and fallback** | Verify that weak or contradictory evidence results in a low-confidence response, clarification request or human escalation. |
| **Traceability** | Confirm that classifications, duplicate candidates and recommendations can be traced to ticket fields or approved knowledge sources. |

# 5. Scope Boundaries

- The solution should analyze and recommend; automatic closure, privileged remediation and production ITSM changes are outside the minimum scope.

- The candidate may use rules, machine learning, semantic retrieval or GenAI, provided the result is explainable and evidence-backed.

- Synthetic or de-identified ticket data may be used, and any generated labels or assumptions must be clearly identified.

- Sensitive ticket content and access restrictions must be respected in retrieval, display and exported results.

## Team demo implementation note

The brief above preserves the organizer requirements. The team has moved authentication, access selectors, and permission-based source filtering to future scope. The demo uses shared access to synthetic records. Record the resulting access-restriction gap and deferred T5 in the evaluation report. FR-07 metadata search filters remain in scope.

The selected implementation uses FastAPI, Streamlit, LangChain, Chroma, PostgreSQL, BAAI/bge-small-en-v1.5 embeddings, and Groq openai/gpt-oss-120b generation. Free hosting targets are Streamlit Community Cloud, Neon Free, and provisionally Render Free. See [the implementation plan](implementation-plan.md) for recovery, masking, API agreement, and evaluation steps.
