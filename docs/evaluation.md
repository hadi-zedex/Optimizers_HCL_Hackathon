# Demo evaluation

## Queue-only panel build

The panel queue now uses the ten supplied CSV tickets without extra seed cases.
The current evidence gate also checks specific documented symptoms and can find
matching evidence missed by the initial ranking. Source version and environment
still have to match, and conflicting procedures still hand off.

Re-running the lightweight frozen holdout after the change allowed 67 of
124 expected nonrestricted recommendations before generation. Gate
outcomes across all 200 cases: recommend 67, NO_EVIDENCE 133.
The dense results below are the earlier comparison, before this change.
Manual MTTR and independent usefulness ratings still require analyst trials.

## Earlier lightweight baseline

The local offline run used dataset 1.0.0, the unchanged historical index, and TF-IDF plus BM25. It evaluated 200 held-out tickets. It did not call Groq or use human timings.

| Measure | Result |
| --- | ---: |
| Category accuracy | 96.5% (193/200) |
| Subcategory accuracy | 94.0% (188/200) |
| Priority accuracy | 100% (200/200) |
| Duplicate retrieval precision at 3, 140 eligible queries | 100% hybrid; 100% keyword-only |
| Duplicate retrieval recall at 10, 140 eligible queries | 36.6% hybrid; 36.2% keyword-only |
| Duplicate retrieval MRR at 10, 140 eligible queries | 1.00 for both |
| Applicability gate outcomes | 41 allowed generation; 159 returned NO_EVIDENCE |
| Gate agreement with reference, excluding 10 restricted cases | 87/190 |

Duplicate relevance means an eligible resolved historical ticket from the same labeled recurring cluster, excluding the designated look-alike. Cases without such a match were excluded from ranking averages. Of the 30 designated look-alikes, none appeared in the hybrid top three and two appeared in its top ten. These are synthetic corpus results. They do not establish production retrieval quality.

The gate allowed generation on 41 of 124 cases labeled suitable for a recommendation. It withheld a recommendation on the other 83 and returned NO_EVIDENCE for all 20 cases labeled AMBIGUOUS. The exact diagnostic requirement makes it conservative and the fallback reasons need improvement. Keep this holdout unchanged. Use the separate tuning set to improve coverage and then record a new evaluation run. The live Streamlit rehearsal separately verified a Groq recommendation, a version-mismatch handoff, a no-evidence handoff, and citation traceability. Independent usefulness ratings and restricted-access checks are still outstanding. The latter are deferred in the current demo scope.

From the repository root, run:

```powershell
.venv/Scripts/python.exe -m scripts.evaluate_demo --output .venv/holdout-results.json
```

The JSON contains per-class precision and recall, confusion matrices, ranks, and observed gates. The default run evaluates the lightweight retrieval mode used in the local rehearsal. Use `--retrieval bge` with the dense dependencies and the agreed model configuration before making claims about dense retrieval.

## BGE and Chroma rerun

The same 200 held-out tickets were evaluated with BAAI/bge-small-en-v1.5
revision `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`, Chroma, and BM25 on the same
frozen historical snapshot. Classification accuracy was unchanged.

| Dense hybrid measure | Dense result | Keyword-only reference |
| --- | ---: | ---: |
| Precision at 3 | 99.8% | 100% |
| Precision at 10 | 85.4% | 78.2% |
| Recall at 10 | 39.2% | 36.2% |
| MRR at 10 | 1.00 | 1.00 |

No designated look-alike appeared in the dense top ten across 30 hard-negative queries.
The gate allowed 45 of 124 expected recommendations and labeled the other 79
NO_EVIDENCE. It again assigned NO_EVIDENCE to all 20 ambiguous reference cases. It
agreed with 91 of 190 nonrestricted reference cases. The dense gains do not remove
the gate coverage and explanation gaps. This run stopped before generation.

See the [demo readiness review](demo-readiness.md) for the live integration checks
and the full requirement-by-requirement status.

## Mean time to resolve (MTTR)

The Streamlit metrics view reports the mean from ticket creation to the first analyst-confirmed resolution. It includes tickets resolved after a handoff, shows tickets without confirmation separately, and keeps recommendation latency separate. Untouched synthetic inbox previews do not count as submitted tickets. When a seeded item enters analysis, its demo creation time is set to the intake time. Real integrations should pass the original creation time from their ticketing system.

A manual-versus-assisted comparison still needs human timing. Run five matched pairs of fresh synthetic scenarios with comparable difficulty. Each teammate handles one manual and one assisted trial from different pairs, using the same permitted references and a ten-minute cap. Time from ticket creation through confirmed resolution, including work after escalation. Leave the resolution timestamp empty if the trial reaches the cap unresolved. Record both resolved and unresolved counts alongside each mean.

Record the results using the CSV header below. Use ISO 8601 timestamps with offsets.

```csv
pair_id,mode,started_at,resolved_at
```

Add `--trials path/to/trials.csv` to the evaluation command to calculate both means and the observed difference. The live dashboard measures workflow timing, while the trial comparison estimates the observed difference for this small exercise.
