---
id: T-016
title: "Orchestrate skill: run a ticket through the workflow"
milestone: —
status: todo
blocked_by: []
---

## Goal
One entry point, `/orchestrate T-NNN`, that takes a ticket through the CLAUDE.md workflow by composing the
existing step skills (`/plan-ticket`, `pr-description`, `/multi-review`, `/qa`, `/merge-check`) instead of
duplicating them. It stops at the points that belong to the user. The step skills stay usable on their own.

## Draft scope (to refine with `/plan-ticket` when this starts)
- Detect where the ticket is from durable state (ticket sections, branch, PR, merge-check pass) and resume at
  the next step, so it can be re-run after any interruption or a manual step.
- Gates where it stops for the user: plan open points and go-ahead; QA results (walkthrough + needs-you);
  merge.
- Between gates, run build → PR → review → fix → QA unattended, recording each step's outcome in the ticket.

## Draft open points
1. **How autonomous between plan approval and QA?** Recommend: unattended, but stop early if the build hits
   something that would have been an open point (a new ambiguity or an architecture exception).
2. **Review findings: auto-fix or ask?** Recommend: fix what multi-review ranks worth fixing, list the dropped
   ones with reasons in the ticket, and show both at the QA gate.
3. **Build in this session or in a subagent?** Recommend: this session (the plan context matters); the step
   skills already use subagents where independence helps (reviews).
4. **Does build or PR creation need its own skill?** Recommend: no; orchestrate inlines them, using
   `pr-description` for the body.
5. **When to build it:** after T-008, so the design draws on one real run of the new plan step.

## Carried over
- From T-008 Lessons: keep the user gate at plan approval (the plan step surfaced the soft-delete decision
  before any schema existed); build → PR → review → fixes ran without needing the user. Test-first trial held
  up, but loose `==` assertions let an enum bug through: the build step should apply testing.md's "assert the
  promised type" rule. Review the trial again after T-009 before encoding it as mandatory.
