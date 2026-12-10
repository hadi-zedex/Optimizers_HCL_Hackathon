# Optimizers HCLTech Hackathon

Team workspace for the HCLTech Hackathon on 10 December 2026.

## Team

- Vinayak Vinod
- Vishnu C S
- Arjun A P
- Abdul Hadi
- Thanha Fathima

Abdul Hadi owns the repository and coordinates reviews and merges.

## Current status

The project is an IT Ticket Analysis and Resolution Assistant. The panel demo uses Vishnu's Streamlit interface with the FastAPI backend. Thanha's React/Vite Ticket Desk remains available as a separate prototype. Shared deployment and final evaluation are pending.

Use FastAPI and Streamlit with LangChain, Chroma, and PostgreSQL. Embeddings use BAAI/bge-small-en-v1.5 on backend CPU. Generation uses Groq free-plan openai/gpt-oss-120b. Streamlit Community Cloud and Neon Free are selected. Render Free is provisional pending a memory and restart test. PostgreSQL retains source records, embeddings, and index versions to restore Chroma after restart. All services must stay within free allowances.

Use one document per source with token-length checks and section splitting when needed. Mask structured reporter names, email addresses, and phone numbers before analysis and indexing, preserving technical context and citation consistency. Authentication, access selectors, and permission-based source filtering are future scope. The demo uses shared access to synthetic sources, with T5 and the brief's access-restriction requirement recorded as deferred.

The frontend can run against a local backend or the shared OpenAPI examples. See [the backend run guide](docs/backend.md), [the API contract](docs/api-contract.md), and [evaluation coverage](docs/Evaluation_criteria.md).

## Working together

Read [AGENTS.md](AGENTS.md) for coding-agent instructions and [the team workflow](docs/team-workflow.md) for Git commands, integration, and demo preparation.

Clone once per machine.

```powershell
git clone https://github.com/hadi-zedex/Optimizers_HCL_Hackathon.git
cd Optimizers_HCL_Hackathon
```

For each task, update main, create a task branch, implement and verify the change, commit, push, and open a pull request. Hadi coordinates review and merge. A teammate reviews Hadi's work.

## Final submission information

Complete this section as implementation progresses.

| Item | Status |
| --- | --- |
| Problem and target user | IT ticket recommendation for support analysts |
| Implemented user stories and acceptance examples | [Streamlit panel walkthrough](frontend/README.md#panel-rehearsal) |
| Approach and trade-offs | Hybrid retrieval, an applicability gate, and source validation |
| Prerequisites, dependency installation, and run commands | [Streamlit setup](frontend/README.md) and [backend setup](docs/backend.md) |
| Required environment variables | [Backend environment example](.env.example) and [frontend environment example](frontend/.env.example) |
| Shared deployed demo URL | Pending deployment |
| Verification steps and actual results | [Live Streamlit rehearsal](frontend/README.md#panel-rehearsal) and [holdout evaluation and MTTR protocol](docs/evaluation.md) |
| Individual contributions and PRs | Vishnu C S: Streamlit; Thanha Fathima: React/Vite; Vinayak Vinod: FastAPI and local integration checks |
| Known limitations | Authentication and access filtering deferred, free hosting feasibility pending |

The final demo must work at a shared URL accessible to every team member. Verify the complete hosted flow with representative input before the review.

## Repository layout

| Path | Intended contents |
| --- | --- |
| src/ | Application implementation |
| tests/ | Relevant automated checks |
| data/ | Permitted sample data and fixtures |
| docs/ | Workflow, design decisions, and demo notes |
| assets/ | Application and presentation assets |
| scripts/ | Useful project commands |

Keep credentials out of Git. Configure actual secrets in the deployment platform and document variable names in an example environment file when integrations are chosen.
