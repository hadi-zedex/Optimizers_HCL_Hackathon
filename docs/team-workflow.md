# Team workflow

## Before starting

Check the current branch and working tree. Coordinate shared files and interfaces with teammates. Clone once per machine using the README instructions.

## One task through Git

Start these commands from the repository folder after accounting for any uncommitted work.

```powershell
git status
git switch main
git pull --ff-only origin main
git switch -c feature/your-actual-task
```

Choose a descriptive branch name for the real task. Implement and run the relevant checks, then inspect the diff.

```powershell
git diff
git add path/to/changed-file
git diff --cached
git commit -m "Describe the completed change"
git push -u origin feature/your-actual-task
```

Replace the example path and branch name with your actual values. Stage each relevant file. Open a PR targeting main and describe the story, owner, behavior, actual verification, and limitations.

A teammate reviews the change and its evidence. Hadi coordinates merging. Another teammate reviews Hadi's PRs.

After the merge, verify main and the deployed flow. When the working tree is ready for the next task, update main and create a new branch.

```powershell
git switch main
git pull --ff-only origin main
```

For an active task that needs newly merged code, commit or otherwise account for local work, fetch origin, merge origin/main into the task branch, resolve conflicts with the relevant owners, and rerun affected checks. Ask for help if Git reports an unexpected state.

## Proposed ownership

These assignments are a discussion starting point. Confirm or exchange them after hearing the case and checking each person's comfort with the chosen stack.

| Member | Proposed primary deliverable | Concrete implementation contribution |
| --- | --- | --- |
| Vinayak Vinod | Core solution logic and scope coordination | Implement the essential algorithm or decision flow and explain its trade-offs |
| Vishnu C S | Input and data handling | Implement parsing, validation, and required transformations with representative fixtures |
| Arjun A P | User interface | Implement input, results, loading, and error interactions connected to the agreed interface |
| Abdul Hadi | Backend integration and deployment | Implement API or service boundaries, coordinate merges, and configure the hosted application |
| Thanha Fathima | Result explanation and verification | Implement result details or evidence display, focused acceptance checks, and a reproducible demo flow |

Adapt the deliverables to the case. For a single Streamlit application, split functions and modules around these responsibilities. For a separate frontend and backend, agree request and response examples before coding. Hadi can share deployment work with another owner if backend implementation becomes the bottleneck.

Every member owns code, verifies their contribution, reviews a teammate's work, and speaks at both checkpoints. Documentation and presentation are shared responsibilities.

## Keep parallel work connected

1. Agree on the essential story and write one input with its expected output.
2. Sketch the input-to-output flow. Agree field names, types, missing-value behavior, and error responses.
3. Divide work into small tasks and record the owner, expected result, affected files, and branch.
4. Assign one owner for shared entry points, dependency files, and schema changes. Coordinate edits to those files.
5. Merge an early complete path, then add the next mandatory behavior.
6. After meaningful merges, hold a brief walkthrough. Each person traces the example through the full application.

Temporary fixtures can help owners build in parallel. Replace integration placeholders with real behavior before claiming a user story works.

## Suggested day plan

All times use IST. Adjust these targets to the organisers' actual schedule.

| Time | Team activity |
| --- | --- |
| 09:00-09:45 | Check in and confirm squad arrangements |
| 09:45-11:00 | Capture the case, required outputs, and constraints. Ask clarification questions |
| 11:00-12:30 | Agree acceptance examples, essential story, interfaces, owners, and design trade-offs |
| 12:30-13:30 | Present the design with all five members speaking and record feedback |
| 13:30-14:30 | Build, integrate, and deploy the first essential story |
| 14:30-15:30 | Complete remaining priorities, verify edge cases, and update the README |
| 15:30-16:00 | Rehearse the shared demo and code walkthrough and resolve blocking defects |
| 16:00-about 18:00 | Demo and review according to the assigned slot |

## Shared deployment checklist

- [ ] A deployment owner and backup understand how to deploy and inspect logs.
- [ ] The chosen hosting service can access the repository.
- [ ] The production deployment corresponds to reviewed code on main.
- [ ] The essential story works with the hosted backend and services.
- [ ] Required environment variables are configured in the hosting platform.
- [ ] Each member can open the demo URL, with intended viewer access.
- [ ] Representative input and an important edge case have been tried from another device or fresh browser session.
- [ ] Shared data, session state, and reset behavior support repeated demonstrations.
- [ ] The README includes the URL, setup steps, actual checks, and known limitations.

## Prepare for both checkpoints

Each member should be ready to explain the problem, the complete data flow, their own code, one design choice, an edge case, and feedback they acted on.

At the design presentation, show the target user, essential story, approach, interfaces, trade-offs, ownership, and verification plan. At the final demo, run the story, show the result and relevant code, identify contributions, and explain limitations honestly.

For AI-assisted work, describe what the tool suggested and how the owner checked or changed it. Be ready to trace the logic without relying on the chat transcript.
