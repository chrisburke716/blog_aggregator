---
id: T-049
title: "Labels: my own topic ratings (backend)"
milestone: M8
status: in-progress
blocked_by: []
---

## Goal
Store my view of an article's topics next to the LLM's: confirm a topic, mark it wrong, or add a label of my own.
Data only, for M9: nothing here changes priority or the scores shown (decision 2027-01-01).

## Scope
- First, keep the raters apart: `RatingRepo.latest` and `latest_by_document` ignore `rater`, so a user rating would
  replace the LLM score in the list and on the article page. Make them LLM-only, with a test for each.
- A label is a `rating` row with rater=`user`: score 1 for "this topic applies", 0 for "wrong topic".
- API to set and clear a label on an article, and to list the labels I've used (for the picker in T-050).
- The article detail returns my labels separately from the LLM scores.
- New labels are matched to existing ones ignoring case and extra spaces, so near-duplicates don't pile up.

## Out of scope
- The UI (T-050). Labels affecting priority. Filtering by label (T-057). Promoting a label to a scored topic: done
  by hand in `relevance.toml`.

## Plan
Not visible in the app: the API only, seen through `/docs` or `curl` until T-050. Nothing shown today changes.
Resolves no open question: Q-14's data model is already decided, and its remaining part (the UI) is T-050's.

1. **Keep the raters apart.** `repos/rating.py`: `latest` and `latest_by_document` return LLM ratings only.
   - Tests (`test_rating_repo.py`): a newer user rating doesn't replace the LLM score, one test per method.
   - Tests (`test_scoring.py`): an article I labelled but the LLM hasn't scored still gets scored on that topic; my
     "wrong topic" leaves `priority` unchanged, on scoring and in `refresh_priorities`.
   - Tests (`test_document_service.py`): a user rating changes neither the top topic nor the scores on the detail.
2. **Storage.** `models/rating.py` and a migration, as settled in open points 1 and 2: a nullable `label` column
   (the display name, user rows only) and a partial unique index on (`document_id`, `dimension`) where
   `rater = 'user'`. A label row has `scale=binary`, score 1 or 0, no model and no prompt.
   - Tests: two user ratings for one article and dimension are refused, two LLM ones are still fine. The migration
     keeps existing ratings (`test_migrations.py`); `test_models_match_migrations` covers the rest.
3. **Labels in the repo and service.** `repos/rating.py`: set (insert or update), delete and list my ratings. New
   `services/label.py` (`LabelService`). A typed label becomes a key by trimming, collapsing spaces, ignoring case and
   joining words with `_`. A key that matches a topic's key or its name in `relevance.toml` is that topic.
   - Tests (`test_rating_repo.py`, new `test_label_service.py`): "LLM evals", " llm  EVALS " and `llm_evals` all
     label the topic; a second spelling of my own label reuses the first one's key and name; `C++` and `C` stay
     separate; confirming then marking wrong leaves one row with score 0; clearing removes only my row, never the
     LLM's, and clearing twice is fine; a label on an unknown article is an error; setting a label leaves `priority`
     and triage alone; the LLM's rows are unchanged throughout.
4. **API.** New `api/routers/labels.py`, `api/schemas/label.py`, wiring in `deps.py` and `main.py`.
   - `PUT /api/documents/{id}/labels` with `{"label": "LLM evals", "applies": true | false | null}`: true confirms or
     adds, false is "wrong topic", null clears. Returns the article's labels. One endpoint, with the label in the body,
     because a label can contain `/`. 404 unknown article; 422 blank or over 50 characters.
   - `GET /api/labels`: what the picker offers, as `{key, name, is_topic}`. Current topics first in file order, then
     my labels by name. Topics are included because no other endpoint lists them, and an unscored article shows none.
     A label counts as used while at least one article has it with score 1.
   - `GET /api/documents/{id}` gains `labels: [{key, name, applies, labelled_at}]`, next to `scores`. List rows don't.
   - Tests (`test_labels_api.py`): set, flip and clear round trip through the detail; `scores` is the same before and
     after; `CI/CD` works; 404 and 422s; the picker's order; a label cleared from its last article leaves the picker.
5. **Frontend types and docs.** `make gen-api`; `labels: []` in the article fixture (`frontend/src/test/handlers.ts`),
   which the new required field would otherwise break. `docs/architecture.md`: the `rating` table and the endpoints.
   No UI. No new tests: the type check covers it.

### Open points
No exceptions to the architecture rules. Points 1 and 2 need a decision from you because they change the schema.

1. **Where a label's name is kept.** The key is settled by the ticket's lean, `relevance:<slug>`, so a label lines up
   if it becomes a topic later (when promoting by hand, use the label's key). The name as typed needs a home:
   (a) a `label` column on `rating`, repeated on each of my rows; a label disappears once no article has it;
   (b) a separate `label` table: names stored once, easier to rename later, but unused labels need cleaning up;
   (c) derive it from the slug: no migration, but "RLHF" shows as "rlhf".
   **Recommend (a):** the least to maintain while renaming is out of scope.
   *Settled 2027-01-02: (a).*
2. **History of my own labels.** `rating` keeps every LLM score. For mine: (a) one row per article and topic,
   updated when I change my mind and deleted when I clear it; (b) keep every click as history.
   **Recommend (a):** undoing a click says nothing useful for M9, and the unique index also stops a double click from
   storing two rows. This makes an exception to "history is kept" for user ratings, T-051's "great" included.
   *Settled 2027-01-02: (a).*
3. **Renaming or merging labels.** **Recommend:** not now. Until then, a misspelt label is fixed by clearing it on
   each article that has it.
   *Settled 2027-01-02: not now.*
4. **What counts as the same label.** (a) Ignore only case and extra spaces, as the ticket says: "open-source" and
   "open source" are two labels. (b) Ignore hyphens too. Ignoring all punctuation is out, since it merges `C++` with `C`.
   **Recommend (a):** the picker shows existing labels before you type a new one, which catches the rest.
   *Settled 2027-01-02: (a).*

*Go-ahead 2027-01-02*

## Build log
- **Step 1** Red: 5 new tests failed on the user rating winning (`{'relevance:a': 0.0} == {'relevance:a': 0.9}`, top
  topic `b` instead of `a`, the labelled article never sent to the LLM, `refresh_priorities` changing 1). Green after
  filtering both queries on `rater = llm`.
- **Step 2** Red: no `IntegrityError` on a second user rating; `no such column: label` after migrating. Green with the
  model change and migration `65315fa7ba0a` (add column, add partial index; no data touched).
- **Step 3** Red: 12 service tests failed against a stub that stored nothing. Green with `RatingRepo`'s label methods
  and `LabelService`. Deviation: the repo's label methods are tested through the service, not again on their own.
- **Step 4** Red: 6 API tests failed (no `labels` on the detail, 404/405 on the routes). Green with the router and
  schemas.
- **Step 5** `make gen-api`, `labels: []` in the article fixture, `docs/architecture.md`.

## Review
`/multi-review` on PR #59 (bugs, ponytail, spec, frontend). Each fix has a test that was seen failing first.

Fixed:
- A label could be unreachable or duplicated when a topic's name differs from its key (3 reviewers; can't happen with
  today's three topics). Keys are now matched before names, and stored labels are matched by name too.
- A label made only of control characters (U+001C) was stored with a blank name; now a 422.
- After a topic was renamed and then removed, its label showed different names in the picker and on articles. The
  newest name is now used everywhere.

Dropped:
- Composed and decomposed Unicode ("Café") count as different labels (nit). One person typing on one keyboard
  produces one form.

## Lessons
- The plan said "matches a topic's key or its name" without saying which wins. Matching rules need their order
  written down in the plan, with a case where name and key disagree.
- `git log HEAD..origin/main` in the same command as a `git push` trips the merge hook's push-to-main check. Run them
  separately.

## Manual QA
API only; the UI is T-050. Start it with `make dev` and open `/docs` on the URL it prints.

### Walkthrough
1. [ ] `GET /api/labels`: the three scored topics, `is_topic: true`.
2. [ ] `PUT /api/documents/{document_id}/labels` on an article you know (the number in its page URL), with
   `{"label": "llm EVALS", "applies": true}`: returns one label, key `llm_evals`, name "LLM evals", `applies: true`.
3. [ ] The same article with a label of your own, such as `{"label": "Formal methods", "applies": true}`: both labels
   come back, and `GET /api/labels` now lists yours last, `is_topic: false`.
4. [ ] Mark the topic wrong: `{"label": "LLM evals", "applies": false}`. `GET /api/documents/{document_id}` shows
   `applies: false` in `labels`, while `scores` and `priority` are as before.
5. [ ] Clear both with `"applies": null`: `labels` is empty, and your label is gone from `GET /api/labels`.

### /qa checks
1. [ ] The migration runs on a copy of the real database: the number of ratings and the sum of their scores are
   unchanged, and every `label` is empty.
2. [ ] On that copy, marking an article's top topic wrong leaves its `top_topic`, `scores`, `priority` and place in
   Suggestions (`sort=priority`) unchanged.
3. [ ] Two identical PUTs sent at the same time both return 200 and leave one row.
4. [ ] `CI/CD`, `C++`, an emoji and a 50-character label work and come back exactly as typed; 51 characters, blank, a
   missing `applies` and an unknown article give 422, 422, 422 and 404.
5. [ ] The article page and Suggestions look the same as before for a labelled article, with no console errors.
