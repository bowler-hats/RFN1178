# RFN1178, Request For Names

**A skill for Claude that finds a name you want to carry, and checks that you can.** For a project, a tool, a package, a domain or a brand.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/choice-page-dark.png">
  <img src="docs/choice-page-light.png" width="100%" alt="The choice page of a made-up search: on the left, names to judge with the buttons no, maybe and yes; on the right, the tree of the names that led to them, and the card of one name.">
</picture>

## Why it exists

Ask an AI for a name and it gives everyone the same ones, unchecked. Look by yourself and you ask dozens of sites one by one, often to learn that the name you now love was taken all along.

RFN1178 joins the two halves: Claude invents from your project and your tastes, you react, a script checks. You judge names within minutes, and the slow checks are kept for the few you like.

## What it does

- [Finds a name](plugin/skills/rfn1178/guide/find-a-name.md), wave after wave, on a page where you say yes, maybe or no.
- [Says whether a name is taken](plugin/skills/rfn1178/guide/check-a-name.md): domains, code hosts, packages, social accounts, companies, trade marks.
- [Compares what a domain costs](plugin/skills/rfn1178/guide/check-a-name.md#compare-the-price-of-a-domain), renewal included.
- [Lists what a renaming would touch](plugin/skills/rfn1178/guide/come-back-or-rename.md#rename-something), without changing anything.
- [Remembers your tastes](plugin/skills/rfn1178/guide/tastes-and-secrets.md) from one search to the next.

## Install

It needs Python 3.9 or later, and a session that may reach any site: [how to open it](plugin/skills/rfn1178/guide/problems.md#open-the-web-on-claudeai). Without that, names are marked `?`, never “free”. No account and no key is needed.

It comes from the [catalog of Bowler Hats plugins](https://github.com/bowler-hats/bowler-hats-plugins), which follows each published version.

**In Claude Code**

```
/plugin marketplace add bowler-hats/bowler-hats-plugins
/plugin install rfn1178@bowler-hats-plugins
```

**On claude.ai**: on the Plugins page, **Add > Add marketplace**, enter `bowler-hats/bowler-hats-plugins`, then install the plugin.

Then ask in your own words, in English or in French: “Find a name for this project.”

<details>
<summary><b>Other ways</b>: without the catalog, or without Claude</summary>

**As a skill, without the catalog**, to replace by hand at each version:

```bash
git clone --depth 1 https://github.com/bowler-hats/RFN1178
git -C RFN1178 archive --prefix=rfn1178/ -o ../rfn1178.zip HEAD:plugin/skills/rfn1178
```

In the Claude app, [upload the archive as a skill](https://claude.com/docs/skills/how-to). In Claude Code, unzip it in `~/.claude/skills/`.

**In a terminal, without Claude**: the checks alone, not the ideas.

```bash
git clone --depth 1 https://github.com/bowler-hats/RFN1178
python3 RFN1178/plugin/skills/rfn1178/scripts/names.py quick lantern --tlds dev,app --channels npm,pypi
```

</details>

**Updates**: in Claude Code, turn on automatic updates for this marketplace (`/plugin`, Marketplaces), or run `/plugin marketplace update bowler-hats-plugins`. On claude.ai, turn on **Sync automatically**, or select **Check for updates**.

## Before you start

- **Checking a name shows it to outside sites.** For a secret project, say so before any check: [some sites still see the name](plugin/skills/rfn1178/guide/tastes-and-secrets.md#keep-a-project-secret).
- **It uses the accounts it finds**, GitHub or INPI, [to search](docs/sites.md#the-accounts-it-uses).
- **A verdict is a signal, not legal advice.** For a commercial name, see a trade mark professional before filing.
- **It never buys or reserves anything.**

## How it is made

A text tells Claude the method; a Python script, with no library, holds the procedure and refuses what comes too early; the choice page is a single file. [Diagram of a search](docs/how-it-works-light.svg).

| | |
|---|---|
| [`plugin/`](plugin) | all that an installed copy receives; the next three lines are in it |
| [`SKILL.md`](plugin/skills/rfn1178/SKILL.md) | the method Claude follows |
| [`scripts/`](plugin/skills/rfn1178/scripts) | the procedure, the checks and the page; start with `names.py` |
| [`references/`](plugin/skills/rfn1178/references) | what Claude opens when needed |
| [`tests/`](tests) | `python3 tools/tests.py` runs them all, offline; the page tests need [Playwright](tests/requirements.txt) |

[Contributions](https://github.com/bowler-hats/.github/blob/main/CONTRIBUTING.md) · [Security](https://github.com/bowler-hats/.github/blob/main/SECURITY.md)

## Go further

**[User guide](plugin/skills/rfn1178/guide/README.md)**, by what you want to do · [Sites and accounts](docs/sites.md) · [Versions](https://github.com/bowler-hats/RFN1178/releases)

## License

Copyright (C) 2026 Bowler Hats. [GNU Affero General Public License v3.0](LICENSE), that version only: use it, change it, share it under this same license, with its source. Whoever lets others use a changed version over a network must offer them its source too. It covers the skill, not the names you find with it. The choice page embeds the [Literata](https://github.com/googlefonts/literata) typeface, under the [SIL Open Font License 1.1](plugin/skills/rfn1178/scripts/literata-licence.txt).
