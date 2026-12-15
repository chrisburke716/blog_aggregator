#!/bin/sh
# Record that HEAD passed the merge-check skill. Read by require-merge-check.sh.
set -eu
dir="$(git rev-parse --git-common-dir)/merge-check"
mkdir -p "$dir"
sha="$(git rev-parse HEAD)"
date -u +%Y-%m-%dT%H:%M:%SZ > "$dir/$sha"
echo "merge-check recorded for $sha"
