"""Links to work in message text: pull requests, merge requests and issues."""

from __future__ import annotations

import re

WORK_LINK = re.compile(
    r"https?://(?:www\.)?(?:github\.com/[^/\s]+/[^/\s]+/(?:pull|issues)/\d+"
    r"|gitlab\.[^/\s]+/\S+?/-/(?:merge_requests|issues)/\d+"
    r"|bitbucket\.org/[^/\s]+/[^/\s]+/pull-requests/\d+"
    r"|linear\.app/[^/\s]+/issue/[A-Za-z0-9-]+"
    r"|[\w-]+\.atlassian\.net/browse/[A-Z][A-Z0-9]+-\d+)",
    re.IGNORECASE,
)
