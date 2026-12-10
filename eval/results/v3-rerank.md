# v3-rerank

claude-opus-5-5 at low effort, top 10 by rerank search, BAAI/bge-small-en-v1.5.

**Grades drafted by Claude Opus 5.5 (the same model that wrote the answers).** A person has reviewed 0 of 41; 4 close calls are still open.

| Measure | Score |
| --- | --- |
| Right document retrieved | 35 of 36 (97%) |
| Right passage retrieved | 34 of 36 (94%) |
| Correct answers, all questions | 40 of 41 (98%) |
| Refused when there is no answer | 5 of 5 (100%) |
| Citations that support the answer | 158 of 158 (100%) |
| Median seconds for Claude | 3.4 |
| Tokens in / out | 193,884 / 11,331 |

## By question type

| Type | Right passage | Correct answer |
| --- | --- | --- |
| lookup | 16 of 16 (100%) | 16 of 16 (100%) |
| paraphrase | 11 of 11 (100%) | 10 of 11 (91%) |
| exact-term | 3 of 4 (75%) | 4 of 4 (100%) |
| multi-document | 4 of 5 (80%) | 5 of 5 (100%) |
| no-answer | n/a | 5 of 5 (100%) |

## Which half to blame

Questions that have an answer in the corpus.

| | Correct | Wrong or refused |
| --- | --- | --- |
| Passage retrieved | 33 | 1 |
| Passage missed | 2 | 0 |

Wrong with the passage retrieved points to generation. Wrong with it missed points to retrieval.

## Wrong answers

- **q23: Can I spend a few months working from a beach in another country?** (paraphrase, passage retrieved)
  - Expected: Yes, with manager approval, for up to 183 days per calendar year. Beyond that it counts as a long-term relocation.
  - Got: Generally yes, as long as you stay within the limits. Team members may live or work outside their permanent location, as recorded in Workday, for up to 183 days (about 6 months) in total per calendar year. They must also spend at least 183 days of that year in their primary location [3]. Digital nomads can work from any country for up to 183 days without completing a long-term relocation request [2]. A short-term stay of under 6 months does not require updating your address in Workday [1]. A few conditions apply. You are responsible for your own health insurance, visas and anything else related to the trip [1]. Because the stay is your choice, you cannot use the Business Accident Travel Policy or expense travel costs [1]. If your role requires alignment to a particular time zone, you still have to meet that requirement [1]. If you use a digital nomad visa, you are responsible for understanding its tax and legal requirements and covering its cost. Travel on such a visa may be prohibited where GitLab already has an entity, and some countries require you to report earnings or register your presence [2]. There are also tax risks. In some jurisdictions even short stays can make you liable for payroll tax, so check with your tax advisor before working anywhere for an extended period [1]. Extended presence can also create tax liabilities for GitLab [2][3]. If the stay goes beyond 6 months in a calendar year, that location becomes your residence and you must complete the long-term relocation process [1]. If you think you may exceed the 183-day limit, or a lower threshold some countries apply, contact the People Operations Team immediately [3]. Your manager is responsible for making sure you meet the primary-location requirement [3], so it is sensible to tell your manager about your plans.
  - Draft reason: Gets 183 days and long-term relocation right, but only suggests telling the manager. The handbook requires manager approval for any length of stay, in a chunk the answer does not cite.
