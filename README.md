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

The project is an IT Ticket Analysis and Resolution Assistant. The design, synthetic datasets, evaluation criteria, and implementation plan are present. `frontend/` contains Vishnu's Streamlit analyst interface and Thanha's React/Vite Ticket Desk demo. Both use the v1 API contract. [Run either frontend](frontend/README.md). Backend integration and shared deployment are pending.

Use FastAPI and Streamlit with LangChain, Chroma, and PostgreSQL. Embeddings use BAAI/bge-small-en-v1.5 on backend CPU. Generation uses Groq free-plan openai/gpt-oss-120b. Streamlit Community Cloud and Neon Free are selected. Render Free is provisional pending a memory and restart test. PostgreSQL retains source records, embeddings, and index versions to restore Chroma after restart. All services must stay within free allowances.

Use one document per source with token-length checks and section splitting when needed. Mask structured reporter names, email addresses, and phone numbers before analysis and indexing, preserving technical context and citation consistency. Authentication, access selectors, and permission-based source filtering are future scope. The demo uses shared access to synthetic sources, with T5 and the brief's access-restriction requirement recorded as deferred.

Agree the API contract and shared JSON examples first, then implement frontend and backend in parallel and integrate early. See [the implementation plan](docs/implementation-plan.md), [the current design](docs/documentation_v1_mttr_end_to_end.md), and [evaluation coverage](docs/Evaluation_criteria.md).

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
| Implemented user stories and acceptance examples | Streamlit analyst flow with the 10 CSV demo tickets and React/Vite Ticket Desk demo; backend integration pending |
| Approach and trade-offs | Fixed hybrid RAG pipeline with evidence gate and output validation |
| Prerequisites, dependency installation, and run commands | See [frontend setup](frontend/README.md) for Streamlit and React commands |
| Required environment variables | Optional `TICKET_API_BASE_URL` for Streamlit and `VITE_API_BASE_URL` for React live FastAPI modes |
| Shared deployed demo URL | Pending deployment |
| Verification steps and actual results | Pending implementation |
| Individual contributions and PRs | Vishnu: Streamlit frontend; Thanha: React/Vite frontend. Record remaining tasks as they land. |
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
