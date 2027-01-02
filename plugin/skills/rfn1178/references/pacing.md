# Pace kept by the script

Read on 2026-12-18. A limit applies to an address; in the cloud or behind a VPN others have already spent part of it. The script stays below, keeps its count across runs, and obeys `Retry-After` (for GitHub, `X-Ratelimit-Reset` too): a site that asks to stop is left alone, and its checks answer `?` unless another service offers the same information openly under its own terms (a registrar for a domain). Reaching the same site through another address is not an answer.

| Site | Known limit | Where it comes from | Kept here |
|---|---|---|---|
| Identity Digital (.io, .ai, .tools…) | 10/s written for WHOIS; a third-party tool that held to it was banned for 23 h | identity.digital/help-articles/whois-faq; github.com/maximilianfeix/shortfree | asked last, 1 every 12 s, 4/min |
| Google (.dev, .app, .page) | "no usage limits" in its documentation, refusals measured at 10/s | developers.google.com/domains/rdap/doc/usage; same tool | 1/s, 40/min |
| Verisign (.com, .net) | not published | — | 2/s, 60/min |
| CentralNic (.xyz, .art…) | 1,800 per 15 min for WHOIS | centralnicregistry.com/policies/whois-guidance | 120 per 15 min |
| GitHub search | 10/min, 30 with a token or `gh`; the limit is told by a 403 or a 429 | docs.github.com/rest/search, docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api | 8 or 25/min |
| Hugging Face | 500 per 5 min without account | huggingface.co/docs/hub/rate-limits | 250 per 5 min |
| Docker Hub | 180 per window of about a minute | response headers | 90/min |
| Mastodon | 300 per 5 min | response headers | 150 per 5 min |
| App Store | about 20/min | Apple's documentation, quoted on stackoverflow.com/q/12596300 | 12/min |
| French marks (pareil-au-meme.fr) | 20/min | github.com/samuelbelolo/pareil-au-meme-mcp | 18/min |
| French companies (recherche-entreprises.api.gouv.fr, run by the State) | 7/s for an address, 30/s for a whole network, "probable on public clouds" | its documentation, read on 2026-12-23; connections from a cloud address may be cut | 180/min |
| French companies, second reader (Opendatasoft) | 10,000 a day on that register, shared by all who ask: it can be spent before the day ends | its own refusal | 60/min, only when the first is silent |
| X | its robots.txt leaves out every robot, and its pages answer the same to any name | x.com, publish.x.com and api.x.com/robots.txt, read on 2026-12-23 | never asked: the page gives the address |
| YouTube | its terms forbid automated access, public search engines and written permission excepted | youtube.com/static?template=terms, read on 2026-12-29 | never asked: the page gives the address |
| Telegram (t.me) | its terms allow its content to people using it and to its clients, bots and mini apps | telegram.org/tos/content-licensing, read on 2026-12-29 | never asked: the page gives the address |
| VS Code marketplace | its terms forbid gathering data otherwise than through its public interfaces, scraping included | Marketplace terms of use, art. 1.f (June 2021), read on 2026-12-29 | never asked: the page gives the address |
| DefiLlama | its terms allow its public API, for a personal, non-commercial use | defillama.com/terms, art. 7 and 8, read on 2026-12-29 | 60/min; never asked for a professional use: the page gives the address |
| GoDaddy domain service | 3,000 per half minute in its answers, 60/min in the terms of its API | response headers of mcp.godaddy.com; godaddy.com/en/legal/agreements/godaddy-api-terms-of-use, read on 2026-12-27 | 60/min, 50 domains each; asked before the registries in the first check |
| npm | no figure a minute; five million a month is "unreasonable" | docs.npmjs.com/policies/open-source-terms | 240/min |
| PyPI | none at the edge; asks for a client that caches and does not hammer | docs.pypi.org/api, read on 2026-12-22 | 240/min |
| MarkMesh (trade marks) | 10/min without account | response headers; markmesh.com/get-started.md | 8/min, for a professional use only (its terms, art. 1) |
| Markbase (US marks) | 30/min, 1,000 a month without key | markbase.co | 20/min; the quick check reads it alone, the full check before saying "free" or when MarkMesh is silent |
| INPI | 10/min: beyond, its terms of use speak of a substantial extraction, which they forbid; the same sentence also counts more than 10% of the yearly flow of data in a year; no daily figure for trade marks (10,000 calls a day is for companies); 200 marks an answer. Its search also answers 405 by spells, a code its documentation does not list: probably down, not established. 522 now and then, after 20 seconds: its server is out of reach, which is no refusal | data.inpi.fr/content/editorial/cgu, art. 6.1 (January 2023); technical documentation of the API PI (2021); tried with a real account in December 2026; signa.so/offices/inpi-fr (a competitor, December 2026) reports 500 and 405 all through 2026 | 8/min, one call for the French, EU and international registers, a few more for a very common word; one second try after 522; ten minutes of rest after 405, 429, a server error or no answer; the readers without account are asked in any case |
| GitLab | one-hour refusal seen from a shared address | response headers | 10/min |
| Google and Cloudflare DNS resolvers | no verified figure | — | 600 and 300/min; a resolver named by the person, 60/min |
| Discord, Wiktionary, Codeberg, CoinGecko, LEI registry | no verified figure | — | 5 to 30/min, by caution |
| All others | no verified figure | — | 60/min, 3/s at most |

## DNS resolvers

The script asks Google's public resolver, then Cloudflare's when the first says nothing. Another choice goes in the environment variable `NAMING_RESOLVERS`: https addresses that answer in JSON, separated by commas, asked in that order. Default: `https://dns.google/resolve,https://cloudflare-dns.com/dns-query`. Each is first tried on `example.com`: one that refuses, keeps silent or does not find it is named on the error output and left out of the run; when all fail, all are named and still asked. A silent one costs about five seconds for each of its IP addresses, once a run; when all are silent, every domain waits for them. An address that is not https, or holds a `?`, a `#` or a space, stops the command.

Adding a site means reading its terms, finding its limit (headers, documentation), and writing it here and in `PACE` (`scripts/net.py`). A site whose terms refuse such a reading is linked, never asked (`by_hand`, `scripts/sources.py`).
