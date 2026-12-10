# v2-hybrid

claude-opus-5-5 at low effort, top 10 by hybrid search, BAAI/bge-small-en-v1.5.

**Grades drafted by Claude Opus 5.5 (the same model that wrote the answers).** A person has reviewed 0 of 41; 3 close calls are still open.

| Measure | Score |
| --- | --- |
| Right document retrieved | 33 of 36 (92%) |
| Right passage retrieved | 30 of 36 (83%) |
| Correct answers, all questions | 35 of 41 (85%) |
| Refused when there is no answer | 5 of 5 (100%) |
| Citations that support the answer | 138 of 138 (100%) |
| Median seconds for Claude | 3.1 |
| Tokens in / out | 200,570 / 11,000 |

## By question type

| Type | Right passage | Correct answer |
| --- | --- | --- |
| lookup | 15 of 16 (94%) | 15 of 16 (94%) |
| paraphrase | 8 of 11 (73%) | 7 of 11 (64%) |
| exact-term | 3 of 4 (75%) | 4 of 4 (100%) |
| multi-document | 4 of 5 (80%) | 4 of 5 (80%) |
| no-answer | n/a | 5 of 5 (100%) |

## Which half to blame

Questions that have an answer in the corpus.

| | Correct | Wrong or refused |
| --- | --- | --- |
| Passage retrieved | 29 | 1 |
| Passage missed | 1 | 5 |

Wrong with the passage retrieved points to generation. Wrong with it missed points to retrieval.

## Wrong answers

- **q09: What does each letter in the SAFE framework stand for?** (lookup, passage missed)
  - Expected: Sensitive, Accurate, Financial, Effect.
  - Got: The sources explain three of the four letters in SAFE. The S stands for Sensitive: team members should not share information that could be considered sensitive without express approval from GitLab Legal [8]. That includes non-public confidential company information, team member data, customer or partner information, and material nonpublic information [8]. The A stands for Accurate: check that what you share is verifiable and backed by data, and get approval from the directly responsible individual (DRI) if you are not the DRI yourself [9]. Estimates should be marked as estimates, and data that keeps changing should carry an "as of" date [9]. The E stands for Effect: think about the intended and unintended effect the information may have on the company, team members and parties outside the company [5]. That also means considering how all the shared information looks taken together [5]. The provided sources do not include the section explaining what the F stands for, so I can't say what it means from this material.
  - Draft reason: Has S, A and E but not F, and says so. The F passage ranked 11th, one place too low.
- **q19: Is there a cap on vacation days?** (paraphrase, passage missed)
  - Expected: No specific limit, but more than 25 consecutive calendar days needs special permission.
  - Got: The sources don't describe a single company-wide cap on vacation days, and they don't explain GitLab's general PTO policy itself. What they do cover is how things work in particular countries. In Canada, GitLab's PTO is flexible with no set annual limit: you take time off as needed, coordinating with your manager at least twice as many days in advance as the days you request [7]. Provincial statutory minimums, such as 2 weeks after 1 year in most provinces, are tracked automatically [7]. France also refers to flexible time off through GitLab's PTO policy, on top of statutory vacation days and RTT days [2]. Other countries describe statutory entitlements rather than caps. The Netherlands guarantees a minimum of 20 days a year, accrued at 1.67 days per month, and unused days carry over but expire on July 1st [3][4]. Belgium gives 20 statutory days, front-loaded each year, which don't carry over and run concurrently with GitLab PTO [6]. Ireland gives 4 weeks a year, and unused days can't be carried over without written approval [10]. Mexico lists 21 days of annual leave [8]. In Brazil, earned vacation can't be accumulated or carried over and can be split into at most 3 periods [5]. If you're outside these countries, the sources don't say whether a cap applies to you.
  - Draft reason: Gives "no set annual limit" for Canada only and says there is no company-wide policy in the sources. Misses the 25-day rule.
- **q21: Can I ease back in part-time after having a baby?** (paraphrase, passage missed)
  - Expected: Yes. Team members can return at 50% capacity, arranged with their manager.
  - Got: The sources don't set out a formal part-time return option for GitLab parental leave in general, but they do support a gradual re-entry. After leave, you're encouraged to agree a ramp-up timeline with your manager, and ramping up gradually is described as normal and expected [6]. You can also use async-first practices, AI catch-up tools such as the Back in the Loop Glean agent, and coffee chats to ease back in [6]. If you need time beyond your parental leave, you can use Flexible Paid Time Off in coordination with your manager. That means giving double the notice of the time requested and submitting the dates in Workday as Paid Time Off [10]. You can't extend paid parental leave with Paid Caregiver Sick Time unless you have a family member with a serious health condition [10]. About a week before you return, the Absence Management team will email you to confirm your return date [8]. Team members also describe blocking family time on their calendars and fitting work around a child's routine using GitLab's asynchronous culture [2][4]. Some local rules do allow reduced schedules. In Luxembourg, statutory parental leave can be taken part-time (for example 8–12 months at 50% of working hours, or 1–2 half days a week), and split or partial leave is at the employer's discretion [5]. In California, CFRA bonding leave can be taken in non-continuous blocks, usually of at least two weeks [7]. The sources don't say whether a formal part-time schedule is available in other countries, so check with your manager and the Absence Management team.
  - Draft reason: Says the sources have no formal part-time option. The expected answer is yes, at 50% capacity.
- **q23: Can I spend a few months working from a beach in another country?** (paraphrase, passage retrieved)
  - Expected: Yes, with manager approval, for up to 183 days per calendar year. Beyond that it counts as a long-term relocation.
  - Got: Yes, generally. Team members may work remotely while traveling as digital nomads and can live and work from any country for up to 183 days (about 6 months) without submitting a long-term relocation request [3]. You must still live in your primary location for at least 183 days per calendar year, so at least half of your working time has to be from there [7]. If you stay in one location for more than 6 months in a calendar year, whether in one stretch or added up, it counts as your residence and you must complete the long-term relocation process [4]. That process can change your compensation and employment agreement [3]. A few conditions apply to a stay of a few months. You are responsible for your own health insurance, visas and other travel needs [4]. You also handle the tax and legal requirements and cover any visa costs [3]. Travel on a digital nomad visa may be prohibited in countries where GitLab has an established entity [3]. If your role requires time zone alignment, you still have to meet it [4]. You cannot use the Business Accident Travel Policy or claim travel expenses [4], and co-working space is not reimbursable during personal travel [5]. In some jurisdictions even short stays can make you liable for payroll tax, so check with your tax advisor before you go [4]. If you think you may exceed the 183-day limit, contact the People Operations Team immediately [7]. For stays under 6 months, you don't need to update your address in Workday [4]. Your manager is responsible for making sure you meet the primary-location requirement [7], so it makes sense to tell them about your plans. On the practical side, before you book, ask the host or campground for a speed test of their WiFi and bring a backup internet source such as a mobile hotspot [10].
  - Draft reason: Gets 183 days and long-term relocation right, but only suggests telling the manager instead of saying approval is needed.
- **q25: Who should do most of the talking when a boss meets with someone on their team?** (paraphrase, passage missed)
  - Expected: The direct report: about 80%, with the manager talking about 20%.
  - Got: The sources don't set a single rule for who talks most in every 1-1, but for career development discussions they point to the team member leading. A suggested best practice is for the team member to open the meeting by sharing their goals for the conversation, while the manager's job is to listen, understand their wishes and help them explore options [1]. Managers are asked not to interject, to let the team member finish before speaking, and not to be judgemental [1]. The manager does still contribute, since this is also a time to give feedback, suggestions, recommendations and guidance, and to connect the team member with people and resources [1]. Managers should come prepared to give feedback, make suggestions and ask relevant questions [8]. For 1-1s in general, the guidance suggests a more balanced exchange. One approach has both the manager and the team member bring a list of five topics, discussing first whatever appears on both lists [2]. Feedback should go both ways at least as often as the 1-1 takes place [2]. The coaching guidance also stresses listening: be fully present, listen with curiosity and without judgement, and leave room for silence while the other person thinks [9].
  - Draft reason: Says team members lead career talks but calls 1-1s in general "more balanced". The expected answer is 80/20 in favor of the direct report.
- **q32: How has GitLab's headcount changed between 2020 and January 2026?** (multi-document, passage missed)
  - Expected: From over 1,200 team members in 2020 to about 2,580 as of January 31, 2026.
  - Got: The sources do not give GitLab's headcount for 2020 or for January 2026, so I can't describe how it changed over that period. The closest figures are 2,132 team members in March 2024 [9] and 2,500+ as of 2026-04-01 [5]. The 2026 figure is the team page count rounded down to the nearest hundred [5]. The fiscal year 2026 annual report also says average headcount grew in sales and marketing, research and development, general and administrative, and customer support and professional services compared with fiscal year 2025, but it gives no totals [4][6][10][8].
  - Draft reason: Has neither the 2020 nor the January 2026 number, and says so.
