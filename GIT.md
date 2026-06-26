# Git Cheat Sheet — for beginners

Git is a **save system with a timeline** (like video-game checkpoints) that also
lets 4 people work without overwriting each other. You don't need to memorize
this — keep it open and copy commands as needed.

## The mental model

- **Repo** — your project folder + a hidden `.git` history of every checkpoint.
- **Commit** — a saved checkpoint (snapshot + a message). You can always go back.
- **Branch** — a parallel timeline so teammates don't clash.
- **Remote (GitHub)** — the shared cloud copy everyone syncs with.

The rhythm is always:
```
edit  →  add (stage)  →  commit (save)  →  push (share)
```

## The commands you'll actually use

```bash
git status                 # what have I changed? RUN THIS OFTEN — it guides you
git add .                  # stage ALL changes (ready them to save)
git add path/to/file.py    # stage just one file
git commit -m "message"    # save a checkpoint with a description
git log --oneline          # view history of checkpoints
git diff                   # see exactly what you changed (not yet staged)
```

### Working with the team (once we're on GitHub)
```bash
git pull                   # get teammates' latest changes (do this BEFORE you start)
git push                   # upload your commits to share them
git checkout -b my-feature # create + switch to your own branch
git checkout main          # switch back to the main branch
git branch                 # list branches (the * is where you are)
git switch main            # newer alias for checkout when just switching
```

## Writing good commit messages

Short, present-tense, says *what changed*:
- ✅ `Add OCR fallback for scanned PDFs`
- ✅ `Fix crash when document has no date`
- ❌ `stuff`  ❌ `asdf`  ❌ `final FINAL v2 real`

## The team workflow (4 people, weekly)

1. `git pull` — start from everyone's latest
2. `git checkout -b p1-ocr` — your own branch (use your role: p1/p2/p3/p4)
3. work… then commit small and often:
   `git add .` → `git commit -m "..."`  (repeat as things work)
4. `git push -u origin p1-ocr` — share your branch
5. At the weekly sync, merge into `main` together (ask Claude to walk you through
   the first merge — it's the one fiddly part).

**Golden rule:** commit small and often. Many small checkpoints > one giant one.
They're free and they make debugging ("when did this break?") trivial.

## "Help, I messed up" — safe escape hatches

```bash
git status                       # ALWAYS start here — it usually tells you the fix
git checkout -- path/to/file     # discard unsaved changes to ONE file (careful!)
git restore path/to/file         # newer alias for the above
git stash                        # temporarily shelve all changes (get them back: git stash pop)
git log --oneline                # find the checkpoint you want to look at
```

When truly stuck: **don't randomly type commands.** Run `git status`, copy its
full output to Claude, and say what you were trying to do. Git almost never
*loses* committed work — if you committed it, it's recoverable.

## A few words explained

- **stage / `git add`** — choosing which changes go into the next checkpoint.
- **working directory** — your actual files right now (edited but maybe not saved).
- **clean working tree** — no unsaved changes; everything is committed.
- **origin** — the default name for your GitHub remote.
- **HEAD** — "where you are now" in the timeline.
- **merge** — combining two branches' work together.
- **merge conflict** — git can't auto-combine because two people changed the same
  lines; you pick what to keep. Sounds scary, is routine — Claude will guide you.

## Not set up on GitHub yet?

Right now the repo lives only on this laptop (that's fine to start). When the
team is ready to share, we'll: create a GitHub repo, `git remote add origin <url>`,
`git push -u origin main` — and then everyone can `git clone` it. Just ask.
