# study

A personal learning workspace: a developer wiki, a spaced-repetition flashcard loop, and
the session logs that connect them. The repo root doubles as an Obsidian vault.

The idea borrows from the [Karpathy LLM wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)
pattern with one deliberate constraint — **content only enters through an interactive skill,
never bulk ingestion.** Nothing is written to the wiki that wasn't worked through first.

## What's here

| Path | What it is |
|---|---|
| `wiki/` | 67 pages of technical notes, organised by topic (`rails/`, `typescript/`, `security/`, `sql/`, `angular/`, `software-design/`, …) |
| `logs/` | 72 dated session logs — what was studied, what lapsed, which cards were split and why |
| `wiki-viewer/` | Next.js app for browsing the wiki and the flashcard deck |
| `bin/` | Every command the skills, hooks and other apps run (`wiki-write`, `log-append`, `anki-sync`, …) |
| `studykit/` | The Python package behind them: `wiki`, `ankisync`, `deck`, `quality`, `session_log` |
| `canvases/` | Obsidian canvases, e.g. a Pólya "How to Solve It" scaffold |
| `.claude/` | The skills that drive all of the above |

## How it works

Flashcards are the only thing reviewed on a schedule; wiki pages never become "due". A study
session runs the card loop first, then offers the pages connected to the cards actually
studied — matched on `flashcard_ids`, falling back to tag overlap. Cards are held in
[agentic-spaced-repetition](https://github.com/OuttaSpaceTime/agentic-spaced-repetition) and reached over MCP.

Every wiki page carries YAML frontmatter with a closed schema (`title`, `aliases`, `tags`,
`created`, `updated`, `source_skill`, `flashcard_ids`). `bin/lint` rejects any key outside
it, so retired fields can't quietly reappear. Wikilinks are absolute from the wiki root —
`[[architecture/cqrs]]`, never `[[cqrs]]`.

The skills follow a few rules worth stating: no step may end in "go away and come back later",
the human drives every decision, and a correction edits the original statement rather than
appending a contradiction. `AGENTS.md` is the full operating schema.

## Setup

```bash
uv sync
npm --prefix wiki-viewer install
cp .env.local.example .env.local   # then edit, see below
```

`bin/lint` checks the wiki; `wiki-viewer` serves it.

### Machine-local configuration

The [agentic-spaced-repetition](https://github.com/OuttaSpaceTime/agentic-spaced-repetition) checkout lives at a
different path on each machine, so that path is **never committed**. It is set once, in
`.env.local` at the repo root (gitignored):

```sh
SRS_DIR=/home/felix/Code/Misc/agentic-spaced-repetition
```

That single line is the only thing to change when setting this repo up on another machine.
`$HOME/...` and `~/...` are both expanded. Everything that needs the deck derives its path
from it:

| Consumer | Uses |
|---|---|
| `.mcp.json` → `bin/srs-mcp-server` | `$SRS_DIR/src/mcp/server.ts`, and `DATABASE_URL` |
| `studykit/ankisync`, `studykit/deck` | `studykit/config.py` → the deck database, handed to agentic-spaced-repetition's app server as `DATABASE_URL` |
| `wiki-viewer` | `lib/flashcard-path.ts` → the same, for `lib/deck-client.ts` (the app server, over stdio) |

Environment variables still win over the file, for one-off overrides:
`SRS_DIR` (the checkout; the old name `FLASHCARD_MCP_DIR` is still read when it is absent), `FLASHCARD_MASTER_DB` / `FLASHCARD_DB` (the SQLite file
directly), `WIKI_ROOT` (defaults to `wiki/` next to `AGENTS.md`).

If the config is missing, every entry point fails with a message naming `.env.local` rather
than silently reading a path that doesn't exist. `uv run pytest tests/test_config.py` guards
against a machine-specific path being committed again.

## Note

Daily journal entries and the working todo list stay local — they're gitignored and were
removed from history.
