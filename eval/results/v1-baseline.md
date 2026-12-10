# v1-baseline

claude-opus-5-5 at low effort, top 5 by exact cosine search, BAAI/bge-small-en-v1.5.

**Grades drafted by Claude Opus 5.5 (the same model that wrote the answers).** A person has reviewed 0 of 41; 6 close calls are still open.

| Measure | Score |
| --- | --- |
| Right document retrieved | 31 of 36 (86%) |
| Right passage retrieved | 24 of 36 (67%) |
| Correct answers, all questions | 30 of 41 (73%) |
| Refused when there is no answer | 5 of 5 (100%) |
| Citations that support the answer | 102 of 102 (100%) |
| Median seconds for Claude | 2.9 |
| Tokens in / out | 93,444 / 9,124 |

## By question type

| Type | Right passage | Correct answer |
| --- | --- | --- |
| lookup | 15 of 16 (94%) | 15 of 16 (94%) |
| paraphrase | 7 of 11 (64%) | 7 of 11 (64%) |
| exact-term | 1 of 4 (25%) | 2 of 4 (50%) |
| multi-document | 1 of 5 (20%) | 1 of 5 (20%) |
| no-answer | n/a | 5 of 5 (100%) |

## Which half to blame

Questions that have an answer in the corpus.

| | Correct | Wrong or refused |
| --- | --- | --- |
| Passage retrieved | 24 | 0 |
| Passage missed | 1 | 11 |

Wrong with the passage retrieved points to generation. Wrong with it missed points to retrieval.

## Wrong answers

- **q09: What does each letter in the SAFE framework stand for?** (lookup, passage missed)
  - Expected: Sensitive, Accurate, Financial, Effect.
  - Got: The sources only explain that the E in SAFE stands for Effect, meaning the intentional and unintentional effect that shared information may have on the company [1]. They do not say what the S, A or F stand for. For the full definition, you could ask the VP of Legal, Corporate, who takes questions in the #safe Slack channel [1].
  - Draft reason: Gives only the E. S, A and F are missing, and it says so.
- **q19: Is there a cap on vacation days?** (paraphrase, passage missed)
  - Expected: No specific limit, but more than 25 consecutive calendar days needs special permission.
  - Got: The sources don't describe a general company-wide cap on vacation days. They only cover a few country-specific details. In the Netherlands, GitLab BV provides a minimum of 20 vacation days a year, accrued at 1.67 days per month, pro-rated for partial years [1]. Unused Netherlands days carry over to the next calendar year but expire on July 1st [1]. That entitlement is described as a minimum, not a maximum [1]. For France, entitlement follows French labor law plus additional RTT days, and team members also have flexible time off through GitLab's PTO policy; no specific upper limit is stated [3]. The only explicit limit the sources mention is for public holidays, not vacation: Workday tracks a public holiday balance, and if you hit that limit you can use the Flexible PTO policy for extra days [4]. The sources don't say whether GitLab's Flexible PTO policy itself has a cap.
  - Draft reason: Never gives the policy: no set limit, with permission needed past 25 consecutive days. It reports country details instead.
- **q21: Can I ease back in part-time after having a baby?** (paraphrase, passage missed)
  - Expected: Yes. Team members can return at 50% capacity, arranged with their manager.
  - Got: The sources don't cover whether GitLab offers a part-time or phased return after parental leave; they only describe the welcome back email confirming your return date and general tips for easing the transition, such as expecting a catch-up period, leaning on asynchronous work, and blocking family time on your calendar [1][2][4][5].
  - Draft reason: Refuses. The expected answer is yes, at 50% capacity.
- **q23: Can I spend a few months working from a beach in another country?** (paraphrase, passage missed)
  - Expected: Yes, with manager approval, for up to 183 days per calendar year. Beyond that it counts as a long-term relocation.
  - Got: Yes, generally. Team members can work remotely while travelling and can live and work from any country for up to 183 days (about 6 months) without filing a long-term relocation request [5]. If the stay is under 6 months, you don't need to update your address in Workday [2]. Time spent in temporary locations for 183 days or less does not change your compensation or employment agreement [5]. There are a few conditions. You must still live in your primary location for at least 183 days a year [5]. If you stay somewhere, or add up stays there, for more than 6 months in one calendar year, it becomes your residence and you must go through the long-term relocation process [2]. That can change your compensation and employment agreement [5]. You are responsible for your own health insurance, visas and anything else tied to the trip [2]. Because the trip is your choice, you can't use the Business Accident Travel Policy or expense any travel costs [2]. If your role requires you to align with a time zone, you still have to meet that requirement [2]. If you use a digital nomad visa, it's up to you to understand its tax and legal requirements and to pay any visa costs [5]. Travel on such a visa may not be allowed in countries where GitLab has an established entity [5]. Some jurisdictions can charge payroll tax even on short stays, so check with a tax advisor before you go [2]. For the practical side, ask your accommodation for a speed test of its WiFi before booking, and bring a backup connection such as a smartphone or mobile hotspot [4].
  - Draft reason: Gets yes, 183 days and long-term relocation right, but leaves out manager approval. No retrieved chunk mentions it.
- **q25: Who should do most of the talking when a boss meets with someone on their team?** (paraphrase, passage missed)
  - Expected: The direct report: about 80%, with the manager talking about 20%.
  - Got: The sources don't set a single rule for every meeting, but they consistently point toward the team member doing most of the talking while the manager listens. In career development 1-1s, a suggested best practice is for the team member to open the meeting by stating their goals for the conversation. The manager's job is to listen, understand their wishes, and avoid interjecting until the team member has finished speaking [2]. The manager can still use that time to give feedback, suggestions, recommendations and guidance [2][3]. In performance discussions, managers are likewise told to listen actively and ask open questions when they want to find out more [1]. The coaching guidance says listening shows you are fully present, and that you should allow silence while the person processes a question [4].
  - Draft reason: Right direction (the team member), but without the 80/20 split. It infers this from advice about listening.
- **q29: What is JiHu?** (exact-term, passage missed)
  - Expected: An independent Chinese company, set up as a GitLab joint venture, that licenses GitLab's technology to serve the Chinese market. The 10-K reports it as a variable interest entity.
  - Got: JiHu is an independent Chinese company to which GitLab Inc. has licensed its technology, as announced in the blog post "GitLab licensed its technology to new independent Chinese company" [4]. GitLab Inc. supports JiHu in several ways. For example, JiHu draws on GitLab's expertise, particularly in operating GitLab as a SaaS product. GitLab may charge for consulting that goes beyond a quick Slack response, as agreed in GitLab's Technical Services Agreement with JiHu [5]. JiHu offers its own GitLab distributions. Proprietary features for these are kept in the /jh directory, but most contributions from JiHu team members are expected to go to GitLab Core [3]. Those contributions are labeled "JiHu contribution" through automation [2]. The sources do not give further detail about the company itself, such as when it was founded or who owns it.
  - Draft reason: Right that it is an independent Chinese company licensing GitLab technology. Misses the joint venture and that it serves the Chinese market.
- **q30: What does a 2703(d) order get law enforcement?** (exact-term, passage missed)
  - Expected: Basic subscriber information, support records, service and website usage metadata, and billing invoices.
  - Got: The sources describe the general requirements for serving law enforcement requests on GitLab and how GitLab handles international MLAT requests, but none of them mention a 2703(d) order or what data such an order would get law enforcement [2][4].
  - Draft reason: Refuses. The expected answer lists five kinds of data.
- **q32: How has GitLab's headcount changed between 2020 and January 2026?** (multi-document, passage missed)
  - Expected: From over 1,200 team members in 2020 to about 2,580 as of January 31, 2026.
  - Got: The sources don't give a headcount for 2020 or for January 2026, so I can't describe the full change over that period. What they do show is more recent growth. In March 2024 the team had grown to 2,132 people [4]. As of 1 April 2026 the headcount was listed as 2,500+, and the whole team works remotely [2]. That 2,500+ figure comes from the GitLab team page, is updated each quarter after the earnings call, and is rounded down to the nearest hundred [2]. So the actual number may be somewhat higher.
  - Draft reason: Has neither the 2020 nor the January 2026 number, and says so.
- **q33: Do I have the same deadline for corporate card receipts as for out-of-pocket expense claims?** (multi-document, passage missed)
  - Expected: No. Card receipts are due within 30 days of the transaction. Out-of-pocket claims have 90 days from purchase.
  - Got: The sources do not say what the deadline is for submitting corporate card receipts, so I can't compare the two. For out-of-pocket claims, expenses submitted more than 90 days after the purchase date are not reimbursed unless your manager approves them [1]. The corporate credit card section only points to another page for the current policy and procedures, and that page is not included here [3].
  - Draft reason: Has the 90-day limit but not the 30-day card limit, so it cannot compare them.
- **q34: I want to buy a $30,000 tool. Can I expense it, and how many vendor bids do I need?** (multi-document, passage missed)
  - Expected: No, anything over $5,000 goes through procurement in Zip. New spend of $25K to $100K needs 2 vendor bids.
  - Got: For new spend between $25K and $100K, the process is a business-led quick-bid with 2 vendor bids required, so a $30,000 tool would need 2 bids [3]. Note that the Zip Request route for purchase requests applies to new spend under $25K, while new spend at your level goes through the RFP Process [3]. Purchases with a total contract value over $5,000 also require a purchase order unless the PO Exception Policy applies [2]. The sources don't say outright whether a $30,000 tool can be expensed, but they point away from it. The Home Office Equipment and Software exception, where no Zip Purchase Request is needed, only covers individual work-use items under $5K [1]. For buying goods and services on behalf of the company, you should first check the Signature Authorization Matrix for approval requirements, then follow the Procurement purchasing process and have the vendor invoice Accounts Payable at ap@gitlab.com [5]. That guidance separates such purchases from travel and incidentals, which are self-funded and submitted for reimbursement in Navan [5]. You, as the requester, are responsible for final review and approval of the vendor's invoices [5].
  - Draft reason: 2 bids is right. On expensing it only says the sources "point away from it" instead of no, over $5,000 goes through procurement.
- **q35: How long does someone I refer count as my referral, and when is the bonus offered?** (multi-document, passage missed)
  - Expected: They count as your referral for 6 months, and the bonus is offered once they've been employed for 3 months.
  - Got: The sources don't say how long a referral stays valid or attributed to you, so that part of your question isn't covered. What they do say is that for a candidate referred multiple times, the referral date is the date the referral was submitted for the position the candidate ultimately accepts [1]. On timing, the referral bonus is offered once the new team member has been employed with GitLab for 3 months [2]. The base amount is a flat $1,500 for a new hire [2]. For Account Executive referrals with a hire date between December 8, 2025 and February 23, 2026, it is increased to $7,000 for Commercial or New Business roles and $10,000 for Strategic or Major roles [5]. People Operations processes referral bonuses weekly and adds them as One Time Payments in Workday after confirming all qualifications are met, then notifies Payroll [4]. Contract and temporary roles, including internships, aren't eligible, unless an intern converts to a team member in the same or a similar role [3].
  - Draft reason: Has the 3 months but not the 6-month referral period.
