# What is checked, and what is left

Observed on 2026-12-18 from a shared cloud address. Add the project's own platform if it is missing.

| Channel | Sources |
|---|---|
| domain | DNS (two resolvers), then a registrar (GoDaddy's public service), which also gives special prices, and the registry of the extension; the quick check asks the registry only about what the registrar left open |
| github, git-hosts | GitHub repositories and accounts; GitLab, Codeberg |
| npm, pypi, crates, rubygems, os-packages | packages, npm organisation; Homebrew, AUR, Debian |
| docker | Docker Hub accounts and images, Artifact Hub |
| homelab | awesome-selfhosted, selfh.st, Unraid, Home Assistant (HACS), LinuxServer, Umbrel, Proxmox scripts |
| mcp, huggingface | MCP registry; organisations, accounts, models, datasets, Spaces |
| social | Bluesky, Mastodon, Discord; X, YouTube and Telegram are only linked, to be looked at by hand |
| app-stores, web3 | App Store, Firefox, the VS Code marketplace only linked, to be looked at by hand; DefiLlama (only linked for a professional use), CoinGecko (powered by CoinGecko) |
| legal | world companies holding a LEI; trade marks in force of each market and international ones, by spelling and by ear (MarkMesh, some thirty offices; Markbase, daily, alone in the quick check of the US, then to confirm "free"; with an account, what INPI finds is added for French, EU and international marks); with FR or EU in the markets: French companies (Sirene) and French marks, read by several readers in the full check, for each forgets some |
| always | Hacker News; English and French Wiktionary (`taken` there means the word exists: read what it means) |

Known traps

- Some country registries are missing from the official list; tools that read "not found" as "free" get them wrong. Here the registry must prove it is one before its "not found" is believed.
- Absent from the DNS does not mean free. Free at the registry does not mean for sale at the ordinary price: names may be reserved or "premium". The registrar settles it, and the script asks it.
- That registrar answers "not available" for extensions it does not sell (.fi, .lu, .re, .so…) as for names already taken. The script first tries an invented name in each extension: where even that one is refused, it concludes nothing.
- One operator (Identity Digital) runs hundreds of extensions, .io, .sh and .tools among them, and pauses addresses for hours. It is asked last, when neither the DNS nor the registrar has answered.
- MarkMesh shows ten marks at most per search. When the ten are identical, others may be hidden: the answer is `?`, not "free". Its copies are one or two months old for most offices, a year for the United Kingdom, too old to conclude "free"; its terms reserve the service to professional use, and the script calls it only for a person who acts as a business (`professional` in the brief). Otherwise French marks are read on pareil-au-meme.fr and US marks on Markbase, each "free" of the full check then says that one reader could not tell, and the other registers answer `?` unless an INPI account reads them (EU, international).
- The French list (pareil-au-meme.fr) shows 25 marks at most for each degree of likeness: the nearest ones of a common sound can be cut, and change from week to week. MarkMesh sometimes knows a mark of the same sound, in force and in the classes, that it does not show. The quick check stops at the first reader that answers, this one first; the full check asks them all, unless one already says `taken`.
- PyPI and npm are checked by package name: a publisher of the same name with other packages slips through. The web search catches it.

Left to you

- **Homonyms on the web**, the check that matters most: the name with the field, then the name alone, then the spellings people would type.
- **Sites that cannot be read reliably**: X, Instagram, Reddit, TikTok, LinkedIn, Twitch, Product Hunt, Play Store, Chrome Web Store, GHCR. Give the link, conclude nothing. If the session has a web reader able to open them, use it, and compare with an invented account before believing it.
