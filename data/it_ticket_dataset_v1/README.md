# Synthetic IT Ticket Dataset v1.0.0

One fictional organization's internal IT help desk. The records cover Finance, HR,
Operations, Sales, Engineering, and Customer Support. Names, apps and ticket
histories are synthetic. Dates use ISO 8601 with the Asia/Kolkata UTC offset.

| File | Rows | Use |
| --- | ---: | --- |
| historical_tickets.csv | 2,300 | Historical database |
| tuning_tickets.csv | 100 | Tuning inputs only |
| evaluation_tickets.csv | 200 | Final evaluation inputs only |
| demo_tickets.csv | 10 | Live demonstration inputs only |
| knowledge_articles.csv | 27 | 25 approved and 2 under review |

For recommendation retrieval, use historical rows with status Resolved and
approved articles. Apply the analyst's access filter before ranking, display,
or model input. Treat records marked Reopened as pending review. The full
history includes incomplete notes and non-resolved records for database and
audit use. An approved article can still be restricted. Drop related_clusters
from runtime model context, search text and exports. It is carried as reference
metadata per the documentation.

The tuning, evaluation and demo rows use status Unresolved at intake, with
blank first_response_at, resolved_at and resolution_notes. Category and
subcategory are empty placeholders for workflow predictions. A ticket marked
Reopened in the historical database retains its original resolution time.
Keep recommendation and analyst-confirmed outcome events in the application's
audit store. Synthetic historical timings do not constitute a measured
manual-versus-assisted MTTR comparison.

See the separate evaluator package for expected answers and reproduction.
