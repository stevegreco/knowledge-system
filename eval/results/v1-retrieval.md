# Retrieval hit rate @5

Exact cosine search, `BAAI/bge-small-en-v1.5`, chunks of up to 400 tokens with 50 overlap.

| Type | Questions | Document hit | Passage hit |
| --- | --- | --- | --- |
| lookup | 16 | 16 (100%) | 15 (94%) |
| paraphrase | 11 | 11 (100%) | 7 (64%) |
| exact-term | 4 | 2 (50%) | 1 (25%) |
| multi-document | 5 | 2 (40%) | 1 (20%) |
| **all** | 36 | 31 (86%) | 24 (67%) |

## Passage misses

| Question | Type | Right document? | Evidence rank | Top result |
| --- | --- | --- | --- | --- |
| q09: What does each letter in the SAFE framework stand for? | lookup | yes | 10, 9, 19, 1 | GitLab SAFE Framework > SAFE > Why SAFE? > WHAT IS SAFE? > Effect: |
| q19: Is there a cap on vacation days? | paraphrase | yes | over 50 | GitLab BV (Netherlands) Benefits > Time Off Policies > Vacation Time |
| q21: Can I ease back in part-time after having a baby? | paraphrase | yes | 7, 8 | Leave Types > GitLab Parental Leave > Returning to Work |
| q23: Can I spend a few months working from a beach in another country? | paraphrase | yes | over 50 | Relocation > Relocation / Address Change > Long-Term Relocation > Eligibility to Work |
| q25: Who should do most of the talking when a boss meets with someone on their team? | paraphrase | yes | 27 | Underperformance > Coaching |
| q28: What is Zip used for? | exact-term | no | over 50, over 50 | Tips for Submitting a Zip Request |
| q29: What is JiHu? | exact-term | no | over 50, 12 | JiHu Support > Brand |
| q30: What does a 2703(d) order get law enforcement? | exact-term | yes | 16 | Anti-Harassment Policy > Classification of disciplinary action > Level 4 |
| q32: How has GitLab's headcount changed between 2020 and January 2026? | multi-document | no | over 50, over 50 | GitLab Website Terms of Use |
| q33: Do I have the same deadline for corporate card receipts as for out-of-pocket expense claims? | multi-document | no | 8, 1 | Global Travel and Expense Policy > 3. General Guidelines |
| q34: I want to buy a $30,000 tool. Can I expense it, and how many vendor bids do I need? | multi-document | no | 6, 3 | Tips for Submitting a Zip Request |
| q35: How long does someone I refer count as my referral, and when is the bonus offered? | multi-document | yes | 10, 2 | Referral Operations > Adding a Referral to Workday (People Operations Team) |
