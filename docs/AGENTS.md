# HCLTech Hackathon team instructions

## Team and purpose

The team consists of Vinayak Vinod, Vishnu C S, Arjun A P, Abdul Hadi, and Thanha Fathima. Abdul Hadi owns the GitHub repository and coordinates reviews and merges. A teammate reviews Hadi's changes.

Each member is evaluated individually at the design presentation and final demo. Keep individual contributions visible and help everyone understand the complete solution.

## Start with the problem statement

- On receiving the case, extract the goal, mandatory user stories, inputs, outputs, constraints, acceptance examples, assumptions, and questions for the panel.
- Wait for the team's direction before proposing or implementing the complete solution.
- Agree on the essential user story, component interfaces, and task owners before parallel implementation.
- Use the confirmed FastAPI, Streamlit, LangChain, Chroma, PostgreSQL, BGE-small embedding, and Groq generation stack. Hosting targets are Streamlit Community Cloud, Neon Free, and provisionally Render Free. See docs/implementation-plan.md for exact model IDs, masking, source documents, and Chroma recovery.
- Authentication, access selectors, and permission-based source filtering are future scope for the synthetic demo. Preserve access metadata and record T5 and the brief access requirement as deferred in evaluation.
- Agree and commit API schemas and example responses before frontend and backend implementation proceeds in parallel.
- Work on one agreed task at a time. Explain design choices and trade-offs in language the owner can defend.

## Git workflow

- Clone once per machine. Before a new task, check git status, update main with git pull --ff-only origin main, and create a descriptive task branch.
- Implement, run relevant checks, review the diff, commit relevant files, push the branch, and open a PR.
- Include the owner, requirement covered, checks actually run, and assumptions or limitations in the PR.
- Hadi coordinates merging reviewed, verified changes. Another teammate reviews Hadi's own PRs.
- After merging, verify main and the deployed flow. Pull updated main before the next task. Bring required main changes into an active branch deliberately and retest.
- Remind the user of the relevant next Git step as work progresses.
- Account for uncommitted work before switching branches. Obtain explicit authorization before discarding work or force pushing.
- Use the team's actual Git identity. Represent AI-assisted work honestly.
- Keep credentials out of commits. Commit example environment variable names when needed and configure secret values in the deployment platform.

## Explainable implementation

- Keep changes small and readable, reuse existing code, and avoid unrelated changes.
- Each owner reads the diff, runs their part, and explains its input, logic, output, failure cases, and integration.
- Distinguish checks performed from suggested checks. Record actual results.
- Keep the README and task ownership current as the solution evolves.
- Give each member a meaningful implementation deliverable and a speaking role at both checkpoints.
- Use short peer walkthroughs so everyone can trace one example across the whole application.

## Shared working demo

- Deliver a deployed working solution at one shared URL that all five members can open and demonstrate.
- Establish deployment early and verify the hosted frontend, backend, database, and external APIs used by the essential story.
- Check environment variables, deployed API URLs, allowed origins, access settings, and meaningful error feedback where applicable.
- Verify the demo from another member's device or a fresh browser session.
- Keep setup instructions, demo URL, test evidence, contributions, and known limitations accurate.

See [the team workflow](docs/team-workflow.md) for commands, parallel integration, and checkpoint preparation.
