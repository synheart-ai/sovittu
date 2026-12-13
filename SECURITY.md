# Security Policy

## Reporting a vulnerability

**Please do not report security vulnerabilities through public GitHub issues, discussions, or pull requests.**

Use one of the private channels instead:

1. **GitHub Security Advisory (preferred).** [Open a private advisory](https://github.com/synheart-ai/sovittu/security/advisories/new). This creates a private thread visible only to you and the Synheart maintainers.
2. **Email.** Send details to `security@synheart.ai`.

Please include:

- A description of the vulnerability and its impact.
- Steps to reproduce, or a proof-of-concept, using fictional data only.
- Affected versions, if known.
- Your contact information for follow-up.

## What to expect

- We aim to acknowledge new reports within **3 business days**.
- We will keep you informed as we investigate and develop a fix.
- We will coordinate disclosure with you. Please do not publish details until a fix is released.
- We credit reporters in the release notes unless you prefer to remain anonymous.

## Scope

This policy covers the `sovittu` package published from this repository, including the CLI, the fetchers, the review page and the report pages it writes.

Some issues are especially important for this tool. We treat any of these as security bugs:

- names, profile data or DM content reaching a model;
- network calls to any host other than the configured model endpoint (or, during `sovittu fetch`, Slack: slack.com, files.slack.com and slack-files.com; the GitHub API: api.github.com; Linear: api.linear.app; and Notion: api.notion.com);
- a Slack, GitHub, Linear or Notion token sent anywhere but its own API host;
- an image, or screenshot text before name rewriting, leaving the machine;
- a story share image or `share.json` entry made from anything you didn't pick (the share box saves only the cards you choose; `share.json` holds only the features you approve);
- any output that scores or counts individual people.

## Out of scope

- Vulnerabilities requiring access to an unlocked machine or to the user's account, where an attacker could already read the export, `.sovittu/` or `sovittu-report/` directly.
- Reports generated solely from automated scanners without a working proof-of-concept.
- Model outputs (a wrong or missed decision, a hallucinated quote). Please report these as ordinary bugs, with fictional examples.
- Issues in dependencies, which should be reported upstream to their maintainers.
