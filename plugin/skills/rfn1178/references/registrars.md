# Registrars: price, and what protects a name

Read when a domain is about to be bought. `names.py prices EU,FR` gives the prices. Everything below was read on 2026-12-22 at the address given; read it again before relying on it for a purchase.

## Choosing

1. The renewal counts, not the first year: compare over three years, on the same basis (before or after tax, same currency).
2. An account the person already has beats a few euros a year: one more account is one more password, one more bill, one more renewal to miss. Propose a new one only when the gain is clear, and say how much.
3. Turn on: automatic renewal with a valid means of payment, two-factor sign-in, the transfer lock where the extension has one, DNSSEC.
4. Tell the person the price of a forgotten renewal, and how long they have.

| Registrar | Prices | DNSSEC | Transfer lock | Owner's details |
|---|---|---|---|---|
| OVH | public catalogue, before tax, recovery included | free, to be turned on ([guide](https://docs.ovhcloud.com/fr/guides/web-cloud/domains/dns-dnssec.md)) | on by default ([guide](https://docs.ovhcloud.com/fr/guides/web-cloud/domains/transfer-outgoing-domain)) | not read |
| Infomaniak | [page](https://www.infomaniak.com/fr/domaines/tarifs), tax included; its robots.txt closes the rest to scripts | included, already on for most extensions ([guide](https://www.infomaniak.com/fr/support/faq/2208/nom-de-domaine-activer-dnssec-pour-authentifier-les-reponses-dns-et-securiser-la-resolution)) | yes, to be lifted before a transfer ([guide](https://www.infomaniak.com/fr/support/faq/2075/nom-de-domaine-obtenir-le-code-dautorisation-epp-pour-transferer-un-domaine-vers-un-autre-registrar)) | hidden by an option at about CHF 2.40 a year ([page](https://www.infomaniak.com/en/domains/domain-privacy)) |
| Gandi | [page](https://www.gandi.net/domain/tld); its interface for programs needs an account | yes ([documentation](https://api.gandi.net/docs/domains/)) | yes, except most country extensions, `.fr` among them ([guide](https://docs.gandi.net/en/domain_names/transfer_out/transfer_lock.html)) | hidden, free, by default ([guide](https://docs.gandi.net/en/domain_names/common_operations/whois_privacy.html)) |
| Cloudflare | [page](https://pricing.registrar.cloudflare.com/), at cost | free, one click ([page](https://www.cloudflare.com/products/registrar/)) | on by default (same page) | hidden, free (same page) |
| Porkbun | public list, in dollars | not read | not read | not read |

- Cloudflare registers a name only with its own DNS servers: to put the DNS elsewhere, the name must leave ([FAQ](https://developers.cloudflare.com/registrar/faq/)).
- Infomaniak sells a guarantee against a forgotten renewal ([Renewal Warranty](https://www.infomaniak.com/en/support/faq/2235/ensure-domain-continuity-with-renewal-warranty)). It does not replace automatic renewal.

## When a name lapses

| Extension | What happens | Source |
|---|---|---|
| Generic (`.com`, `.dev`; not `.io`, a country code) | the registrar may delete it any time after the date, often after some weeks; then 30 days during which only its owner can recover it, for a fee the registrar must publish | [ICANN](https://www.icann.org/en/contracted-parties/consensus-policies/expired-registration-recovery-policy/expired-registration-recovery-policy-21-02-2024-en) |
| `.eu` | 40 days of quarantine, site and mail stopped, recovery through the registrar; then open to anyone | [EURid](https://help.eurid.eu/hc/en-gb/articles/9731562911261-Why-is-my-domain-name-in-quarantine-How-can-I-restore-it) |
| `.fr` | 30 days during which only the registrar that held it can recover it | [Afnic](https://www.afnic.fr/wp-media/uploads/2023/12/Afnic-Guide-des-Procedures-2024-01.pdf) |
| Others | days of late renewal, then of recovery, extension by extension (as Gandi applies them) | [Gandi](https://docs.gandi.net/en/domain%5Fnames/renew/deadlines.html) |

What the registry itself publishes of a private person: `.eu`, the e-mail address and the language, hence an address that does not give the name ([EURid](https://eurid.eu/en/gdpr/)); `.fr`, neither identity nor contact details when the owner is registered as a private person ([Afnic](https://www.afnic.fr/noms-de-domaine/tout-savoir/gerer-son-nom-de-domaine/)).

## Where the script reads prices

- **OVH**: `eu.api.ovh.com/1.0/order/catalog/public/domain`, open without an account; one country at a time, France unless the preferences say otherwise, as in "OVH (DE)" or "OVH (CA)". The recovery price includes one year of renewal, as the catalogue words it.
- **Cloudflare**: `cfdomainpricing.com/prices.json`, a third-party copy; the official page refuses programs.
- **Porkbun**: `api.porkbun.com/api/json/v3/pricing/get`, its own list.
- **Others**: open their page. Another registrar with a public list open to robots can be added in `scripts/registrars.py`.

Lists are kept two days. `prices` prints "DOUBTFUL LIST" when one is cut short, gives an unlikely price for `.com`, or, for the copy of Cloudflare, has not been refreshed for more than 7 days: tell the person, and read the price on the registrar's page. They give the usual price of an extension: a "premium" name costs more, which only the registrar's basket tells.
