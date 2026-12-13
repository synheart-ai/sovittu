# GitHub pull requests and issues

Decisions are often made in Slack and carried out in a pull request, or made in a pull request's description and review. `sovittu fetch --repos` reads both into the same zip as your Slack channels, so `audit` finds decisions in either place and counts a merge as evidence that a decision was carried out.

## A token

Sovittu looks for a token in this order:

1. `GITHUB_TOKEN`, or `GH_TOKEN`, if set.
2. The GitHub CLI's token for github.com (`gh auth token --hostname github.com`), if you're signed in with `gh auth login`. A GitHub Enterprise login is never used.

To make a token just for this, use a [fine-grained personal access token](https://github.com/settings/personal-access-tokens/new):

- **Resource owner**: your organization (an owner may need to approve it).
- **Repository access**: only the repositories you want to read.
- **Permissions**: *Issues: Read-only*, *Pull requests: Read-only* and *Metadata: Read-only*. Nothing else.

A classic personal access token needs the `repo` scope to read private repositories; for public repositories only, `public_repo` is enough (or no scope at all). If the organization that owns the repositories uses SAML single sign-on, authorize the token for it first: on the token's page in GitHub settings, choose **Configure SSO → Authorize** next to the organization. Fine-grained tokens are scoped to the organization when you create them.

The token goes only to `https://api.github.com`, in a header. It's never printed or stored. When GitHub redirects a renamed repository, Sovittu follows the redirect only if it stays on that host.

## Choosing repositories

```bash
sovittu fetch                                    # pick channels and repositories with the arrow keys
sovittu fetch --repos acme/api,acme/web          # by name
sovittu fetch --repos 'acme/*'                   # a glob (archived ones included)
sovittu fetch --repos all                        # every repository the token can read that isn't archived
sovittu fetch --channels all --repos 'acme/*'    # Slack and GitHub into one zip
sovittu fetch --list                             # what the tokens can see
```

A repository GitHub doesn't list for the token (some organization and team grants) can still be fetched by its full name.

## What is read

For each repository, the pull requests and issues updated in the period:

| GitHub | Becomes |
|---|---|
| The repository | A channel, shown as `acme/api` (named `gh.acme.api` in the zip) |
| A pull request or issue | A conversation. Its opening post is "Pull request #12: *title*" and the description |
| Comments, review comments, reviews | Replies. A review comment says which file it's on; a review says "Approved the pull request" or "Requested changes" |
| Merged | A reply from GitHub: "Merged pull request #12: *title*" with its link. This is the evidence that counts |
| Closed | "Closed pull request #12 without merging", "Closed issue #12 as completed" or "… as not planned" |
| Reactions | The same meanings as Slack reactions (👍 agreed, 🚀 done, 👀 looking, ...) |

Left out:

- **Bots.** Pull requests, issues and comments by bots (Dependabot, CI, preview deploys) are skipped.
- **Images.** They become notes such as `[image: login error]` and are not downloaded.
- **Template comments** (`<!-- … -->`) in descriptions. Text over 4,000 characters is cut.
- **Code, commits and diffs.** Only the conversation is read.
- **A pull request as its own decision.** A "decision" whose only sources are a pull request's or issue's title and description, its approvals and its merge (or close as completed) is the work being done, so `audit` leaves it out, by code, after the model answers (and says how many). It's kept when those words set a rule beyond the change ("from now on", "all new", "we decided"), or when review comments weigh options.
- **Anything outside the period.** An item opened before the period but discussed in it is shown with its title, so the comments still have their subject, also when `audit` reads a shorter period than you fetched.

## People

Everyone who wrote, was @mentioned, owns a personal repository you fetched, or appears in a github.com link is looked up (`/users/<login>`), so both their login and their profile name are replaced with a pseudonym, like a Slack member's.

- **@mentions** are turned into Slack's mention markup when fetched, so each is replaced by the person's pseudonym whatever its case, even a login that is also a word (`@sam`, `@will`), and whatever period `audit` reads.
- **Logins are replaced whole.** `carol-api` doesn't make "api" a name.
- **Not people:** organizations and teams (`@acme-org`), names GitHub doesn't know, and @words inside code (`` `@param` ``) are left as they are.
- **One person, one pseudonym.** Someone whose GitHub profile name matches exactly one Slack member's full name (two words or more) is treated as that member across Slack and GitHub; one-word names are never matched. Names written in the text that belong to nobody GitHub or Slack knows aren't replaced: check `sovittu leaks --words` after the dry run, as for Slack.

## Rate limits

A token gets 5,000 REST requests an hour, and a separate 5,000 points for GitHub's GraphQL API. Reading a repository takes about three REST requests per 100 items and one per person. Reviews come through GraphQL, 50 pull requests per query, costing about one point each. A repository with 400 pull requests takes well under a minute. If GitHub asks Sovittu to wait, it waits, up to 15 minutes; past that it stops without writing a zip and tells you when to run fetch again.

If one source fails in a combined fetch (Slack can't read any channel, or no repository could be read), the other is still written, the failure is printed, and fetch exits with 1.
