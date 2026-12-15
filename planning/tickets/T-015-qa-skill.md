---
id: T-015
title: "QA skill: Claude runs the manual QA checks"
milestone: M1
status: todo
blocked_by: [T-006]
---

## Goal
A post-review QA step that Claude runs itself: start the app, work through the ticket's `## Manual QA`
checklist in a real browser and against the API, and report what passed and failed with evidence. The user
still decides on anything that needs judgment (does it look right?). Replaces most of the manual checking in
workflow step 5 (see CLAUDE.md), so the user's part shrinks to reviewing the QA report and screenshots.

## Scope
- `.claude/skills/qa/SKILL.md`, invoked as `/qa` (argument: PR number or nothing for the current branch):
  - Read the ticket's `## Manual QA` checklist. Missing: write one first, from the diff and the ticket.
  - Start the stack in the background on its own ports and a temp DB (`BLOG_AGG_DATABASE_URL`), so it never
    touches the user's `data/app.db` or the dev servers they have running. Run migrations. Stop everything at
    the end.
  - API checks: `curl` the endpoints, assert status codes and response shape.
  - UI checks: drive a browser, check visible text, roles and focus order, take a screenshot per check, read
    the browser console for errors.
  - Failure cases: stop the backend or point it at a broken DB to see error states; seed data through the API
    (or fixtures once T-008/T-009 exist) for data and empty states.
  - Report: a pass / fail / needs-a-human list, each with evidence (response, screenshot path, console log).
    Write the results into the ticket's checklist, marking what Claude verified versus what still needs the user.
- Workflow: update CLAUDE.md step 5 and the merge-check skill so `/qa` runs before merge-check and the user
  reviews its report instead of running every check.
- A seed or fixture command for realistic data, if T-008/T-009 haven't added one.

## Open questions
- Browser driver: Claude in Chrome, T3 Code's preview tools, or Playwright (MCP or a script). Preference:
  whatever works headless and gives screenshots and the console; Playwright is the most portable and doubles
  as the path to real end-to-end tests (docs/testing.md).
- Which checks stay human-only (visual taste, real feeds); how to mark them in the checklist.
- Promote checks that keep finding bugs into Playwright tests in `make check`? (Probably a later ticket.)

## Acceptance
- [ ] `/qa` on a PR runs the ticket's checklist end to end and reports each check with evidence
- [ ] It runs on its own ports and DB, and leaves no processes running afterwards
- [ ] It catches a deliberately broken UI change (e.g. the invisible nav link from T-006's review)
- [ ] CLAUDE.md, merge-check and docs/testing.md describe the new step
