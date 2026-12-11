// Sample questions to try, picked from the eval sets (eval/golden.jsonl, golden-okf.jsonl, restricted.jsonl),
// so each one has a known source and answer. Add or swap questions here; the groups are what each one tests.
// `catalog` and `user` are set when the sample is picked. Without a catalog, the search covers all of them.
export const SAMPLES = [
  {
    group: 'Markdown (handbook)',
    questions: [
      { question: 'What is the nightly hotel limit for business travel?' },
      { question: 'Is there a cap on vacation days?' },
      { question: "I'm really tall. Can I get a bigger seat on the plane?" },
    ],
  },
  {
    group: 'HTML (legal pages)',
    questions: [
      { question: 'What does each letter in the SAFE framework stand for?' },
      { question: 'Can the police read my private repo?' },
    ],
  },
  {
    group: 'PDF (10-K, DPA)',
    questions: [
      { question: "What was GitLab's total revenue in fiscal year 2026?" },
      { question: 'How long does a customer have to object to a new sub-processor?' },
    ],
  },
  {
    group: 'Exact terms (keywords should win)',
    questions: [
      { question: 'What is JiHu?' },
      { question: 'What does a 2703(d) order get law enforcement?' },
    ],
  },
  {
    group: 'Across several documents',
    questions: [
      { question: "How has GitLab's headcount changed between 2020 and January 2026?" },
      { question: 'I want to buy a $30,000 tool. Can I expense it, and how many vendor bids do I need?' },
    ],
  },
  {
    group: 'OKF bundles',
    questions: [
      { question: 'What caused the Challenger disaster?', catalog: 'spaceflight-mishaps' },
      { question: 'What did NASA change to fix the problem that destroyed Challenger?', catalog: 'spaceflight-mishaps' },
      { question: 'Which RFC replaced TLS 1.2, and when?', catalog: 'ietf-rfcs' },
    ],
  },
  {
    group: 'Restricted (needs the right user)',
    questions: [
      { question: 'What does a compa-ratio below 0.80 mean?', user: 'people-partner' },
      { question: 'Over how many years are laptops depreciated?', user: 'executive' },
    ],
  },
  {
    group: 'Not in the corpus (should find nothing)',
    questions: [
      { question: 'How much does GitLab Premium cost per user per month?' },
      { question: 'How much parental leave does GitHub give its employees?' },
    ],
  },
]
