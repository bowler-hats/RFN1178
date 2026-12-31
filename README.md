# RFN1178, Request For Names

**A skill for Claude that finds a name you want to carry, and checks that you can.** For a project, a tool, a package, a domain or a brand.

Claude invents, you react, a script checks. You see names within minutes; the slow checks are kept for the few you like.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
  <img src="docs/how-it-works-light.svg" width="100%" alt="Six steps shared between you, Claude and the script: brief, names, quick check, your opinion, full check, adoption. Your opinion opens a new wave of names until one is adopted. Below: where your tastes, the search and the choice page are kept.">
</picture>

## Use it

Ask in your own words, in English or in French:

- “Find a name for this project.”
- “Is *lantern* taken, as a package and as a .dev?”
- “I want to rename this tool. What carries the old name?”

## Install it

It needs Python 3.9 or later and nothing else: no package, no account, no key. The checks need an open network; without it, a name is marked `?`, never “free”.

It comes from the [catalog of Bowler Hats plugins](https://github.com/bowler-hats/bowler-hats-plugins), which follows each published version.

- **In Claude Code**:
  ```
  /plugin marketplace add bowler-hats/bowler-hats-plugins
  /plugin install rfn1178@bowler-hats-plugins
  ```
  To get updates automatically, turn on automatic updates for this marketplace (`/plugin`, Marketplaces); otherwise, run `/plugin marketplace update bowler-hats-plugins`.
- **On claude.ai**: on the Plugins page, **Add > Add marketplace**, enter `bowler-hats/bowler-hats-plugins`, then install the plugin. To get updates automatically, turn on **Sync automatically**; otherwise, select **Check for updates**.

Without the catalog, as a skill to replace by hand at each version:

1. Make the archive:
   ```bash
   git clone --depth 1 https://github.com/bowler-hats/RFN1178
   git -C RFN1178 archive --prefix=rfn1178/ -o ../rfn1178.zip HEAD:plugin/skills/rfn1178
   ```
2. In the Claude app, [upload it as a skill](https://claude.com/docs/skills/how-to). In Claude Code, unzip it in `~/.claude/skills/`.

## Where is my page of tastes?

What you like in a name is kept in one short text, so that you do not have to say it twice. **It is yours alone, and never in this repository.** It starts with your first search, and gains the name you adopt; anything else is added only if you agree.

- **On claude.ai**: among your artifacts, the private page titled **Naming preferences (RFN1178)**, once Claude has published it for you.
- **On your computer**: `naming-preferences.md`, in `~/.config/rfn1178/`, or in the `rfn1178` folder inside `~/Claude/` or `~/Documents/Claude/`.
- **Or ask Claude**: “show me my naming preferences, from the rfn1178 skill”.

These are two copies. On your computer, Claude reads the file. In the cloud, or on a computer that has none, it looks for the page by itself.

## Good to know

- **Checking a name shows it to outside sites**: DNS resolvers, domain registries, registrars, code hosts, package registries, and others that depend on the project.
- **It uses the accounts it finds.** With a `GITHUB_TOKEN` or `GH_TOKEN` in the environment, or GitHub's own program `gh` signed in, the GitHub searches run under your account, read-only. An INPI account set up for this skill, in the environment or in the keychain of a Mac, is used for trade marks. Neither is needed ([`references/accounts.md`](plugin/skills/rfn1178/references/accounts.md)).
- **For a secret project, say so before any check, and let Claude open a full search**: a quick “is it taken?” has no secret mode. DNS resolvers and domain registries still see the name. So do company and trade mark registers, unless you ask to ignore trade marks. Claude asks before any web search.
- **A verdict is a signal, not legal advice.** For a commercial name, see a trade mark professional before filing.
- **It never buys or reserves anything.** It tells you what to reserve, and at what price.

## The sites it asks

This repository holds no copy of their data. Each check leaves from your computer, or from your Claude session, at a pace meant to stay within each site's known limit ([`references/pacing.md`](plugin/skills/rfn1178/references/pacing.md)). None of these sites is affiliated with this project.

- **Trade marks**: [MarkMesh](https://markmesh.com/terms) reserves its service to professional use. It is asked only if you act as a business: Claude takes that for granted for a commercial project alone, so tell it if that is wrong. Without it, French and US marks are still read elsewhere; the EU and international registers need an INPI account, and the others are left for you to open.
- **Sites it only links to**: X, YouTube, Telegram and the VS Code marketplace do not want programs reading their pages. You get the address, and look yourself. The same goes for [DefiLlama](https://defillama.com/terms) if you act as a business, its terms being for personal, non-commercial use.
- **Crypto projects**: powered by [CoinGecko](https://www.coingecko.com/).
- **If you build an online service on this skill**, your customers' questions become yours. As read on 2026-12-27, [GoDaddy](https://www.godaddy.com/en/legal/agreements/godaddy-api-terms-of-use) wants a written authorization before its API is made available to others; MarkMesh allows it if each record keeps its source; [Markbase](https://markbase.co/terms) forbids reselling its raw data as a competing service. Read the terms of the others too.

## What is in here

| | |
|---|---|
| [`plugin/`](plugin) | the skill (the next three lines) with its license, and the manifest ([`plugin.json`](plugin/.claude-plugin/plugin.json)) that makes it a Claude plugin |
| [`SKILL.md`](plugin/skills/rfn1178/SKILL.md) | the method Claude follows |
| [`scripts/`](plugin/skills/rfn1178/scripts) | the procedure, the checks and the choice page; start with `names.py` |
| [`references/`](plugin/skills/rfn1178/references) | what Claude opens when needed: registrars, regions, accounts, sources of ideas |
| [`tests/`](tests) | `python3 tools/tests.py` runs them all, offline; the page tests need [Playwright](tests/requirements.txt) |
| [`docs/`](docs) | the diagram above, drawn by `tools/diagram.py` |

## License

Copyright (C) 2026 Bowler Hats. [GNU Affero General Public License v3.0](LICENSE), that version only: use it, change it, share it under this same license, with its source. Whoever lets others use a changed version over a network must offer them its source too. It covers the skill, not the names you find with it. The choice page embeds the [Literata](https://github.com/googlefonts/literata) typeface, under the [SIL Open Font License 1.1](plugin/skills/rfn1178/scripts/literata-licence.txt).

Security problems: see the organization's [security policy](https://github.com/bowler-hats/.github/blob/main/SECURITY.md). Contributions: see the organization's [contribution note](https://github.com/bowler-hats/.github/blob/main/CONTRIBUTING.md).
