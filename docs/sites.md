# Sites and accounts

[Back to the README](../README.md)

Checking a name shows it to outside sites: DNS resolvers, domain registries, registrars, code hosts, package registries, and others that depend on the project. This repository holds no copy of their data. Each check leaves from your computer, or from your Claude session, at a pace meant to stay within each site's known limit ([`references/pacing.md`](../plugin/skills/rfn1178/references/pacing.md)). None of these sites is affiliated with this project.

For a secret project, see [the guide](../plugin/skills/rfn1178/guide/tastes-and-secrets.md#keep-a-project-secret).

## The accounts it uses

It uses the accounts it finds; none is needed ([`references/accounts.md`](../plugin/skills/rfn1178/references/accounts.md)).

- **GitHub**: with a `GITHUB_TOKEN` or `GH_TOKEN` in the environment, or GitHub's own program `gh` signed in, the GitHub searches run under your account, read-only.
- **INPI**: an account set up for this skill, in the environment or in the keychain of a Mac, is used for trade marks.

## Sites with terms of their own

- **Trade marks**: [MarkMesh](https://markmesh.com/terms) reserves its service to professional use. It is asked only if you act as a business: Claude takes that for granted for a commercial project alone, so tell it if that is wrong. Without it, French and US marks are still read elsewhere; the EU and international registers need an INPI account, and the others are left for you to open.
- **Sites it only links to**: X, YouTube, Telegram and the VS Code marketplace do not want programs reading their pages. You get the address, and look yourself. The same goes for [DefiLlama](https://defillama.com/terms) if you act as a business, its terms being for personal, non-commercial use.
- **Crypto projects**: powered by [CoinGecko](https://www.coingecko.com/).
- **If you build an online service on this skill**, your customers' questions become yours. As read on 2026-12-27, [GoDaddy](https://www.godaddy.com/en/legal/agreements/godaddy-api-terms-of-use) wants a written authorization before its API is made available to others; MarkMesh allows it if each record keeps its source; [Markbase](https://markbase.co/terms) forbids reselling its raw data as a competing service. Read the terms of the others too.
