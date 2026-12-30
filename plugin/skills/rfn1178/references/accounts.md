# Accounts: none is needed

Everything works without one, save EU and international marks when the use is not professional: only INPI then reads them. Offer an account only when it changes the result, at the moment it would, with what it costs. A refusal blocks nothing. `names.py accounts` says which are set and whether they work.

| Account | Brings | Costs | Worth it |
|---|---|---|---|
| GitHub: token with no permission ticked (recommended), or `gh` already signed in | 30 searches a minute instead of 10 (docs.github.com/rest/search) | free, two minutes | for full checks, or beyond some forty names |
| INPI | French, EU and international marks refreshed every week, against copies one or two months old | free; a form and an activation e-mail, no identity document in its documentation, delay not published | commercial name aimed at France or the EU, on the last few names; an open-source project of someone who does not act as a business, when EU marks matter; nothing for a personal project, whose trade marks are not searched |
| EUIPO | the EU register itself | free, but a test stage, then a copy of an identity document; one day for the test stage, up to a week after (dev.euipo.europa.eu/faq) | no: INPI gives the same marks |
| USPTO | status of a known mark; no search by name | identity verification | no |

**A password or key never goes through the conversation, the skill or a project file.** Give the person the steps; they type it themselves.

## INPI, step by step

Sources: data.inpi.fr/content/editorial/apis_pi, and INPI's "Documentation technique API PI", sections 3.1 to 3.7. Read on 2026-12-18.

1. https://data.inpi.fr/login : "Créer un compte", with an e-mail address. An existing INPI account works.
2. In the personal space, "Mes accès API / SFTP", industrial property part (API PI): tick **Marques**, describe the use in a sentence ("vérifier la disponibilité de noms de projets"), send.
3. An e-mail from nepasrepondre@inpi.fr brings a link to choose the password of the API account, on api-gateway.inpi.fr. It is this password that counts here, not the one of step 1.
4. Keep it out of any file.
   - Mac: `security add-generic-password -s rfn1178-inpi -a "LOGIN" -w` in a terminal, which then asks for the password. The script reads the keychain by itself.
     Already in the keychain under another name: the script looks for `rfn1178-inpi` only, so add it once with this command. `security find-generic-password -s rfn1178-inpi` checks it without showing the password.
   - Elsewhere: environment variables `INPI_USERNAME` and `INPI_PASSWORD`, set by the person.
5. On the same computer (the keychain is read there only, not from a cloud conversation), run `python3 scripts/names.py accounts`, or ask the assistant in Claude Code to run it. It must answer "sign-in works" and "Search through it: works".

The script sends them to api-gateway.inpi.fr alone and follows no redirection. If INPI is down or refuses, the readers without account answer as they do without it, and the line says "INPI gave no answer".

Tried with a real account in December 2026: sign-in and search work, in less than a second a call. But its search refuses by spells (405), for a reason INPI does not give; others report the same all through 2026. Its server is also out of reach now and then (522, after 20 seconds): the script then tries once more. So this account is a bonus, never something to count on: one call reads the three registers, and after a refusal or a failure the script leaves INPI alone for ten minutes while the other readers answer. It brings fresher marks, not speed: INPI looks for the word and not for its sound, so what it finds is added to what the readers without account say, and its "nothing found" never makes a name free. Its terms of use allow ten requests a minute; the script stays at eight. A very common word (over 200 marks holding it) is asked again in the classes of the project; `?` after that means: open the register by hand.

## EUIPO, for whoever wants it anyway

EUIPO account, then dev.euipo.europa.eu: "Apps", register an application, subscribe to "Trademark search" in the sandbox, test, ask for production, send the identity document to the address the portal gives. The script does not use it.

## GitHub

Recommended: github.com, Settings, Developer settings, fine-grained token, public repositories only, no permission. Environment variable `GITHUB_TOKEN`; it is sent to api.github.com alone. It can do nothing but read what is public, whatever happens to it.

Nothing to set when the person is signed in with GitHub's own program, `gh`: the script finds it by itself when no `GITHUB_TOKEN` is there. That sign-in usually opens private repositories and writing, far more than a search needs, so the script never reads its token: it asks `gh` to make the two searches, read-only, and keeps public repositories only, so that the name of a private one never shows up in a result. Say once that the token above is the narrower way; do not insist.
