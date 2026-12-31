---
name: "rfn1178"
license: "AGPL-3.0-only, copyright (C) 2026 Bowler Hats, full text in LICENSE"
description: "Find, sort and check a name for a project, tool, package, domain or brand: ideas tuned to the person's taste, then checks on domains, code hosts, registries, social accounts, companies and trade marks. Use it whenever someone looks for a name, wants to rename a project, asks whether a name is taken or which extension to choose, or starts a project that has no name, even without the word 'naming'. En français : trouver un nom de projet, de domaine ou de marque, renommer, vérifier si un nom est pris. Not for renaming variables or files in code."
---

# RFN1178, Request For Names

The goal is a name the person wants to carry, and can carry. Desire first: a free but dull name is useless. Checks rule names out; they never choose.

Answer in the person's language. Every name or list given in this skill is an example: it shows a direction and bounds nothing.

## Who does what

`scripts/names.py` holds the procedure: shapes, checks at each site's pace, verdicts, log of the opinions. It refuses what comes too early, and says why: follow its refusals, and do not check by hand what it checks. Yours: understanding the project, inventing, judging whether a homonym (the same name, already carried by something else) is in the same field, understanding why a name pleases.

Run `python3 ${CLAUDE_SKILL_DIR}/scripts/names.py` (beside this file: `scripts/names.py`) from the project's folder; `--help` lists the commands. It needs Python 3.9 or later. A run stops after 100 seconds; the same command goes on from there. If nearly everything answers `?`, the network is closed here: say so, go on with ideas and taste, and leave the checks for a session where it is open.

**Never leave the person waiting without knowing why.** They see neither the commands nor their output. Before `screen` or `check`, ask `--plan` and pass it on in one line: what is being done, on how many names, how long, what slows it down. `screen` handles some twenty names in about a minute, less when it is no brand; beyond that, or for a `check` with trade marks, work in slices (`--budget 45`) and between two of them say in a line what fell and what stands out. Announce web searches too, they take as long. Propose to skip what is slow and does not matter to them.

- Only one question, "is X taken?": `quick NAME --tlds … --channels …`, then a web search for homonyms. Add `--markets EU,US --classes 9,42` when trade marks matter, and `--professional` if the person acts as a business. Stop there.
- Renaming: `rename OLD` lists what carries the old name. Show it, with the effort each line asks, then follow the steps below. The renaming itself is another piece of work, on the person's word.
- A question on how to use this skill ("how do I take up a search again?", "what does *close* mean?"): answer from the `guide/` folder, beside this file, in the person's language: its `README.md` says which page. Do not start a search.

## 1. Brief and taste

Run `prefs` first: it finds the person's tastes wherever an earlier session left them, and says what to do with them. No wave is accepted while none is on record; at a first use, `prefs --none "where it was looked for"` says so once the search is started. When there is none here, or where files vanish with the session (a cloud session), it names the places to look in, their private web page of tastes first: look there, without asking the person where the file is, nor making it a subject of conversation.

Read what exists (README, notes, conversation) and infer the brief. Then ask everything in one message: what is missing and would change the names and, with no taste on record, three names they like and two they dislike, **with the reason**. Their rules override the defaults of step 2.

```json
{"project": "…", "gesture": "one concrete verb: what it does", "character": "what sets it apart, and its tone",
 "unique": "what is true of it and of none of its neighbours",
 "exposure": "personal | open-source | commercial", "channels": ["github", "docker", "domain"],
 "neighbours": ["ten to twenty projects of the same field, found by a search, three at least"],
 "markets": ["CA", "US"], "classes": [9, 42], "trade_marks": "ignore | signal | block", "professional": "true or false; left out, true for a commercial project alone",
 "my_accounts": ["accounts to ignore"], "confidential": false,
 "old_name": "for a renaming", "old_flaws": "what bothers them in it: length, spelling, how people say it, what it evokes", "language": "en or fr, the person's: the page is written in it"}
```

- The **gesture** opens metaphors; a category ("server", "AI tool") closes them. For a company, it is its stance with clients, which lasts, rather than the trade or the products of the day: a firm outgrows them, and its name must not hold it back.
- **A renaming** asks two questions before any name: what bothers them in the old one (`old_name`, `old_flaws`), and what it did well (in `character`).
- **Unique** is what the names are drawn from. When it is also true of a neighbour, or lists several trades at once (it sorts, it prints, it sends), the names come out weary: look again at who uses it, from where, and what it refuses to do.
- **Neighbours** show what is worn out. The script finds the pieces of words they share, and flags the names that carry one; read their meanings yourself (hunting, speed, sorting…), tell the person which fields are full and which one nobody uses, and start from there.
- **Channels** are where the name will be typed or published: `github git-hosts npm pypi crates rubygems os-packages docker homelab mcp huggingface app-stores social web3 domain`. Take every one that applies; a self-hosted tool wants `docker` and `homelab`. A domain is not always needed: a private service lives well on an existing subdomain.
- **Markets**, two-letter codes or `EU`, are where the name will be used, not where the person lives: trade marks follow use. Residence or nationality matters for another question, the right to some country extensions.
- **Trade marks** weigh what the person decides. `ignore`: not searched, the default for a personal project. `signal`: an identical one is mentioned and rejects nothing, the default for open source. `block`: an identical one rejects, the default for a commercial name. They are by far the slowest check, so `check` reads them for four names at most: ask when the answer is not obvious.
- **Professional**: whether the person acts as a business. MarkMesh, the only reader without an account of most registers, admits no other use, so it is asked only then; DefiLlama, for the opposite reason, is then only linked. Left out, it is true for a commercial project alone: ask when trade marks count and it is not obvious, and never write `true` to obtain an answer.
- **Confidential**: no code host, social site or registrar then sees the name; DNS resolvers, domain registries and the services that publish company and trade mark registers still do. Say so. A web search reveals the name too: ask before making one.

`start --brief brief.json`. `brief --set` corrects it under way.

## 2. Territories, then names

**Draw from two wells.** `"drawn": "person"` is a name that comes from their tastes: the worlds, sounds, references and values on record, whatever the project does. `"drawn": "project"` comes from what it does. The first wave holds a third at least of each, or the script refuses it; `answers` then counts which one pleases, and the next waves go there. A brand most often lives on the first, a tool on the second.

Choose 4 to 6 territories: angles that tie the gesture, or a taste, to a world (a trade, an instrument, a place, a work, a number). `references/idea-sources.md` lists families; open at least one that is neither there nor in the adopted names, and take at most one from Greek and Roman myth, the most exhausted source in software.

Write down the ten names that come at once and strike them out: a model gives everyone the same ones. Then produce about sixty, and hand the best twenty to thirty to the script. Go for the secondary character, the object, the place, the trade word, the spare part.

**How deep the wink goes depends on where the name will live.** A name typed every week, or lost in a long list (a skill, a plugin, a command), must let its function be heard: people forget it otherwise. A brand met once and explained can go further.

Defaults, by weight, when the person has no rule of their own:

1. **Two layers**: the name stands alone for whoever knows nothing, and a second reading, tied to the gesture, rewards the insider. Surface only is an empty brand; wink only is a private joke.
2. Flows when spoken, in the person's language and in English. Short: two syllables, three is fine.
3. Spelled right after being heard once.
4. Findable in a search engine: not a common word alone.
5. No awkward meaning in major languages.

`add candidates.json`, a list of `{"name", "territory", "drawn", "surface", "second", "source", "weak"}`: what anyone understands, what the insider reads in it, where that is proved, its weak point. A name already proposed is refused, with the wave and the opinion it got: find another, an old name is not a new idea. `add FILE --update` corrects a description; with `"keep": "reason"`, it defends a name blocked as worn out or too close to a neighbour, or one with no free domain. Each `add` of new names opens a wave; `--same-wave` completes the current one, to replace what was refused for instance. Read the last lines: they name what was refused. An invented word is said to be invented.

An **acronym** goes in its own field, `"acronym": "PINE Is Not Elm"`: the script checks that its letters give the name, and the page shows it. A wave of acronyms is made of new words, invented or found, never of names already proposed; `--update` gives an acronym to a name already there only when the person asks.

## 3. Extensions and quick check

If `domain` is a channel: the extension is part of the name, chosen **for this project** from its theme, scope and audience. None is better in itself; a country, a trade, a circle or the plainest one can be the best. Read the whole list given by `tlds`, keep 8 to 12 of different kinds, then `tlds --set`. Look at the renewal price and at who may register. `prices EU,FR` compares the registrars of the person (the line "My registrars" of the preferences) and the public lists: first year, renewal, recovery of a lapsed name. The script tries on its own the cuts where the extension finishes the word.

`screen` makes the quick check, domains and main registries, of all the names together. Names with no free domain stay in reserve: ordinary words most often. Then present, at once: the slow checks wait for an opinion. A question that met a passing refusal stays `?`, never "free": `screen` run again later asks those, and nothing else.

**A brand (`trade_marks: block`) is shown only once its plain conflicts are known**, for a name already carried by a neighbour should never have been liked. Where the market has a register that answers in a second (France, marks and companies; United States, marks), `screen` reads it too, and sets aside an identical or same-sounding mark in the classes. Then make the homonym search below for the names worth showing: until it is recorded, they wait in reserve. The other registers, slow, still wait for an opinion.

**For the names they like** (`yes`, then `maybe`), before the next wave:

- **One web search each**, unless it was made before showing them, by eight at most (a search tool refuses more at a time), three results a name, short extracts: the name with the project's field. Record it with `homonym NAME --verdict none|other-field|same-field --evidence "address, or words searched"`, adding `--near` for names of the field that sound alike. For a confidential name the person does not want searched: `--verdict not-searched`. Do it as soon as the opinion is given: people grow attached fast, and a name that a neighbour already carries has to be taken back. If a name you are about to present is one you know in this field, say so with it.
- **Verify the second layer at its source** (a dictionary of the language, the page of the work): models invent meanings for rare words very convincingly, and the whole point of the name rests on it. One request at a time; if a dictionary refuses, take another. Record the address in `source` with `add FILE --update`; left empty, it is shown as "not verified", which is how names are first presented.

## 4. Present, listen, start again

`show` prints the names that passed the quick check; each says what was not searched (homonyms, second layer): pass that on once for all of them. Say which one you would take and why, and give the person the page (next section). Without a page, give the names ruled out too, from `rejected`, each with its reason: the script is prudent and knows nothing of what the person accepts. If they want one back, record it and go on, without arguing a second time.

Opinions come from the page or from the conversation: `react NAME yes|maybe|no|accept|note|adopt --why "…"`.

- `yes`: five or six names close to it. `maybe`: two or three further off. `no`: nothing more of that family, unless the comment asks for something else ("no, but shorter"): follow the comment, not the name.
- `accept` brings back a name that was ruled out, for all that is known that day: a conflict found later, a mark in another register included, sets it aside again; `note` is a comment on that name alone; `adopt` ends the search, only on the person's word: a yes is not a choice yet.
- The reason (sound, reference, tone) matters more than the degree.
- What they say of the search as a whole, or of their tastes, goes in `note "…"`, never on a name: it has its place on the page, and `note` alone lists it again.

Say what you understood in one line, then make a new wave, plus two or three names against the grain. In the candidates file, `"from"` names the one whose opinion led to each, or says in a few words where the idea came from ("new angle", "their idea"): the tree on the page is drawn from it. Two waves in a row without a yes: the script refuses the third until a yes given aloud is recorded or, when there was none, until the brief is reviewed with the person (`brief --set`, or `brief --keep "why it stands"` and other territories). Tell them so plainly: what the names are drawn from is at fault, not the length of the list.

**The file of tastes stays short.** Opinions on names stay in the search; only an adopted name is logged by the script. When a search ends or is put aside, propose two or three lines on what it taught (sounds, worlds, what tires them), never a list of names, and write them only once the person agrees: edit the first file `prefs` names, then run `prefs` to spread it, and follow what it says to keep it where files vanish. Same thing for a rule of taste.

Stop when a name is adopted.

## The page

A search lasts, and nobody wants to dig through a conversation for what was already turned down. After each command the script rewrites `naming-board.html` beside the campaign: the names by state, the tree they form, the card of each one, where the person says yes, maybe or no and comments. `naming-board.md` is the same, to read only.

After the first `show`, give it by the first way that works here, and say once where it is and how to answer:

1. published as a private web page (artifact): read `references/board.md` before, for the database that saves each click;
2. `naming-board.html`, opened in their browser: it offers the opinions as a text to copy into the conversation;
3. `naming-board.md`, with the opinions given in the conversation.

Send the file, never its text. Put what comes back in a file and give it to `answers FILE`, **before any new wave**: it keeps what is new and says where to dig. Once published, `board --url ADDRESS` keeps the address in the search. After each wave, publish again at the same address, rather than at each small correction, and keep the message short: what is new, your pick, the question. The page holds the rest.

**Taking up a search in a new session**, before anything else: find its page, `resume` it, then read the opinions given since (`references/board.md`). Nothing is copied by hand, and the person is asked nothing.

When the search ends, ask whether to keep the page or delete it. Keeping it saves the reasons for the day someone asks "why not X?". Delete only on their word.

## 5. Finalists

`check NAME` on the two or three they like best, then `report`. It asks the registries about the domains a registrar called free, save the few registries that ban easily (.io, .sh, .tools…). Unless trade marks are ignored, the script also reads the registers of the markets it may ask (see **Professional**), for four names at most at once (`--marks` lifts that); read the regional notes it names when they block. Open a register by hand only where it found a mark or could not read, look at who owns it and for what, and record it: `marks NAME --market CA --result none|close|blocking --evidence "…"`. That judgement replaces the script's.

**A longer mark that holds the name is for you to read**, not for the script to judge: a firm of the same trade called "X Studio" is a conflict where "Port X", a harbour, is not. It comes out as `close`, to be read and recorded with `marks`.

`taken`: the identifier itself is gone. `used`: the same name exists under another owner. `close`: a name contains it or resembles it, or the same name exists where it may weigh less (a repository with few stars, a mark in other classes, an international mark); on GitHub, the quick check also says it when it found no followed repository of that name. `free`: the source answered and does not know it. The quick check looks only for GitHub repositories with ten stars or more; `check` looks for all of them. `?`: not verified, never to be called free; offer what would lift it, a free account when it truly changes the result (`references/accounts.md`), another reader for a blocked site (`references/platforms.md`), or the link to open.

A verdict is a signal, not legal advice; for a commercial name, recommend a trade mark professional before filing. Reserve and buy nothing: give the ordered list of what to reserve the same day, with for the domain the price at their registrar on that day, renewal included, and what protects it there (`references/registrars.md`).
