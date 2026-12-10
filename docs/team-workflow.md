# Team workflow

## Start a task

Account for existing changes, coordinate shared files and interfaces, and update main before creating a task branch.

```powershell
git status
git switch main
git pull --ff-only origin main
git switch -c feature/your-actual-task
```

Implement the task and run the relevant checks. Inspect the diff before staging and committing.

```powershell
git diff
git add path/to/changed-file
git diff --cached
git commit -m "Describe the completed change"
git push -u origin feature/your-actual-task
```

Open a PR targeting main with the requirement, owner, behavior, verification, and limitations. A teammate reviews the change and its evidence. Hadi coordinates merging, while another teammate reviews Hadi's PRs.

After merging, verify main and the deployed flow. Update main before the next task. For active work that needs newly merged code, bring the changes into the task branch deliberately and rerun affected checks.

```powershell
git switch main
git pull --ff-only origin main
```

## Keep parallel work connected

1. Agree on the essential story and one acceptance example.
2. Define the input-to-output flow, field names, types, missing-value behavior, and error responses.
3. Divide work into small tasks with an owner and affected files.
4. Assign one owner for shared entry points, dependencies, and schema changes.
5. Integrate and verify the essential story early, then add remaining mandatory behavior.
6. Hold short walkthroughs so each member can trace an example through the application.

Agree and commit the FastAPI OpenAPI contract and JSON fixtures before parallel frontend and backend work. Include request and response fields, IDs, timestamps, missing values, errors, run statuses, and idempotent submission. Streamlit can develop against the fixtures while FastAPI implements the same contract. Integrate a real submission and result early and coordinate contract changes.

Use the stack and free hosting choices in [the implementation plan](implementation-plan.md). Authentication, access selectors, and permission-based filtering are future scope. Preserve source metadata and report T5 as deferred. Task assignments follow team agreement.

Temporary fixtures support parallel work. Replace them with real behavior before a story is complete.

## Deployment

- Maintain a deployment owner and backup who can deploy and inspect logs.
- Verify that the deployment uses reviewed code on main.
- Configure required environment variables and allowed origins in the hosting platform.
- Verify the hosted frontend, backend, database, and external services used by the essential story.
- Ensure every member can open the demo URL and test one representative input and one edge case.
- Keep setup instructions, the demo URL, verification results, contributions, and known limitations current in the README.

## Presentations and demo

Each member should be able to explain the problem, complete data flow, their own code, one design choice, an edge case, and changes made from feedback.

For the design presentation, cover the target user, essential story, approach, interfaces, trade-offs, ownership, and verification plan. For the final demo, run the story and explain the result, relevant code, contributions, and limitations.

For AI-assisted work, explain what was suggested and how the owner verified or changed it.
