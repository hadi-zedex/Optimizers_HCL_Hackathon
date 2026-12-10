# Evaluator materials v1.0.0

Keep this package outside the search index, application input, and prompt context.

- answer_key.csv has one row per ticket or article. Use label_reviewed for
  scoring. On held-out tickets, eligible_source_ids lists version-compatible,
  access-eligible, actionable sources from the fixed database for a standard
  access analyst. For restricted cases, compare a standard run with an
  authorized analyst run using the appropriate assignment group.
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
