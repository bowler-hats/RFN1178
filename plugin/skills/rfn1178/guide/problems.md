# When something goes wrong
<!-- covers: accounts selftest -->

[All the guide](README.md)

| What you see | What to do |
|---|---|
| nearly everything is `?` | [open the web to Claude](#open-the-web-on-claudeai), then start a new session |
| a few `?` | open the link when there is one: X, YouTube, Telegram and VS Code are never read by the script. Otherwise ask Claude why. A site that refused for a while can be asked again later; a trade mark register that needs an account stays `?`, and so do some extensions whose registry cannot be asked |
| the search stops after a minute or two | it works in short runs; ask Claude to go on, nothing is lost |
| “not verified at its source” | Claude has not yet checked that meaning in a dictionary |
| EU trade marks are not read | they need an INPI account, or a professional use: [why](https://github.com/bowler-hats/RFN1178/blob/main/docs/sites.md#sites-with-terms-of-their-own) |
| you wonder which sites answer from here | “Run the self-test of the rfn1178 skill” |
| you wonder whether your GitHub or INPI account is seen | “Which accounts does the rfn1178 skill use?” |

## Open the web on claude.ai

In **Settings > Capabilities**, turn on **Use the internet while making files**, select **Manage** next to **Allowed websites**, and set **Which sites to allow** to **Any website** ([where it is](https://claude.com/docs/cowork/guide/network-access#what-a-task-can-reach)), then start a new session. The Free plan does not offer this choice; on a Team or Enterprise plan, an administrator makes it. Then [take the search up again](come-back-or-rename.md#take-up-a-search-again). Until then, Claude can go on with ideas; the checks wait.

In a Claude Code cloud session, the setting is elsewhere: open the session's environment for editing and set **Network access** to **Full** ([where it is](https://code.claude.com/docs/en/cloud-environments#network-access)); an environment shared by an organization is changed by one of the organization's Owners.

On your own computer, the sites are asked from your connection: if everything is `?`, look for what blocks it, such as a company network or a permission refused to Claude Code.
