# Why v1 missed

The 12 questions whose passage was not in the top 5 with vector search, labeled by hand (drafted by Claude) after reading each passage.

| Cause | Questions | What happened |
| --- | --- | --- |
| Vocabulary mismatch | q19, q21, q25, q32 | The question and the passage use different words: "cap on vacation" and "limit on PTO", "part-time" and "50% capacity", "boss" and "manager", "headcount" and "team members" |
| Exact term lost | q29, q30 | "JiHu" and "2703(d)" mean little to the embedding model |
| Several topics in one question | q33, q34, q35 | One vector has to stand for two questions, and the second passage ranks 6th to 10th |
| Answer split or buried by chunking | q09, q23, q28 | SAFE is spread over four chunks; the other two are a sentence inside a chunk about something else |

None came from bad parsing. q28 was still answered correctly, from a page the answer key doesn't list.
