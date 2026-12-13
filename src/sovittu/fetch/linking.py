"""Link a person from another tool to a Slack member, for `fetch`.

Shared by the Linear and Notion connectors (GitHub has its own, by profile name
only). A person is the Slack member whose email is theirs, or else whose full
name (two words or more) is exactly theirs. Anything ambiguous, two members with
one email or one name, matches nobody, so two people never share a pseudonym.
"""

from __future__ import annotations

import unicodedata


def fold(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or ""))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).casefold().split())


class SlackIndex:
    def __init__(self, slack_users: list[dict] | None):
        self.by_email: dict[str, str] = {}
        self.by_name: dict[str, str] = {}
        dup_email: set[str] = set()
        dup_name: set[str] = set()
        for u in slack_users or []:
            if not isinstance(u, dict) or u.get("is_bot") or u.get("deleted") or not u.get("id"):
                continue
            p = u.get("profile") if isinstance(u.get("profile"), dict) else {}
            email = fold(p.get("email"))
            if email:
                if email in self.by_email:
                    dup_email.add(email)
                self.by_email[email] = u["id"]
            name = fold(p.get("real_name") or u.get("real_name"))
            if len(name.split()) >= 2:  # one-word names are too common to match on
                if name in self.by_name:
                    dup_name.add(name)
                self.by_name[name] = u["id"]
        for d in dup_email:
            del self.by_email[d]
        for d in dup_name:
            del self.by_name[d]

    def find(self, email: str = "", name: str = "") -> str | None:
        """The Slack user ID of this email, else of this full name."""
        return (self.by_email.get(fold(email)) if email else None) or (self.by_name.get(fold(name)) if name else None)
