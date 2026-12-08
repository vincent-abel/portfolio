The report passes when all of these hold:

1. It starts with the commit reviewed (hash and date) and the count of findings by severity
   (high, medium, low).
2. Every finding cites at least one path:line that exists in the repository at that commit.
3. Every finding says, in one sentence, what can go wrong in production, not only which rule
   a linter matched.
4. Every finding gives a concrete fix: the changed line, block or command.
5. Findings are ordered by severity, and no high finding is a style or formatting issue.
6. Linter output that was judged a false positive is listed separately, each with the reason.
7. No secret value appears anywhere in the report or the chat summary.
8. The chat summary was posted, and names the three most important findings.
