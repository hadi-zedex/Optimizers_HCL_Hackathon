# Evaluator materials v1.0.0

Keep evaluator fields outside runtime search, application input, and prompt context. Offline classifier training may join historical ticket IDs to historical label_reviewed values. Held-out labels are reserved for evaluation.

- answer_key.csv has one row per ticket or article. Use label_reviewed for
  scoring. On held-out tickets, eligible_source_ids lists version-compatible,
  access-eligible, actionable sources from the fixed database for a standard
  access analyst. These are the original benchmark expectations. The current
  demo defers access enforcement and uses shared access to loaded sources.
- generation_manifest.json records the seed, counts, distribution, file hashes,
  and data validation checks.
- review_sample.csv is a reproducible 131-ticket sample for realism review.
- generate_dataset.py, recurring_cases.psv, ordinary_cases.psv, scopes.json and paraphrases.psv
  reproduce both packages. With Python 3.10 or newer and no external
  dependencies, run: python generate_dataset.py --output generated

The 60 recurring root causes were authored first. The 300 historical
ordinary cases use distinct internal items with a consistent intervention
and verification check. Some text patterns repeat because this is a
synthetic scenario dataset. The validation checks confirm data properties.
They are independent of measured application performance or analyst utility.

## Evaluation for the current demo

Preserve the original answer key. Derive separate offline relevance and applicability expectations using source status, root-cause labels, application/version, and actionable evidence under shared demo access. Report restricted scenarios separately and mark T5 deferred. Authentication, access selectors, and permission-based filtering are future scope. Run T1 through T4, T6, and T7 and report the access-restriction gap.

Score classification and priority, compare hybrid retrieval with keyword-only, review usefulness with two reviewers, and test fallback reasons. Add dedicated fixtures for escalation paths absent from the dataset. Save the frozen configuration and original results, including the LangChain pipeline, BGE-small embedding revision, Chroma index version, and Groq generation model. Use a separate timed manual baseline for MTTR. See [the implementation plan](../../docs/implementation-plan.md).

The generator and ZIPs preserve the original package. Regeneration restores their original documentation, which should be reconciled with current application notes.
