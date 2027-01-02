# Check a name
<!-- covers: quick links -->

[All the guide](README.md)

Say the name and where you would use it: “Is *lantern* taken, as a package and as a .dev?” Add “with trade marks, in the EU and the US” if they matter. Claude also searches the web for others who carry the name in your field, and gives the address of the registers it cannot read.

Checking a name shows it to outside sites: for a secret project, [read this first](tastes-and-secrets.md#keep-a-project-secret).

## What a result means

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/bowler-hats/RFN1178/main/docs/guide/results-dark.png">
  <img src="https://raw.githubusercontent.com/bowler-hats/RFN1178/main/docs/guide/results-light.png" width="540" alt="The card of a made-up name: taken on npm, used by another on GitHub, belljar.garden and bell-jar.garden free, PyPI not verified.">
</picture>

| In the conversation | On the page | Meaning |
|---|---|---|
| **taken** | taken (*pris*) | this very identifier is gone, or the domain is on sale above $200; for a trade mark, one that is the same or sounds the same in your field. Beside a dictionary, it only says that the word exists |
| **used** | used by another (*porté par un autre*) | someone else carries the same name |
| **close** | *(not shown, save some trade marks, under Weak point)* | to be read: a name that contains it or resembles it, or the same name where it may weigh less, such as a GitHub repository with few stars or a trade mark in another field. During a search, also what the quick check says when it finds no followed repository of that name on GitHub |
| **free** | free (*libre*) | the source answered, and does not know the name. A domain may be on sale at a special price: the page does not say so, ask Claude |
| **?** | not verified (*non vérifié*) | the site did not answer, cannot tell, or does not want programs reading it. **Never read it as “free”** |

**The page does not show every trade mark or company found.** A trade mark can be the reason why a name is ruled out; under Weak point stand a French company of that name and, when trade marks can reject a name, a close French or US mark. Ask Claude for the rest.

On GitHub, the quick check of the names of a search looks only for the repositories with ten stars or more. The full check, and the question about one name, look for all of them, but for a very common name they read only the hundred with the most stars.

## What a verdict means

After the full check, each finalist gets one:

| Verdict | Meaning |
|---|---|
| 🔴 **STOP** | someone carries the name in your field or, if trade marks can reject a name, an identical or same-sounding one is registered there |
| 🟠 **WITH RESERVES** | **read the list that follows before choosing.** It can be light (a site that did not answer) or heavy: a package already taken, no chosen domain free, someone whose name sounds close, an identical trade mark when trade marks cannot reject a name, a close one when they can |
| 🟢 **NOTHING FOUND AGAINST IT** | every site asked has answered, and none gave a reason to stop. **Read the detail all the same**: a company of that name, a package whose name only resembles it, one chosen domain already taken, or a close trade mark when trade marks cannot reject a name, does not change this verdict |

**A verdict covers only what was asked.** By default, trade marks are not searched for a personal project; for a secret one, [most sites are never asked](tastes-and-secrets.md#keep-a-project-secret), and the verdict does not say so.

## Compare the price of a domain
<!-- covers: prices -->

“What does lantern.dev cost, renewal included?” **Look at the price of the next years**: a low first year often hides them.

| An example | First year | Then, each year |
|---|---|---|
| a made-up extension | €9 | **€32** |

You get the prices of OVH, Cloudflare and Porkbun, and what it costs to recover a lapsed name when that is published. Name the registrars you use: those without a public price list, such as Gandi or Infomaniak, come as a link. OVH's prices are those of France unless you name another country, before tax, with tax in brackets; the lists in dollars do not say what tax is added. Cloudflare's come through a copy made by a third party.

These are the prices of the extension. A “premium” name costs more: checking that name sometimes shows it, the registrar's basket always does.
