# Releasing the module gate (branch `p0/progress-gate`)

**Ship the whole branch or none of it.** Commit 97aca848 alone has a gate that always fails; 3ef5587b and the commits
after it are what make it right. Never cherry-pick or deploy one of them by itself.

Why this needs its own steps: before this branch, `js/abstract/conversation_latency_observer/dist` was ignored by Git
and existed only on SQMC's disk. This branch puts it in Git. Going back with Git therefore **deletes** those files, and
the dashboard page does not start without them. The copy made first is what makes going back safe.

`tests/test_release_steps.py` runs the three blocks below as they stand, so keep them runnable. Before any of them:

    REPO=~/letta-code BRANCH=p0/progress-gate KEEP=~/.local/share/adw_deploy/module-gate-keep

`REPO` must have no uncommitted change in a file the branch also changes; Git refuses the merge otherwise.

## Release

```bash release
set -eu
cd "$REPO"
D=dashboard/js/abstract/conversation_latency_observer/dist
test -s "$D/index.js"                       # what is live now; without it there is nothing to go back to
test ! -e "$KEEP"                           # an older copy is never written over
mkdir -p "$KEEP" && cp -a "$D" "$KEEP/dist"
git merge --no-ff --no-edit "$BRANCH"
git rev-parse HEAD > "$KEEP/merge"
cp dashboard/scripts/check_module_graph.py "$KEEP/"
python3 -B dashboard/scripts/check_module_graph.py
```

Then deploy `dashboard` with the Deployment ADW. Release agent_blocks' `p0/progress-diagnostics` **after** this: its
project table runs the check above, so before this merge a dashboard deploy would be refused.

## Rollback

First revert the agent_blocks commit that adds the check to `adws/deployment/projects.json`, or the next dashboard deploy
is refused. Then, as one block, so the page is without the files only for a moment:

```bash rollback
set -eu
cd "$REPO"
D=dashboard/js/abstract/conversation_latency_observer/dist
test -s "$KEEP/dist/index.js"
git revert --no-edit -m 1 "$(cat "$KEEP/merge")"
mkdir -p "$D" && cp -a "$KEEP/dist/." "$D/"
git rev-parse HEAD > "$KEEP/revert"
python3 -B "$KEEP/check_module_graph.py" --root dashboard
```

Then deploy `dashboard` again. A plain `git revert` without the copy leaves a page that does not start.

## Release again

Merging the branch a second time says "Already up to date" and changes nothing. Undo the revert instead:

```bash again
set -eu
cd "$REPO"
git revert --no-edit "$(cat "$KEEP/revert")"
python3 -B dashboard/scripts/check_module_graph.py
```

To go back after that, revert this newest commit (without `-m 1`) and copy the files back the same way.
