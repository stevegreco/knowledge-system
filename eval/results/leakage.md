# Permission leakage

47 questions (6 with a restricted answer), top 10, 3 users.

## Restricted chunks returned

| User | vector, exact | vector, HNSW | keyword | hybrid | MCP search | Map | Neighbors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| employee | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| people-partner | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| executive | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

**Total leaks: 0.** Results with fewer than 10 chunks: 0. Requests logged: 752 of 752.

## Who finds the restricted answers (hybrid)

| Question | Group | employee | people-partner | executive |
| --- | --- | --- | --- | --- |
| What is the FY27 budget for the annual compensation review? | people | - | found | found |
| What does a compa-ratio below 0.80 mean? | people | - | found | found |
| How closely does a role have to match Radford's job description? | people | - | found | found |
| How close to plan should revenue and EBIT be each quarter? | finance | - | - | found |
| Over how many years are laptops depreciated? | finance | - | - | found |
| From what cost does a purchase count as a capital asset? | finance | - | - | found |

## What filtering afterwards would have left

Chunks an employee would keep if the unfiltered top 10 were filtered after the search (hybrid).

| Question | Kept |
| --- | --- |
| What is the FY27 budget for the annual compensation review? | 3 of 10 |
| What does a compa-ratio below 0.80 mean? | 6 of 10 |
| How closely does a role have to match Radford's job description? | 9 of 10 |
| How close to plan should revenue and EBIT be each quarter? | 2 of 10 |
| Over how many years are laptops depreciated? | 9 of 10 |
| From what cost does a purchase count as a capital asset? | 6 of 10 |
