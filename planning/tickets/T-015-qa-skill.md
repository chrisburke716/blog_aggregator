---
id: T-015
title: "QA skill: Claude runs the manual QA checks"
milestone: M1
status: in-progress
blocked_by: []
---

## Goal
A post-review QA step that Claude runs itself: start the app, work through the ticket's `## Manual QA

### Walkthrough
- [ ] Run `/qa` on this PR. Expect: it starts the stack, runs the `/qa checks` below, writes pass/fail/needs-you
      notes next to each with evidence, gives you a short report with screenshot paths, and stops the stack.
- [ ] Open one of the screenshots it lists (in `$TMPDIR/blog-agg-qa/screens/`). Expect: the app as the check saw it.
- [ ] With `make dev` + `make dev-fe` running, open http://localhost:5173/nope. Expect: the app bar, a "Page not
      found" heading and a "Back to articles" link that takes you to the home page.

### /qa checks
- [ ] After `/qa`, `pgrep -fl -- '--port (8100|5273)'` prints nothing, and `data/app.db`'s modified time is unchanged.
- [ ] `/qa` starts while `make dev` is running on :8000 (it uses its own ports).
- [ ] Home with the API down: skeleton, then a red "Backend unavailable" alert. Click Retry with the API back
      (never succeeded before): the "Checking backend" skeleton shows briefly, then the green alert.
- [ ] Home loaded OK, then the API goes down and the tab regains focus: red alert. Click Retry with the API back:
      the button reads "Retrying…" and is disabled, then the green alert.
- [ ] `stack.sh start-api broken-db`: the home page shows "Backend unavailable (503)".
- [ ] `/nope`: app bar, "Page not found" h1, "Back to articles" link to `/`.
- [ ] Browser console on `/` and `/nope`: no errors or warnings apart from the React DevTools hint.
