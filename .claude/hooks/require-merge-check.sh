#!/bin/sh
# PreToolUse hook: block PR merges whose head sha hasn't passed the merge-check skill.
# Covers `gh pr merge` (Bash), the T3 pull_request_merge tool, and `git push` to main, which is
# allowed only for planning/-only changes (feature work goes through a PR).
# Not covered: merges done in the GitHub web UI, pushes from outside Claude.
set -u
input="$(cat)"
tool="$(printf '%s' "$input" | jq -r '.tool_name')"
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

case "$tool" in
  Bash)
    # Drop quoted strings (commit messages, echo text), then match only in command position.
    cmd="$(printf '%s' "$input" | jq -r '.tool_input.command // ""' \
      | perl -0pe 's/"(?:\\.|[^"\\])*"//gs; s/\x27[^\x27]*\x27//gs')"
    push_re='(^|[;&|(][[:space:]]*)git[[:space:]]+push([[:space:]]|$)'
    push="$(printf '%s\n' "$cmd" | grep -E "$push_re" | head -1)"
    if [ -n "$push" ]; then
      # Non-flag args after "push": remote, then refspecs. No refspec = current branch.
      refs="$(printf '%s\n' "$push" | sed -E 's/.*git[[:space:]]+push//' | tr ' ' '\n' \
        | grep -v '^-' | grep -v '^$' | tail -n +2)"
      [ -n "$refs" ] || refs="$(git branch --show-current)"
      main_ref="$(printf '%s\n' "$refs" | grep -E '(^|[:/])main$' | head -1)"
      [ -n "$main_ref" ] || exit 0
      src="${main_ref%%:*}"
      [ -n "$src" ] || src=HEAD
      sha="$(git rev-parse --verify -q "$src^{commit}")" || {
        echo "merge-check hook: couldn't resolve $src for a push to main." >&2; exit 2; }
      git fetch -q origin main 2>/dev/null || true
      other="$(git diff --name-only origin/main..."$sha" | grep -v '^planning/' | head -3)"
      if [ -n "$other" ]; then
        echo "Blocked: only planning/ changes go straight to main; feature work needs a PR. Outside planning/: $other" >&2
        exit 2
      fi
    else
      merge_re='(^|[;&|(][[:space:]]*)gh[[:space:]]+pr[[:space:]]+merge([[:space:]]|$)'
      line="$(printf '%s\n' "$cmd" | grep -E "$merge_re" | head -1)"
      [ -n "$line" ] || exit 0
      # PR number/URL/branch is the first non-flag arg after "merge"; empty = current branch's PR.
      target="$(printf '%s\n' "$line" | sed -E 's/.*gh[[:space:]]+pr[[:space:]]+merge//' \
        | tr ' ' '\n' | grep -v '^-' | grep -v '^$' | head -1)"
      sha="$(gh pr view $target --json headRefOid -q .headRefOid 2>/dev/null)"
    fi
    ;;
  *pull_request_merge)
    sha="$(printf '%s' "$input" | jq -r '.tool_input.expectedHeadSha // ""')"
    ;;
  *) exit 0 ;;
esac

if [ -z "$sha" ]; then
  echo "merge-check hook: couldn't resolve the PR head sha. Run /merge-check on the PR, then retry." >&2
  exit 2
fi
if [ -f "$(git rev-parse --git-common-dir)/merge-check/$sha" ]; then
  exit 0
fi
echo "Blocked: $sha hasn't passed /merge-check (or new commits landed since). Run the merge-check skill on it first, then retry." >&2
exit 2
