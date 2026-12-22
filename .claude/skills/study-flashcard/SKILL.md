---
name: study-flashcard
description: "Create SRS flashcards directly: suggest a few ready card fronts on a topic, the developer picks or edits them, they are created. Checks pressure and existing cards first. When the topic has an explorable or an omdialog notebook, the predictions the developer missed there come first; `--miss` turns a real review miss into a find-the-bug and a why card. For learning the topic itself, the developer calls /study-walkthrough or /study. Trigger keywords: create flashcard, add flashcard, new flashcard, make flashcard, cards on this."
user_invocable: true
---

# Flashcard Creator: suggest, pick, create

Turn a topic into 2-3 good cards in about two messages. Claude does the groundwork silently (pressure, existing cards, the wiki), then **suggests ready card fronts with their answers**. The developer picks, edits or rejects them in one reply, and the picked cards are created.

This is deliberately **not** a walkthrough. No checkpoints, no concept challenges, no "explain it back". When the developer wants to learn or probe the topic, they call `/study-walkthrough <topic>` or `/study` themselves. Offer that in one line when a topic looks unfamiliar; never start teaching here.

**Core guarantee:** every card that enters the deck was picked by the developer, passed the duplicate check, and meets the content rules below. Fewer, sharper cards beat more cards.

## Session Rules

See `~/.claude/skills/references/interactive-principles.md` for the shared principles.

- **Two beats:** the suggestion message, then the creation report. Add a third only when the developer edits or a check needs a decision.
- **Read silently, never cat.** `check_pressure`, `list_decks`, `find_similar_cards`, `mcp__qmd__query` and `Read` run without narration and without echoing their output. The chat shows the verdict line, the suggestions and the result. (AGENTS.md, "Read silently, never cat".)
- **Correct in place.** When the developer edits a suggestion, show the revised card once, replacing the old one. If a card is already created, fix it with `update_card`, never a second near-duplicate.
- Default to **2-3 suggestions**, at most 5. Suggest fewer when the topic is narrow.

## MCP Server Dependency

Requires `srs`. Tools: `check_pressure`, `list_decks`, `find_similar_cards`, `create_card`, `create_code_card`, `check_code_card`, `get_card`, `update_card`, `update_code_card`. Use `find_similar_cards` for duplicate checks: it is semantic. `search_cards` is substring only.

Reading an explorable's recorded answers uses the `ArtifactData` tool (deferred: load it via ToolSearch the first time).

## Invocation

```
/study-flashcard                          ask for the topic in one line
/study-flashcard <topic>                  cards on a topic
/study-flashcard <topic> <deck-name>      cards on a topic, in that deck
/study-flashcard --from <url>             cards from a page (WebFetch it)
/study-flashcard <a paragraph of text>    cards from the text's key ideas
/study-flashcard --miss <what was missed> cards from a real miss in a review: see "Seeding from a miss"
```

The Omvida app (`~/Code/omvida`, Add → Flashcards) opens this skill as `/study-flashcard <topic>` with a `Context:` line under it:

- `Context: wiki page [[folder/slug]]`: read that page silently and suggest cards for what it teaches that its `flashcard_ids` do not cover yet.
- `Context: flashcard <id>: <front>`: the developer was studying that card. Suggest cards for the neighbouring ideas or the gap it exposed, not a rephrasing of it.

`/study-walkthrough` opens it after exploring in omdialog, with the notebook path as context (`explore/<area>/<slug>.ipynb`), and omdialog's keeper hand-off opens it with `Context: omdialog` and the developer's picks: see "Seeding from omdialog" below. An older `Context: explorable <url>` (a claude.ai artifact from before 2026-12-13) still works: see "Seeding from an explorable".

## Step 1: Pressure preflight (always first)

Call `check_pressure` before anything else and follow `references/srs-pressure-check.md`.

- `ok`: one line, `SRS pressure: ok.`, and continue to the suggestions in the same message.
- `warn`: the counts, the reasons and the clearance in one or two lines, then the reference's gate question, and wait. The guard is one the developer asked for; being direct does not mean skipping it. On "continue", suggest at most 2 cards.
- `pause`: the server refuses fresh cards. Say so with the clearance numbers and stop. Splits (`inheritFrom`) and `update_card` still work, so a fix to an existing card is fine.

## Step 2: Groundwork (silent)

1. **Deck.** `list_decks`. Pick the deck that already holds this topic's cards. Ask in one line only if two decks fit equally.
2. **What exists.** `find_similar_cards` with the topic, and with each draft front before suggesting it. Read `wiki/.wiki-index.json` for a page on the topic and its `flashcard_ids`.
   - **Cluster stop.** When 5 or more existing cards share a draft's idea (above 50% and the same answer underneath), the idea is covered: drop the draft. If those cards have matured (`internalized`), offer at most one integrative card in its place: how the idea meets a neighbouring one, or where it fails. Otherwise say in the coverage line that the idea is covered and suggest nothing on it (`card-patterns.md`, "The deck").
3. **Explorable misses.** See "Seeding from an explorable".

The lookups in 1-3 do not depend on each other: make them in one turn.
4. **Claims, then cards.** First list the claims worth remembering, silently: a subject (a named thing, no pronouns), a predicate (exactly one assertion, no "and"), the conditions it holds under, and a concrete moment where this one claim decides what happens. Then write one card per claim: the back says that predicate and nothing else, and the front asks for only that, from its moment. A claim that won't fit one predicate is two claims. Done this way, 30 of 40 drafts passed the gate first time, against 23 of 40 drafting cards directly (2026-11-03).
5. **Filter.** Drop any that fail the quality checks below or sit above 80% similarity to an existing card. Only suggestions that already pass are shown.

## Step 3: Suggest (one message)

Lead with one line on existing coverage when there is any ("You have 4 cards on CSP; these cover what they don't."). Then the numbered suggestions, each with its front as the title and the answer under it, rendered (not raw HTML):

> **1. Two URLs differ only in port. Same-origin policy: blocked or allowed, and why?**
> Blocked. The origin is scheme, host and port, so a different port is a different origin.
> *guided · #security #web*
>
> **2. …**
>
> Pick (`1,3`), edit (`2: shorter answer`), `all`, or `none`.

- A suggestion in the **50-80% similarity band** carries one extra line naming the close card: *close to "What does the Expires attribute do?"; say how the answers differ, or skip it.* That band is an interference risk: sibling cards that differ only in which attribute they name compete at recall. If the developer cannot separate them, fold the two into one contrasting card instead of creating both.
- A suggestion seeded from a miss carries one italic line naming it: *from your miss in scene 2: you expected the cookie to be blocked.*
- If the topic looks new to the developer, end with one line: *To learn it first: `/study-walkthrough <topic>`.*

## Step 4: Create and report

1. `create_card` for each picked card, with deckId, front, back, tags and type.
   - **Derived from an existing card** (a split or rephrasing of one with review history)? Pass `inheritFrom: <original id>` on every `create_card`, then delete the original. The new cards keep its FSRS schedule instead of arriving as new cards.
2. Report in one or two lines: how many were created, and each card's front in short.
3. **Push to AnkiWeb:** run `bin/anki-sync sync` silently. Mention it only if it moved something or failed (one line, never blocking).
4. **Link the wiki:** if a wiki page covers the topic, add the new ids to its `flashcard_ids` and run `bin/wiki-write <page>` (the wiki-write protocol's index and lint step). Say it in one line. If no page exists, offer once: *No wiki page yet; `/study-walkthrough --write <topic>` writes one.*
5. Append the session log entry with `bin/log-append Flashcard`, the fields on stdin through a quoted heredoc (`<<'EOF'`, so backticks and `$` stay literal) as `Topic: ...` style lines (fields: topic, cards created, deck, wiki page linked; a line indented two spaces continues the previous value).

## Seeding from an explorable

Applies when there is an explorable: the `Context: explorable <url>` line, or a context wiki page whose frontmatter lists `explorables`. Read its `attempts` collection (the global `explorable` skill's `design.md`, Recording) with `ArtifactData` `list`. **A miss is the best card there is:** the developer has just shown which way they get it wrong, and the card can aim straight at that.

- **Misses first.** Every miss (as that `design.md` defines it, across all sessions) is a candidate; misses fill the suggestion slots before anything else.
- **Grounded front from the scene.** The front restates the scene's setup as a concrete scenario and asks for the judgement the prediction asked for, without the page's interactive ("A form on evil.com POSTs to bank.com. Under `SameSite=Lax`, does bank.com's session cookie ride along, and why?"). The back gives the expected answer plus the one-clause why, within the size rules.
- **Aim at the wrong model.** When the developer's wrong `answer` reveals a specific misconception, the front can name the tempting answer as a contrast ("...: blocked, or sent?") so recall has to reject it.
- **Correct answers are not candidates** unless the developer asks for more cards; the page already showed they have it.
- Read the attempts silently and never show the raw records. If the read fails, fall back to the normal suggestions and say nothing about it.

## Seeding from omdialog

Applies with `Context: omdialog` (the keeper hand-off) or a notebook path from `/study-walkthrough`.

- **The picks first.** The developer marked them, so each pick is a suggestion slot before anything else. Its `why` line says what made it worth keeping: aim the card at that.
- **Then the misses.** Read the notebook silently for cells where the developer guessed, predicted or claimed something and the reply corrected it (or a run showed otherwise). Each is a miss and fills the next slots, under the same rules as "Seeding from an explorable": a grounded front from the cell's situation, aimed at the wrong model, with one italic line naming it (*from your guess in the notebook: you expected the index to be used*). What the developer got right is not a candidate.
- A notebook that can't be read falls back to the picks alone, without comment.

## Seeding from a miss

`/study-flashcard --miss <what was missed>`: something that slipped through a real review, by the developer or by an agent, given as a diff, an MR (`gh pr diff <n>`), a file and line, or a description. **A miss from real work is the card most likely to pay off**, since it is exactly what the developer needed and didn't have.

1. **Find the idea.** Name in one sentence the general concept the miss turns on, one level up from this codebase (breadth first: roles, not products): "a guard added to the controller but not the background job" is "authorization belongs where every caller passes through".
2. **Suggest at most two cards:**
   - **A find-the-bug code card** when the idea can run in a runner (`code-cards.md`): the smallest code that shows the same bug, rebuilt from scratch, with nothing of the real codebase (names, schema, business rules) in it. Draft it with `check_code_card` as usual. Leave it out when the idea doesn't run.
   - **A why card** on the concept, from a situation like the miss, without naming the concept (`card-patterns.md`).
3. The rest is this skill as usual: pressure first, the cluster stop and duplicate check, the developer's pick. When the deck already holds the idea and it was still missed, say so: the card exists but didn't transfer, so suggest a find-the-bug or situation version of it rather than another card of the same shape.

## Guardrails

**Always:**
- Run the pressure preflight first, and `find_similar_cards` on every front before suggesting it.
- Let the developer pick. Nothing is created that was not picked.
- Prefer 2-3 cards. More only on explicit request, and never more than 5 in one go.

**Never:**
- Turn this into a walkthrough: no teaching sequence, no comprehension checks, no "explain it back". Point at `/study-walkthrough` instead.
- Create a card the duplicate check flags above 80% without the developer saying so explicitly.
- Suggest a card that fails the checks below, hoping the developer will fix it.

## Quality checks on every suggestion

These are the drafting side of `.claude/skills/references/card-quality.md`, which the card-quality gate holds every `create_card` and `update_card` to: a flawed card is refused with its flaws. Catching them in the draft saves the round trip; catching them in review costs months.

**Read `.claude/skills/references/card-patterns.md` before drafting**: the good and bad patterns, and what to reach for on code.

- **Count what is asked: exactly one.** A rider ("with its default", "and name the axis") or a chosen list ("three ways") is more than one, each its own card.
- **Count what the back says: nothing the front did not ask.** Cover each sentence: if the answer still stands, it is extra. A fix, a default, a name, an example sentence goes on its own card or goes away. The gate counts these on every write and refuses a card that fails.
- **One recall target.** No superlatives or judgments with several defensible answers ("the single most effective", "the best way"). Name the scenario or principle being tested instead.
- **Don't name the concept the answer turns on.** Describe the situation and let the developer recognise which idea applies; naming it is fine when the card is about the concept itself (`card-patterns.md`, "Let the developer recognise the concept").
- **Not a lookup.** A back that is only a value, spelling, default or API name a reference gives at once fails the gate (`lookup_fact`). Ask for the reason behind it.
- **Self-contained front.** Exactly one answer is right without seeing the back. "What is the private key used for?" could mean TLS, JWT or SSH. Write "In a TLS handshake, what does the server's private key do?". This *Ambiguous front* is the most common defect in the deck.
- **A back worth learning.** A precise one-liner is fine; a vague gesture ("store sensitive data in the database") is not.

## Developer preference: judgment over definitions

The developer wants cards that build **intuition and evaluation**: tradeoffs, when and why to choose X over Y, mental models, threat models, failure modes, concepts that travel across languages. Not exact syntax, flag defaults, method signatures or enum values a reference or LSP surfaces instantly.

### The definition trap

A September 2026 audit found 70% of the deck asking what something *is* and only 2% asking for a flag value. A definition card teaches the label, not a decision. **Suggest the judgment version first**, and the definition only when the term itself is what keeps failing to come back.

| Definition (weaker) | Judgment (stronger) |
| --- | --- |
| What is session fixation? | What does an attacker gain by fixing the session ID *before* login that they couldn't get after? |
| What is an "origin" in web security? | Two URLs differ only in port. Same-origin policy: blocked or allowed, and why? |
| What is the Composite pattern? | What does Composite buy you that a plain list of children doesn't? |

The strongest cards pair a **concrete front** (a real scenario to reason over) with a **transferable answer** (a principle that travels). Only 13% of the deck does both; that is the headroom.

### Breadth first: the most general concept before the specifics

The deck is for **width and systems thinking**: the general gist of how things work, kept for the long term. Details are looked up when needed, or added later on purpose.

- **First cards on a topic are its most general, most transferable concepts**: the ones that hold across vendors, languages and tools, and that explain other parts of the system (separate session layers, signature vs. audience, first-party vs. third-party cookies). Ask "would this still be true with a different product?" A yes is a first-round card.
- **Name the role, not the product.** "the identity provider", "the API", "the browser", not Auth0, Safari or Entra. A concrete scenario is still welcome; it just has to be portable.
- **Specifics come later, on request.** Vendor quirks, version gotchas, exact parameters and per-browser behaviour stay on the wiki page as reference. They become cards only when the developer deepens the topic (a second walkthrough, `/study-walkthrough` in Refresh cadence, a card note, "add the details") or asks for them, and only once the general card on the same idea exists and holds up in review.
- When a draft is specific, rewrite it one level up before suggesting it: "Why does Safari block Auth0's iframe check?" becomes "Why does a silent login check in a hidden iframe fail where third-party cookies are blocked?"


## Card Size & Scope: one question, short answer

Enforced at write time by `create_card`/`update_card`. A violating card is rejected.

| Rule | Limit | Measured on |
| --- | --- | --- |
| Answer length | **150 characters** | Visible text: markup and entities are not counted |
| Answer shape | **3 sentences** | Terminal punctuation, plus each `<li>` and `<br>` |
| Front | **one question** | Heuristic: 2+ question marks, or `and`/`or` + a question word |

Markup is free, so `<code>`, `<b>` and `<ul>` never cost budget. Fronts have **no** length limit: a grounded scenario front is good.

**Write the answer like this:** the shortest correct answer to this front, and stop. A "why" gets the causal steps it needs; a "what" gets no why, unless the front asks. No throat-clearing, no restated question, no summary sentence, no advice the front did not ask for.

Too long (300 chars), the last clause is filler:

> Access and manipulate sensitive data, make authenticated requests, and interact with the DOM. For example, a malicious script running on evil.com could extract banking details from your authenticated bank.com session, effectively seeing everything you can see and stealing your sensitive information.

On point:

> It acts as the user: anything the user can see or do, the script can.

### When a write is rejected

The error names the field and both remedies. In this order:

1. **Reduce.** Cut filler, the restated question, the trailing summary. Most size rejections are padding.
2. **Drop the extra question.** Keep the one the card is really about.
3. **Split** what the drop would lose, when no other card has it (check with `find_similar_cards`). A split off a reviewed parent passes `inheritFrom`.

Never rephrase just to slip past the check. The one-question check is a regex and can misfire: if it rejects a front that asks **one** question, show the developer the flagged phrase and let them decide. It already allows conjunctions that join subjects ("how do Bundler <b>and</b> Yarn resolve…").

## Code cards: when the answer can be run

When what's being learned is how code behaves and running it can tell right from wrong, suggest a code card: **read `.claude/skills/references/code-cards.md` first**. It has when to write one, the kinds and how to write them. In short, prefer `predict` and find-the-bug over blanks that test spelling.

- **Draft with `check_code_card`**, silently, before suggesting: read what each case really gives. Only a draft that passes is shown.
- **Suggest it rendered**, its kind named: the brief, the code with its blanks, the goals (hidden on `predict`) and the why, in the same numbered list as plain cards.
- **Create it with `create_code_card`**, which makes the same checks. Everything else in this skill applies: pressure, `find_similar_cards` on the brief, the developer's pick, the sync and the wiki link.

## Card Content Format: simple HTML, never markdown

Cards sync to AnkiWeb, and Anki fields are **HTML**: markdown renders literally, newlines collapse, and bare `<`/`>` parse as markup. Write every front and back in this subset:

- Line breaks: `<br>`, never bare newlines
- Inline code `<code>…</code>`; code blocks `<pre><code>…</code></pre>`
- Emphasis `<b>`, `<i>`, never `**` or `*`
- Lists `<ul>`/`<ol>` with `<li>`, never `- ` or `1. ` lines
- Literal angle brackets entity-escaped: `&lt;script&gt;`, typically inside `<code>`
- No markdown links and no `[[wikilinks]]`: wiki linkage lives in the page's `flashcard_ids`
- **No cloze deletions (`{{c1::…}}`) on these cards.** Question and answer only: a cloze hands over the sentence frame and tests recognition, not retrieval. `create_card` refuses them. Only code cards have clozes, written from their blanks (`create_code_card`). A card can't change kind later (plain or code): that takes a new card with `inheritFrom`.
- **No em dashes (`—`, `&mdash;`, `&#8212;`, `&#x2014;`), ever.** Write two sentences, or use a colon after a bold label. En dashes in ranges (`1–4`) are fine.

Show drafts rendered in chat, never as raw HTML. These rules are enforced by `create_card`/`update_card` with a per-field error; fix the draft per the error and retry. New cards should be born clean.

## Chaining

- **Into this skill:** Omvida's Add → Flashcards and a wiki page's "Cards on this page"; `/study-walkthrough` after exploring, with the explorable as context ("Cards from your misses?"); `/study` when a session exposes a gap.
- **Out of it:** `/study-walkthrough <topic>` to learn first or go deeper; `/study` to review the new cards. Offer each in one line at most, never both at once.
