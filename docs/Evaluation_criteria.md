# 4. Evaluation Guidance

| **Dimension** | **What good looks like** |
| --- | --- |
| **Classification quality** | Evaluate category, subcategory and priority predictions against labelled tickets, including confusion between operationally important classes. |
| **Duplicate retrieval quality** | Measure whether genuinely related historical tickets appear near the top of the ranked results and distinguish them from superficial keyword matches. |
| **Resolution usefulness** | Use analyst review to assess whether the recommended resolution is relevant, actionable and supported by source evidence. |
| **Confidence and fallback** | Verify that weak or contradictory evidence results in a low-confidence response, clarification request or human escalation. |
| **Traceability** | Confirm that classifications, duplicate candidates and recommendations can be traced to ticket fields or approved knowledge sources. |

## Current demo coverage

Deliver evidence for each of the five dimensions above using the detailed checks in [Stage 5 of the implementation plan](implementation-plan.md#stage-5--evaluate-the-frozen-build). Classification and priority are scored against reviewed labels and the priority matrix. Compare hybrid retrieval against keyword-only rankings and inspect hard negatives. Two reviewers assess recommendation relevance, actionability, and source support. Verify fallback outcomes and preserve the input-to-citation audit chain.

Authentication, access selectors, and permission-based filtering are future scope. Run T1 through T4, T6, and T7 and mark T5 deferred. Report the access-restriction gap explicitly. The original evaluator package assumes standard-user access, so prepare separate offline expectations for the shared-access demo while preserving the original answer key. Report affected restricted scenarios separately.

Use the selected LangChain pipeline with Chroma, BGE-small embeddings, and Groq generation. Freeze model, prompt, classifier, index, and retrieval settings before evaluation. Include the manual-versus-assisted MTTR exercise and free-tier operational failures in the report. See the [evaluation report](evaluation.md) for measured classification and retrieval results, and the [demo readiness review](demo-readiness.md) for verified and outstanding checks.
