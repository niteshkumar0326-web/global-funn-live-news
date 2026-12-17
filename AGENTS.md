# Repository Working Rules

## Superpowers development workflow
This repository vendors selected skills from the MIT-licensed [obra/superpowers](https://github.com/obra/superpowers) project under `.agents/skills/`.

Before non-trivial feature work, consult the relevant local skill:
- `using-superpowers`: discover applicable workflows
- `brainstorming`: clarify scope and design before substantial new behavior
- `writing-plans`: produce a concrete implementation plan
- `test-driven-development`: use a red/green/refactor test cycle where practical
- `systematic-debugging`: investigate failures before changing code
- `requesting-code-review` and `receiving-code-review`: review major changes and verify feedback
- `finishing-a-development-branch`: verify before proposing integration

## GLOBAL FUNN editorial safeguards
- Do not invent facts, sources, quotes, eyewitness accounts, images, or URLs.
- Keep evidence links visible; label claims Confirmed, Developing, Disputed, or Not Verified.
- A URL alone never verifies a claim. Routine eligible stories may publish automatically only after every configured evidence, attribution, rights, safety, duplicate and media-QC gate passes; no per-video approval is required.
- Hold sensitive, disputed, unsupported, privacy-invasive or high-consequence stories for human review. Fail closed on missing, stale, conflicting or unavailable evidence.
- Label AI-generated illustrations; respect privacy, dignity, copyright, and media permissions.
- Support an owner-controlled emergency pause. Never bypass YouTube policy, API quota, OAuth consent or copyright restrictions.

## Engineering safeguards
- Preserve the existing Next.js App Router architecture and existing newsroom modules.
- Prefer small, reversible changes; do not replace the application with the upstream skills repository.
- Do not commit secrets, API keys, personal data, or uploaded media.
- Verify builds/tests and report their actual status; never claim checks passed without evidence.
- Browser-local storage must be described accurately and must not be represented as cloud sync.
- Keep credentials in encrypted server-side secrets; never expose privileged keys to browser code.
- Paid infrastructure provisioning and account OAuth consent require the account owner's authorized action; routine news publication must not require repeated owner approval.

## Token-efficient AI coding workflow
- Start with `docs/AI_CONTEXT_INDEX.md`; open `docs/TOKEN_TOOLKIT_RESEARCH.md` only for tool selection or evaluation.
- If Code Review Graph MCP is available, request minimal task context and impact results; verify against source and tests.
- Use Headroom MCP to compress large outputs on demand. Optional proxy mode compresses supported Claude API traffic; see the workflow guide.
- Avoid whole-repository reads and repeated full build-history dumps. Preserve exact compiler errors, security warnings, evidence and editorial facts.
- Do not stack overlapping compression proxies without matched-task quality and token measurements.
- The mobile `/ai-context` route creates a manual copy/paste handover; it does not connect to desktop MCP or sync notes across devices.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

## Multi-AI session protocol
Start: read the newest entry in `docs/HANDOFF.md`. End: add a new entry at the top and push. GitHub is the single source of truth across Claude, Codex, Antigravity and VS Code.
