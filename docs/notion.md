# Notion pages

Decisions are often written down in a Notion page and argued in its comments. `sovittu fetch --notion` reads the pages shared with your integration into the same zip as your other sources, so `audit` finds decisions there too.

## A token

Create an internal integration at [notion.so/profile/integrations](https://www.notion.so/profile/integrations) in your workspace, with **Read content** and **Read comments** capabilities (and **Read user information including email addresses**, so people can be matched to Slack members), and nothing that writes. Then share each page or database you want read with it (*⋯ → Connections*). An integration sees only what is shared with it, and sharing a page shares its sub-pages.

```bash
read -rs NOTION_TOKEN && export NOTION_TOKEN   # paste and press Enter; nothing is shown or saved in history
```

The token goes only to `https://api.notion.com`, in an `Authorization: Bearer` header, with `Notion-Version: 2022-06-28`. It's never printed or stored. A redirect to any other host is refused.

## Choosing pages

```bash
sovittu fetch --notion all                       # every page shared with the integration
sovittu fetch --notion 'Decisions,Eng *'         # by title, or glob
sovittu fetch --channels all --notion all        # Slack and Notion into one zip
sovittu fetch --list                             # what the integration can see
```

`all` is every page. Anything else is a name or glob (not case sensitive) matched against a page's title and the titles of the pages and databases it sits in, so a parent page's name picks everything under it, and a database's name picks its rows. Notion's API doesn't expose teamspaces, so their names can't be matched: use `all`, or the names of the pages in them. A title is matched as written first, so a page called `[Draft] Plan` matches itself, then as a glob. A name that matches no page edited in the period is an error.

## What is read

Every page created in the period, edited in it, or commented on in it becomes a conversation in one channel, `Notion pages` (`notion.pages` in the zip), which is marked private:

| Notion | Becomes |
|---|---|
| A page | A conversation. Its opening post, by the page's creator, is "Page: *title*" and the page's text. It is placed at the page's creation time if that is in the period, otherwise at its last edit |
| A database row | A page, with its title property as the title |
| Page text | The rich text of paragraph, heading, list, to-do, quote, callout, toggle, code and table blocks, and of what sits in columns and synced blocks, up to three levels of children in, cut at 6,000 characters. This is the page's content today, not as it was in the period |
| Comments | Replies, by their authors, when they fall inside the period: the page's comments and those on its blocks (inline discussions; at most 100 blocks a page). The API doesn't return resolved threads, so those aren't fetched |

Left out:

- **Pages made or edited by integrations**, and comments by them.
- **Everything but text:** images, files, embeds, and blocks nested more than three levels down. Nothing is downloaded.
- **Pages with nothing in the period:** pages last edited before it, pages created after it, and pages whose comments all fall outside it. Only messages inside the period are written: a page made before the period and edited after it keeps just its in-period comments, under its title. A period with nothing in it writes an empty `Notion pages` channel and says so; it isn't a failure.
- **Archived and trashed pages.**

If the integration can't read comments, pages are still fetched, and fetch says so.

## People

A page's creator and commenters are looked up once each (`/users/<id>`) and matched to a Slack member by full name (two words or more, exactly one match), and by email first when the Slack data includes emails (a Slack export does; the API fetch with Sovittu's app doesn't request them); then they keep one pseudonym. Anyone else becomes a Notion-only person whose name and email are replaced in the text. A person mentioned in a page, or in its title (`@Name`), becomes ID markup when fetched, and their Notion name is also recorded as a handle of the Slack member they match. If the integration can't read user information, any name Notion did give is used (the user object's, or a mention's text); people left with no name at all are counted in the summary, and need listing in `.sovittu/names.txt`, one name per line. `sovittu leaks --words` after the dry run shows names left in the text.

## Rate limits

Notion allows about three requests a second per integration. Pages are listed 100 at a time, newest edit first, and listing stops once a whole batch is older than the period. When Notion answers 429, Sovittu waits for the `Retry-After` it gives (up to 15 minutes; past that it stops without writing a zip). A page that can't be read is skipped with its reason, and the rest are written; fetch then exits with 1.
