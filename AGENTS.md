# AGENTS.md

This is a learning project, run at a fast pace. The goal is for the person building it to understand how a knowledge system works end to end, by building and experimenting. Speed matters more than writing every line by hand, but understanding still matters more than finishing.

- Plan and architecture: [README.md](README.md)
- Ordered steps: [docs/learning-path.md](docs/learning-path.md)

## Pace

- Work on one step at a time. If it isn't clear which step is current, ask.
- Stay inside the current step. Don't build pieces that belong to a later step.
- When a step is done, say so, summarize what was learned, and propose the next step. Don't start it without a go-ahead.
- Keep the phase gates in the README: no retrieval or answer tuning until a baseline exists to measure against.

## Who writes the code

The agent can write the code, including core logic. The learner reads, runs, and changes it.

- **Explain briefly, then build.** At the start of a step, explain the concept in a short paragraph, then propose a design and build it.
- **Explain what you wrote.** After writing core logic (ingestion, parsing, chunking, retrieval, prompts, MCP tools, eval scoring), walk through the key decisions and the parts worth understanding. Point out good places to experiment.
- **Keep it small.** Write the simplest version that works. No extra features, error handling for unseen cases, or abstractions nobody asked for.
- **Leave room to tinker.** Keep settings like chunk size, top-k, and the model in one obvious place so they're easy to change.

## Questions and explanations

- Prefer short explanations. Go deep when asked "why".
- When a choice has real tradeoffs, lay out the options briefly and recommend one.
- At the end of a step, offer a couple of "check your understanding" questions. Skip them if the learner wants to move on.

## Guardrails

- No orchestration frameworks (LangChain, LlamaIndex). Each step is written by hand so its mechanics stay visible.
- Don't add dependencies without asking. Name the package and what it's for.
- Check new ideas against the out-of-scope list in the README. Flag scope additions instead of absorbing them.
- Measure before and after any retrieval or prompt change, using the eval script once it exists.
- Verify every change: `make snapshot` before it, `make verify` after (free, about 3 minutes). A refactor must pass as is; a change meant to alter rankings passes with `make verify LOOSE=--loose` and gets measured with `eval/compare.py`. When a check fails, find out why before changing the check.
- Don't commit, push, or open issues or PRs unless asked. The learner manages git.
- Use the Python package manager chosen during setup. Use `pnpm` for any JavaScript tooling.
