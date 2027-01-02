# User guide

You talk to Claude in your own words, in your language. You can also ask it how to do any of this: it has this guide.

| I want to… | Say, for instance |
|---|---|
| [find a name](find-a-name.md) | “Find a name for this project.” |
| [take up a search again](come-back-or-rename.md#take-up-a-search-again) | “Let us go on with the search for a name.” |
| [rename something](come-back-or-rename.md#rename-something) | “I want to rename this tool. What carries the old name?” |
| [check one name](check-a-name.md) | “Is *lantern* taken, as a package and as a .dev?” |
| [understand a result or a verdict](check-a-name.md#what-a-result-means) | “What does *close* mean?” |
| [send my opinions](find-a-name.md#the-page), or [bring back a name](find-a-name.md#why-a-name-is-ruled-out) | “I have judged the names, now what?” |
| [compare the price of a domain](check-a-name.md#compare-the-price-of-a-domain) | “What does lantern.dev cost, renewal included?” |
| [see or change my tastes](tastes-and-secrets.md) | “Show me my naming preferences, from the rfn1178 skill.” |
| [keep a project secret](tastes-and-secrets.md#keep-a-project-secret) | “This project is secret. Find it a name.” |
| [understand a problem](problems.md) | “Why is everything marked with a question mark?” |

## A search, from start to finish

```mermaid
flowchart LR
  A["You: find a name"] --> B["Claude shows<br>names on a page"]
  B --> C["You: yes, maybe, no"]
  C -->|new wave| B
  C -->|two or three you like| D["Full check"]
  D --> E["You choose"]
```

A made-up search, for a plant diary; its results are made up too.

> **You**: Find a name for this project.
>
> **Claude**: A diary to follow plants from seed to pot, open source. Is that right? Give me three names you like and two you dislike, with the reason.
>
> **You**: Yes. I like short words one can picture. I like Trellis… *(and the other four)*
>
> **Claude**: The page is ready. I would take *Cloche*, the glass bell that shelters a young plant.
>
> **You**, on the page: *Cloche*, yes, “short, and I can see it”. *Loam*, no, “too heavy”. Then, in the conversation: go.
>
> **Claude**: Nobody in your field is called *Cloche*: it stays. New names close to it: Bell Jar, Cold Frame, Handlight.
>
> **You**: Check *Cloche* and *Bell Jar* in full.
>
> **Claude**: *Cloche*: WITH RESERVES, and a heavy one: an identical trade mark is registered for software. *Bell Jar*: WITH RESERVES too, but lighter: belljar.garden is free; another package has the name on npm, and someone uses it on GitHub. I would take *Bell Jar*: neither does the same thing.
>
> **You**: I take *Bell Jar*.
>
> **Claude**: Reserve belljar.garden today: €9 the first year, then €32 a year. On npm and GitHub, take *belljar-garden*: I checked, it is free on both. I reserve nothing myself.
