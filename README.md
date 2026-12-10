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

**Run the integrated React demo** on the `demo/react` branch. FastAPI serves Thanha's built Ticket Desk and the backend API at one address. The guide includes installation, a sample ticket, a handoff case, and the live browser check. [React demo guide](docs/react-demo.md)

The project is an IT Ticket Analysis and Resolution Assistant. The FastAPI backend implements the v1 ticket workflow, and the React/Vite Ticket Desk includes a standalone demo and API adapter. Shared deployment and final evaluation are pending. [Backend setup](docs/backend.md) · [Frontend setup](frontend/README.md)

This branch uses FastAPI and React with LangChain, Chroma and BAAI/bge-small-en-v1.5 embeddings on CPU. Generation uses Groq openai/gpt-oss-120b when a server-side key is supplied. SQLite persists local demo data. A PostgreSQL connection can be configured for a shared instance.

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
| Implemented user stories and acceptance examples | [Backend workflow and local examples](docs/backend.md) |
| Approach and trade-offs | Fixed hybrid RAG pipeline with evidence gate and output validation |
| Prerequisites, dependency installation, and run commands | [Backend setup](docs/backend.md) |
| Required environment variables | [Example environment file](.env.example) |
| Shared deployed demo URL | Pending deployment |
| Verification steps and actual results | [Backend checks](docs/backend.md) |
| Individual contributions and PRs | Vinayak Vinod owns the backend implementation and local API checks |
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
