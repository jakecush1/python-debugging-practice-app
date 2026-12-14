# What debugging and code-review interview rounds test

Research notes from 14 December 2026, used to choose the topics and bug kinds in this drill bank.

Paraphrased notes. Each line: what the source says, then the link.

## Formats
- DoorDash "debugging onsite": one main.py with business logic for a mock assignment service; find logic bugs and bad practices, prioritise logic bugs; 50 minutes; follow-ups on extra test cases and optimising. https://leetcode.com/discuss/post/7392565/
- DoorDash backend loop: a piece of code with 3-4 bugs, then optimisation follow-ups. https://leetcode.com/discuss/post/7203153/
- Yext: 30-minute debugging session, 3 of 4 minor bugs around flag checks, variable assignments and basic logic. https://leetcode.com/discuss/post/6992524/
- Stripe debugging round: 45 minutes to fix a bug in a real-world project. https://leetcode.com/discuss/post/1340172/ ; background on the "bug squash" style: https://blog.jez.io/bugsquash/
- Rubrik: debugging round on multithreaded code (deadlock). https://leetcode.com/discuss/post/7228330/
- Apollo.io: a debugging round with 12 bugs. https://leetcode.com/discuss/post/7580886/
- Northslope FDE loop: a 45-60 minute hands-on Python debugging session. https://www.lockedinai.com/company-details/unpublic_N_89a5d544/65c10555-6bb1-4ad6-bb1b-9e1a5c7fd06a
- Three round formats (code debugging, code review "spot the bug", root-cause talk-through). https://www.aced.io/courses/practical-coding-interviews/debugging-interviews
- Substack: debugging rounds on unfamiliar code are spreading (https://singour.substack.com/p/coding-is-becoming-cheap-engineering); test reading and debugging, talked through out loud (https://shortlistedbykat.substack.com/p/are-engineers-even-coding-these-days); practise a 30-second explanation of the bug (https://romanvelic.substack.com/p/how-to-get-dangerously-good-at-technical); check boundaries, base cases and invariants (https://dglearning.substack.com/p/the-coding-interview-self-assessment).

## Bug families named by sources
- Flipped comparison; off-by-one in a loop bound or slice; return placed too early; mutating a collection while looping; integer division; shadowed variable; wrong order of awaited results; money and date errors (round() to whole dollars, timezones). Example prompts: a rate limiter that lets one extra request through, a pagination endpoint that drops the last row, a retry wrapper that retries on success. https://www.techinterview.org/post/3233476091/debugging-interview-format/
- Off-by-one; stale state between iterations; shared mutable objects (grid of the same row); mutable default argument; int vs float division; wrong loop variable; early return. https://kindatechnical.com/technical-interview-preparation/debugging-code-live-in-an-interview.html
- Boundary conditions; state changes (stale caches, shared objects, mutable defaults, closures); race conditions and wrong ordering; input and data (nulls, duplicates, encoding, numbers as strings); environment. https://www.aced.io/courses/practical-coding-interviews/debugging-interviews
- Ranking ties, pagination dropping the last item, loop boundaries. https://www.educative.io/blog/preparing-for-the-bug-bash-round
- Python gotchas: mutable default arguments, late-binding closures. https://python-guide.readthedocs.io/en/latest/writing/gotchas/ (the Stack Overflow question on mutable defaults is one of the most-voted Python questions)

## FDE and API-integration flavour
- FDE Python rounds: parsing messy CSV/JSON (missing fields, inconsistent formats, unexpected types), rate limiters, retries with backoff, multi-rule logic such as permissions with hierarchy and timestamps. https://fde.academy/blog/python-skills-for-forward-deployed-engineer-interview
- Pagination over moving data, retries on 429/5xx with capped backoff and Retry-After, idempotency keys, webhooks. https://www.datainterview.com/courses/forward-deployed-engineer/api-integrations
- Pagination that stops on result count at the page-size boundary, duplicates without dedupe, idempotent writes, 404 handling. https://www.apideck.com/blog/api-integration-challenges ; https://www.apideck.com/blog/api-integration-best-practices
- A ticketing backend with wrong REST behaviour, stale cached availability and broken pagination; POST vs PUT vs PATCH. https://prachub.com/interview-questions/debug-and-harden-a-ticketing-backend-api
- A loyalty-points system debugged against a written spec. https://www.tryexponent.com/courses/practical-coding-interviews/debugging-interviews

## Not covered
- Reddit and the Stack Exchange sites could not be searched directly when these notes were made, so nothing here comes straight from them.

## Topics these notes added to the bank
Shared mutable state; loops, scope and closures; boundaries and off-by-one; numbers, rounding and money; dates and times; retries, limits and caching; parsing messy text and CSV; business rules and specs; and the mock-interview files, which mix bug kinds in one long file the way the rounds above do.
