# Getting a Slack export

Sovittu reads Slack's standard export format.

## Who can export

Workspace **Owners and Admins** can export data from public channels on every plan. Exports that include private channels depend on your Slack plan and may need approval from Slack. You don't need private channels for a useful run.

## Steps

1. In Slack, open **Workspace settings** (click your workspace name, then **Tools & settings → Workspace settings**).
2. Choose **Import/Export Data → Export**.
3. Pick the date range, for example the current year.
4. Start the export. Slack emails you when the file is ready.
5. Download the `.zip`. Leave it zipped; Sovittu reads it directly.

## Choosing channels

The export contains every public channel. You choose what Sovittu reads:

```bash
sovittu audit export.zip --channels eng,product,platform --exclude random,hr
```

Good channels to start with:
- engineering and product channels;
- architecture or design-review channels;
- incident channels;
- leadership channels.

Social channels add noise.

## What's in the file

```
export.zip
├── channels.json      channel names and IDs
├── users.json         user IDs and profiles (profiles are never sent to a model)
├── eng/
│   ├── 2026-01-05.json
│   └── ...
└── product/
    └── ...
```

If `dms.json` or `mpims.json` and their folders are present, Sovittu skips them.

## Private channels through the API

A standard export on Free and Pro plans includes public channels only. `sovittu fetch` reads public and private channels through the Slack API and writes a zip with the same layout, which `audit` reads like any export.

1. At [api.slack.com/apps](https://api.slack.com/apps), choose **Create New App → From a manifest**, pick your workspace, and paste [`slack-app-manifest.yaml`](../slack-app-manifest.yaml). It requests only the user scopes `channels:read`, `channels:history`, `groups:read`, `groups:history`, `users:read` and `files:read` (to download screenshots with `--images`): no DM or email scopes, no bot, nothing posted. The app stays internal to your workspace.
2. In the app's sidebar, open **OAuth & Permissions**, choose **Install to Workspace** (an admin may need to approve it), and copy the **User OAuth Token** (`xoxp-…`). The secrets and tokens on **Basic Information** are not it.
   Fetch reads only channels you're a member of; `sovittu fetch --list` marks the others, so join those in Slack first. The user token the manifest produces reads the private channels that user belongs to.
3. Put the token in your environment without writing it into your shell history, then fetch:

```bash
read -rs SLACK_TOKEN && export SLACK_TOKEN
sovittu fetch --list                                   # what the token can see
sovittu fetch --channels eng,leads --since 2026-01-01  # writes sovittu-export.zip
sovittu audit sovittu-export.zip --channels eng,leads --dry-run
```

Threads that started up to 90 days before `--since` are found too, so their replies inside the period count; nothing outside the period is written. People from other organizations in Slack Connect channels are looked up so their names get pseudonymized; if some can't be, `fetch` says so, and you add them to `.sovittu/names.txt`. Keep the app internal to your workspace: Slack rate-limits distributed apps far more tightly.

The zip is written readable only by you. It holds raw messages with names, like an export: delete it when you're done. Slack rate limits are respected, so a busy year can take a while. Remove the app (or revoke the token) afterwards if you don't need it again.

## After the run

The export (or the zip from `sovittu fetch`) is a copy of your team's conversations. Delete it once you're done, and don't commit it to a repository. The default `.gitignore` here excludes `*.zip` for that reason.
