---
name: study-walkthrough
description: "Explore a topic hands-on: opens omdialog (a terminal dialog notebook where the developer explores the topic in small steps) right after a short calibration, then discusses what came up, optionally challenges them Socratically, and writes the wiki page. Trigger keywords: deepen, walkthrough, explore, explorable, study deeper, revisit, create reference, document this pattern."
user_invocable: true
---

# /study-walkthrough: Explore, Discuss, Challenge, Write

The developer explores a topic first, in **omdialog**: a terminal dialog (a `.ipynb` notebook under `explore/`) where they work through the topic in small steps with its own model. It opens in a kitty window after a short calibration. Then they bring their questions to Claude here, optionally get challenged further, and the session ends with a wiki page that links the notebook.

**Core guarantee:** the developer finishes understanding the mechanism, not having read about it. They produced their own answers while exploring, the notebook shows where they went wrong, and those misses drive the discussion, the challenge and the flashcards.

**omdialog owns the exploring** (Phase 2); this file adds the calibration, the wiki, flashcard and log parts. The global `explorable` skill (interactive claude.ai artifact) is no longer used here.

## Wiki Integration

This skill reads from and writes to the developer wiki at `wiki/`. See `references/wiki-write-protocol.md` for the full "write wiki" flow, linking rules, and frontmatter spec. "Show in Omvida" works at any point (the protocol's flow).

## Session Rules

For additional shared interactive principles (scope, handling disagreement, non-interactive mode), see `~/.claude/skills/references/interactive-principles.md`.

- **Calibrate, then hand over.** The calibration probes go one per turn. After the last answer, show the outline and open omdialog (Phase 2). The developer explores there in small steps, producing their own answers (AGENTS.md, anti-slot-machine); the chat waits until they say they are done.
- Start each phase with `Phase X/5: <title>`. Pause after each phase; never auto-advance.
- If the developer says "skip" or "I know this", fast-forward immediately.
- **Read silently, never cat.** `mcp__qmd__query`, `Read` of wiki/index/log files, `mcp__srs__*`, reads of the notebook run without narration and without echoing output. The chat shows only synthesized output: the outline, the notebook path, the misses, the next question.

## Answering vs. Socratic: by phase

omdialog is Socratic by design: the developer works out each step before it is confirmed. What Claude says in chat depends on the phase:

- **Discuss (Phase 3): answer directly.** The developer explored in omdialog first and now asks. Answer concisely, grounded in the research facts, and cite a source URL when a claim is version-specific or non-obvious. Then check the answer landed with one small follow-up question, not a quiz.
- **Challenge (Phase 4): Socratic never-reveal.** The developer produces every answer. One small question at a time. On a wrong or blank answer, decompose into a smaller, more concrete question (a specific value, a one-line snippet, a named scenario); never state the answer to fill the gap. "Make it concrete" or "I don't understand" is a request for a smaller *question*, not for the answer. Confirming a correct answer is fine; saying it first is not. An explicit "just tell me" is honored, then re-probed.
- **The wiki page is reference material** and states the facts; the omdialog exploring is what earned them.

## Running Ledger

For sessions longer than ~3 phase messages, keep a tiny ledger at the top of each phase message (one line per field, skip empty fields):

- **Explorable:** the notebook, `explore/<folder>/<slug>.ipynb`
- **Missed:** questions or challenges the developer got wrong (cell or step + one phrase)
- **Open questions:** from the chat or left open in the notebook, not yet resolved
- **Queued:** flashcard / wiki deltas to propose at Phase 5

Chat-only; never written into the wiki page.

## Output Contract: Progress Footer

While the flow is active, end every assistant message with a progress footer as its last line, including clarifying questions and short acknowledgements:

- With steps (a challenge): `Challenge 2/3 · Phase 4/5 — Challenge`
- Without steps: `Phase 3/5 — Discuss`

Omit it only when the developer opted out of the interactive flow (non-interactive subagent mode, an explicit one-shot request).

## MCP and Tool Dependencies

- `srs`: `check_pressure`, `find_similar_cards`, `search_cards`, `get_card`. Cards are `/study-flashcard`'s, which offers code cards where running the code is the test (`references/code-cards.md`).
- **`omdialog`** (on PATH): `omdialog --explore "<topic>"` opens the exploring dialog; its notebook is `explore/<folder>/<slug>.ipynb`, read with `Read` afterwards.

## Research Grounding

The wiki page and the chat answers state facts, so both must come from sources, not model memory. At Phase 1 Step 1, run the **`research-grounding` workflow** (`.claude/workflows/research-grounding.js`) in the background, in parallel with the wiki lookups.

**Two lanes, not equal:**

- **Authoritative lane (ground truth):** official docs, specs, RFCs, source code. Decides what is *factually true*.
- **Practitioner lane (opinion):** blog posts, talks, forum threads. Adds tradeoffs, lived experience, gotchas. Always labelled opinion, attributed, and marked `consensus` / `contested` / `single-voice`.

**The hard rule: authoritative wins for facts.** A practitioner claim flagged `contradictsGroundTruth` is dropped; an opinion is never promoted to a fact.

**Invoking the workflow.** Call the `Workflow` tool with `name: "research-grounding"` and `args` as a **real JSON object, never a JSON-encoded string**: `args: { "topic": "<the developer's full topic, verbatim>", "cadence": "learning" }`. This skill instructing you to call it IS the opt-in. It runs in the background and notifies on completion.

| arg | value |
| --- | --- |
| `topic` | the walkthrough topic |
| `cadence` | `learning` \| `refresh` \| `concise` (`concise`/`refresh` → 1+1 agents, `learning` → 2+2) |
| `thoroughness` | optional `lite` \| `normal` \| `deep` (`deep` = 3+3, for architecture/pattern topics) |
| `fromUrl` | the URL (or a note that text was pasted) for `--from` / pasted-text invocations |

It returns `{ confidence, authoritativeSources[], practitionerSources[], facts[], loadBearing[], misconceptions[], opinions[], divergence[] }`.

**Using the findings:**

- **Outline:** `loadBearing` facts decide what the outline covers; `misconceptions` are what to watch for in the notebook (the wrong answer people actually hold).
- **Check the notebook:** after the exploring, check what the developer and omdialog's model settled against the facts; a contradicted point is raised under Discuss.
- **Discuss:** facts ground the direct answers; `opinions` and `divergence` become tradeoff answers presented as opinion ("practitioners disagree: ...").
- **Challenge:** `opinions` unlock judgement questions ("here's a gotcha someone hit in production: why might that happen?"). Never pose a `contradictsGroundTruth` opinion.
- **Wiki write:** facts go to `## References` (inline-link version-specific claims); load-bearing opinions to `## Tradeoffs & Gotchas` or inline `> [Note]` callouts, attributed.
- **`confidence: low`:** fewer facts in the outline, more probes, and a `> [Note] Sources sparse. Verify before relying on this page.` callout on the wiki page.

**Silent execution.** Don't narrate the workflow or paste its output. If it fails, fall back to one background research subagent with the prompt below; if that fails too, say one line ("research unavailable, proceeding from model knowledge, flagged on the page") and continue.

**Single-agent fallback prompt:**

> Research `<topic>` for a developer walkthrough across two lanes, kept separate. **Authoritative (ground truth):** find 2-3 official docs / RFCs / source / canonical refs (`WebSearch` then `WebFetch`); return load-bearing facts, each tagged with its source and confidence. **Practitioner (opinion):** find 1-2 credible blog posts / talks / forum threads; return tradeoffs, experiences, architectural nuances, and gotchas, each tagged with its source and stance (consensus | contested | single-voice). Then reconcile: authoritative wins for any factual conflict; flag practitioner claims that contradict a fact as likely stale/wrong, never promote an opinion to a fact. Return `confidence` (high|medium|low), the authoritative facts, the labelled opinions, misconceptions/version gotchas, and any practitioner divergence, as terse structured findings with no preamble.

**Skip research only** for repository-internal topics (a codebase pattern, an internal script); note it in the session log's `Research:` field.

**Probes are exempt.** When the developer runs a snippet and pastes the output, that output is the ground truth for what it demonstrates. If it contradicts the research, surface it ("the docs say X but your run shows Y, let's dig into why").

## Invocation

```
/study-walkthrough                        start (asks for the topic)
/study-walkthrough <topic>                explore a topic
/study-walkthrough --write <topic>        explore, then always write the wiki page
/study-walkthrough --from <url>           explore what a URL teaches
/study-walkthrough <pasted text>          explore the text's key ideas
/study-walkthrough --no-explore <topic>   no omdialog: straight to Discuss and Challenge in chat
```

Omvida's "Go deeper" and Add → Wiki entry open this skill with a `Context: wiki page [[folder/slug]]` line. Read that page silently. If `explore/<folder>/<slug>.ipynb` already exists, reopen it (`omdialog --explore` with the same topic opens the same file) instead of starting a new one; an old `explorables` URL on the page stays as it is.

## Mode and Cadence

**Mode** sets the output:

- **Write-focused:** `--write`, `--from`, pasted text, or no existing page and the intent is clearly "document this". Phase 5 writes the wiki page by default.
- **Deepen-focused** (default): Phase 5 offers the wiki write, flashcards, or done.

**Cadence** sets the depth. Default **Learning**:

| Cadence | Explore (omdialog) | Discuss | Challenge |
| --- | --- | --- | --- |
| **Learning** | 4-6 steps | full | offered, recommended |
| **Refresh** (existing page, or "just refresh") | reopen the page's notebook; explore only the gaps calibration found | on the gaps | on the gaps |
| **Concise** | 1-3 steps, or none | short | one question, no looping |

Announce the cadence with the storyboard. If the developer keeps saying "I know this" (→ Refresh) or "wait, show me that again" (→ Learning), suggest a switch once; never switch silently.

## Correction Primitive

When the developer corrects something (a fact, an earlier answer):

- **Edit it in place**: the chat statement, the wiki draft (a wrong cell in the notebook is the developer's to edit in omdialog). Never append "actually, X".
- A correction that invalidates a drafted card or wiki section marks it `[STALE — redraw]`; redo it before advancing.
- One line in chat: "Updated the draft: the cookie is now omitted on cross-site POSTs."

## Preflight: SRS Pressure Check

Run it before Phase 1 and before any other tool call, regardless of mode or flags. Follow `references/srs-pressure-check.md` exactly. **Only `warn` / `pause` stop the turn; `ok` never does.**

1. Call `mcp__srs__check_pressure` (not `get_due_cards` or `list_decks`).
2. `ok` → write the one line `SRS pressure: ok — proceeding.` and **go straight on to Phase 1 Step 1 in the same turn** (index read, qmd, card lookup, research start), ending the turn only at Step 2's calibration question. No footer, no "go" gate. `warn` / `pause` → counts, reasons and clearance numbers, then the gate question with footer `Preflight — SRS Pressure Check`; wait for an explicit answer.

## Phase Flow

### Phase 1/5: Scope & Storyboard

**Step 1: find what exists, start research (parallel, silent).**

1. Read `wiki/.wiki-index.json` for the topic.
2. `mcp__qmd__query` (hybrid, `rerank: false`) on `<topic>`.
3. `find_similar_cards` on the topic.
4. Start the `research-grounding` workflow in the background (see Research Grounding).

**Step 2: present what exists and calibrate, in one message.** Name existing pages with their `updated` date, their notebook if one exists, and the card count. Then **one** calibration question:

- Existing material: one targeted recall question from the page or the hardest card back.
- None: "What do you already know about <topic>, and what do you want to be able to do after this?", then 2-3 quick probes on the load-bearing concepts from the research, **one probe per turn** (the developer asked for this, 2026-11-07). Practical exposure is not conceptual knowledge (2026-10-25: the developer had built an Auth0 login but missed 3 of 5 predictions on what ID tokens, signatures and third-party cookies are). The answers tell omdialog where to start: new concepts get a worked example first, only parts already known get a prediction.

**Step 3: outline**, from the calibration answer and with the step count per cadence: a short list of the questions the exploring should answer. For write-focused mode, add the page type (Tutorial/Concept, Problem-Solution, Pattern/Technique, Feature/Tool Overview) and scope: a topic with >5 sub-concepts → suggest splitting; a single fact → suggest adding it to an existing page.

> 1. **Why does bank.com get the cookie?** A forged form submit. *Predict: does the browser attach bank.com's cookie to a POST from evil.com?*
> 2. **What does SameSite change?** Strict / Lax / None × GET link / POST form / fetch. *Predict: which cells carry the cookie under Lax?*
> 3. ...
>
> Opening omdialog on it now. Say `stop` to change the plan first.

Go straight on to Phase 2 in the same turn. A storyboard edit the developer asks for later is a correction in place.

### Phase 2/5: Explore (in omdialog)

1. Open omdialog in its own kitty window, detached so this chat stays free (a Bash command; `<topic>` is the wiki page's title or the developer's topic, short):

   ```bash
   topic=$(cat <<'EOF'
   <topic>
   EOF
   )
   setsid kitty --directory ~/Code/study --title "Walkthrough · Explore" --class omdialog omdialog "--explore=$topic" >/dev/null 2>&1 &
   ```

   The topic goes in through a quoted heredoc (`<<'EOF'`), never inside the command's own quotes: a topic with `"`, `$`, a backtick or `!` would otherwise break out of them. Put the topic text on its own line, unchanged; if it contains a line that is just `EOF`, pick another delimiter. The `=` form keeps a topic that starts with `-` from being read as an option.

   The notebook is `explore/<folder>/<slug>.ipynb`, where `<folder>/<slug>` is the wiki page key it belongs to; omdialog names it from the topic, so a topic the page title matches lands on the right key. Reopening the same topic opens the same file.
2. Tell the developer in one short message: the outline (what the exploring should answer), that omdialog is open in a new window, that they explore there at their own pace, and to say `done` here when they leave it. Pass nothing else: omdialog has its own model and settings.
3. **Wait.** Do not narrate, poll or build anything meanwhile. Footer: `Phase 2/5 — Explore`.
4. On `done`, read the notebook silently (`Read` the `.ipynb`, git-tracked under `explore/`). omdialog records no score: the notebook is the dialog itself (the developer's prompt cells, the model's replies and the cells it added), plus the developer's `★ keeper` marks in the document metadata (`keepers`). So **find the misses by reading**: a prediction or answer the model's reply corrects ("not quite", "that's wrong"), and a step that took several tries, go into the ledger's **Missed**; a question the developer asked that the dialog left open goes to **Open questions**; keepers show what they judged worth remembering. If the notebook is unclear on a point, ask the developer instead of guessing. Check what was settled against the research facts.

After that, come back to this flow: "That's the whole exploring. Want to discuss what came up, or go straight to a challenge / the write?"

### Phase 3/5: Discuss

1. Open with what the notebook recorded, then hand over:
   > In the notebook, your prediction on SameSite=Lax and POST was corrected twice, and one question about top-level navigations was left open. Where do you want to start?
2. The developer drives. Answer directly, grounded in the facts (see "Answering vs. Socratic"). One concept per message.
3. When a question is best worked out step by step, **offer** to continue in omdialog ("want to reopen the notebook and work that one through?"); reopen it as in Phase 2 only on yes.
4. Before leaving the phase, walk each **Missed** item once: ask the developer how they'd now predict it. A still-wrong answer stays in Missed for the challenge and the flashcards.
5. Close: "Anything still fuzzy? Otherwise: a challenge, write the page, or done."

### Phase 4/5: Challenge (optional)

Offered, never forced. Recommended in Learning cadence and whenever Missed is non-empty. **Socratic never-reveal applies here.**

- 2-4 challenges, each a single question that makes the developer **produce** something: transfer the mechanism to a new setting, predict a variant the page didn't show, find what breaks if a step is skipped, design the attack or the fix. Target the Missed items and the steps' combined levers first.
- **Probe when possible:** for code-shaped concepts, ask the developer to run a minimal snippet (`curl`, a repl one-liner, a test) and paste the output; compare with their prediction. Capture a load-bearing probe takeaway (Prediction / Command / Output / Takeaway) in the session log.
- - On a miss: decompose into a smaller question until the developer gets there (Learning, Refresh), or note it and move on (Concise). Never reveal.

### Phase 5/5: Write & Chain

**Before drafting**, internalize the "Writing Style" section of `references/wiki-write-protocol.md`: **no em dashes anywhere**, **no prose-colons as clause connectors**. Filename = slugified title (lint error otherwise); pick the filename first.

**Write-focused mode:** proceed to the wiki write. **Deepen-focused:** offer:

1. **"add flashcard":** chain to `/study-flashcard <topic>` with `Context: omdialog notebook explore/<folder>/<slug>.ipynb`. It seeds its suggestions from the notebook's misses (concept/intuition cards only, see Developer Preference).
2. **"write wiki":** the write below.
3. **"done":** log the session, no writes.

**The wiki write** (follow `references/wiki-write-protocol.md`):

1. Present an outline first: title and H2 sections, one line each. Wait for confirmation.
2. Draft the page. It is the reference artifact: it states the facts, compactly, and does not repeat the notebook. A page extending an existing one adds H2 sections, keeps existing links and sets `updated` to today.
3. **The notebook:** one line under `## References`, `Explore notebook: explore/<folder>/<slug>.ipynb`. Leave `explorables` (web URLs, Omvida's Explore button) as it is; Omvida's `x` key opens omdialog on the page.
4. Include `flashcard_ids` for related cards, `## Related Concepts`, `## References`, and `## Tradeoffs & Gotchas` when practitioner opinion is load-bearing (see Wiki Page Structure).
5. Run `bin/wiki-write <page>`, then offer "show in Omvida".

**Session log:** `bin/log-append Walkthrough` with the fields on stdin through a quoted heredoc (`<<'EOF'`, so backticks and `$` stay literal): one `Name: value` line per bullet below, in this order, and a line indented two spaces continues the previous value. It writes the header and numbers the session.

```bash
bin/log-append Walkthrough <<'EOF'
Topic: CSRF and SameSite cookies
Mode: deepen-focused
EOF
```

The fields:

```markdown
## Session N — Walkthrough (HH:MM)
- **Topic:** CSRF and SameSite cookies
- **Mode:** deepen-focused
- **Cadence:** learning
- **Starting level:** knew the attack shape, not why SameSite=Lax still allows top-level GETs
- **Explorable:** `explore/security/csrf.ipynb` (omdialog, 5 steps)
- **Predictions:** 3/5 right; missed step 2 (Lax on POST), step 4 (token in cookie vs. form)
- **Questions:** 2 in the notebook, 1 in chat (Lax+POST two-minute window)
- **Challenge:** 3 asked, 2 right first try, 1 after decomposing
- **Wiki updates:** [[security/csrf]] extended with 2 sections, notebook linked
- **Flashcards:** 2 created from misses
- **Research:** research-grounding — 2 authoritative (RFC 6265bis, MDN) + 2 practitioner; confidence: high
- **Surprising:** expected Lax to block every cross-site POST; the misses say the token-vs-cookie distinction was the real gap
- **Heuristic:** SameSite is a default-deny for subresources, not a CSRF defence on its own
- **Next-time unblocker:** a step that replays the same attack under each SameSite value side by side
```

Look-back fields are mandatory in Learning, recommended in Refresh, and collapse to one **Takeaway:** line in Concise. If nothing surprised, write `Surprising: none — cadence may have been too shallow`.

## Wiki Page Structure (for new pages)

1. **Frontmatter:** required `title`, `aliases`, `tags`, `created`, `updated`, `source_skill`, `flashcard_ids`; optional `explorables`.
2. **Title (H1):** descriptive for concepts, imperative for how-tos, "Careful:" / "Warning:" prefix for gotchas.
3. **Opening context** by page type: Tutorial/Concept → `## TL;DR`; Problem-Solution → context, `## The problem`, `## How to fix it`; Pattern/Technique → straight into the pattern; Feature/Tool Overview → what is possible, then a section per feature.
4. **Code examples:** minimal but working; `# bad` / `# good` comments; codebase code when possible.
5. **`## Related Concepts`:** `[[absolute/path]]` wikilinks with a one-line relationship each.
6. **`## Tradeoffs & Gotchas`** (when practitioner opinion is load-bearing): attributed, marked consensus/contested, never ground truth; drop `contradictsGroundTruth` opinions. One-offs go inline as `> [Note]`.
7. **`## References`:** up to 4 authoritative URLs with a one-line "what this is"; practitioner sources under a `**Practitioner / opinion:**` sub-label. A factual body claim is never cited only to a practitioner source. Research skipped or unavailable → `_None — repo-internal topic._` or `_Research unavailable at write time; verify before relying on this page._`
8. **Warnings/notes:** short ones bold inline; standalone `> [Warning]` / `> [Note]`.

Writing style: concise, technically precise, practical, insightful, no emojis.

## Chaining

**Into /study-walkthrough:** `/study` lapses on a topic ("2 lapses on CSRF, explore it?"); Omvida's Go deeper and Add → Wiki entry; `/study-flashcard` when a topic is new to the developer.

**Out of /study-walkthrough:** `/study-flashcard` with the notebook as context (cards from misses); `/study` to review related cards right away. Offer one at a time.

## Guardrails

**Always:**
- Preflight first; calibration probes one per turn, then omdialog opened once.
- Read the notebook when the developer comes back, and let the misses drive Discuss, Challenge and the flashcards.
- Ground the outline and chat answers in the authoritative research; opinions stay labelled.
- Log every session, even with no wiki write.

**Never:**
- Explore in the chat in place of omdialog, or open it for real in non-interactive mode.
- Reveal answers in the Challenge phase (explicit request excepted).
- Present a practitioner opinion as fact, or cite a factual claim only to a blog.
- Auto-write the wiki page in deepen-focused mode, or create flashcards without the developer picking them.

## Developer Preference: Intuition First, Syntax as Reference

The developer wants **high-level intuition and evaluation capacity**: tradeoffs, design principles, mental models, "when/why X over Y", threat models, failure modes, concepts portable across languages. The exploring should make *mechanisms* visible, not quiz syntax. Syntax details (API signatures, flag defaults) are welcome on the wiki page as lookup material.

**Hard rule for the flashcard handoff:** no syntax-recall cards. Only concept, tradeoff and intuition cards enter the SRS, **breadth first**: the first cards on a topic are its most general, transferable concepts, phrased with roles (the identity provider, the API, the browser) rather than products. Vendor and version specifics stay on the wiki page and become cards only when the developer deepens the topic or asks. See `/study-flashcard`, "Breadth first".
