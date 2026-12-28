# Handoff log (newest first)

Every AI tool (Claude, Codex/ChatGPT, Antigravity/Gemini, VS Code) adds an entry here at session end. Short, no secrets.

### Template
```
### YYYY-MM-DD HH:MM IST — <tool> — <title>
- Done:
- Branch / PR:
- Next:
- Blocked / needs user:
```

### 2026-12-28 14:35 IST — Antigravity — Workspace health check & cross-repo sync
- Done:
  - Audited all three connected repos (`global-funn-live-news`, `global-funn-ai`, `global-funn-cloud-autopilot`); all working trees clean on `main` and up to date with `origin/main`.
  - Verified `global-funn-cloud-autopilot` latest Tech Unboxing workflow (`daily_tech_unboxing_cloud.yml`, run `52259089524`, commit `c043217`) succeeded in 6m 43s: rendered 3D Cinematic [LONG] Nothing Phone (4c) 5G (`104.7s`, `44.3 MB`) via `global-funn-ai` (Gemini `gemini-flash-lite-latest`), recovered cleanly from two transient Edge TTS `1006` disconnects via retry, and uploaded https://youtu.be/hsQN0qCRFxg to `@niteshkumar0326`. Python syntax check (`py_compile`) passed on all root scripts.
  - Verified `global-funn-live-news` CreatorPulse render worker (`52210487255`) succeeded earlier today (23m 44s) after moving cron off `:00` (`baf6b54`).
  - Verified `ai.globalfunn.in` (`global-funn-ai`, commit `f68284e` Aurora Glass theme): `/`, `/chat`, `/deploy` return HTTP `200`; `/api/chat` returns `405` (POST-only); `/api/health` returns `ok: true` (version `12.4.0`, all 12 provider flags `true`, cached timestamp `2026-12-27T09:48:11.713Z`). Note: `/api/connectors/status` returns `404` because that route is not present in the current `src/app/api/` layout.
- Branch / PR: `global-funn-live-news` `main` (this HANDOFF update only).
- Next:
  - Configure `YT_TOKEN_NEWS_JSON` in `global-funn-cloud-autopilot` GitHub Secrets (by running `auth_news_channel.py` locally with a browser) so scheduled `daily_3plus3_cloud.yml` runs upload to `@GLOBALFUNNLiveNews` (`UCmcZKg3Ab7N2yGsshxrqtgQ`) instead of falling back to dry-run.
  - Optional: add `PEXELS_API_KEY` / `PIXABAY_API_KEY` / direct LLM fallback secrets in `global-funn-cloud-autopilot` if desired.
  - Keep human editorial review gate active for news bulletins (1 active strike note expires 4 Jan 2027 — avoid mass/duplicate AI content).
- Blocked / needs user: Google OAuth token generation (`YT_TOKEN_NEWS_JSON`) requires interactive browser login on the user's machine.

### 2026-11-29 19:10 IST — Claude — Live News bulletin produced + GLOBAL FUNN AI connector fixes deployed
- Done:
  - GLOBAL FUNN AI (separate app, /home/claude/global-funn-ai, Vercel project prj_YxBgxFsirdslm7p3kzFg0WRjFv8s): fixed dead NVIDIA/DeepSeek model IDs and added a Groq rate-limit fallback in lib/llm.ts; replaced the hardcoded "connected" Connectors page with a live `/api/connectors/status` check. Deployed to production, confirmed READY at ai.globalfunn.in (deployment dpl_2upDD1BMydMbCyVDSSQHwzCzmG9q).
  - Re-scanned the GLOBAL FUNN YouTube/Live News side on request. vidIQ has only 4 credits left (renews 2026-12-09) so deep channel analytics are blocked; `vidiq_user_channels` confirms only the main @niteshkumar0326 channel is linked there, not a separate Live News channel.
  - Found this repo already has a working, config-driven video pipeline at `tools/video_factory/` (Hindi Kokoro TTS + ffmpeg + PIL + editorial gate). Used it instead of building anything new.
  - Wrote and rendered `tools/video_factory/queue/2026-11-29-live-news-sunday.json` (3 stories, each with a named source + source_waiver since only one source could be confirmed per story given noisy/mis-dated search results that day — RBI Oct MPC repo rate hike to 5.50%, 26 Nov trade-union protests against new labour codes [Reuters], IMD Bay of Bengal cyclone alert for AP/Odisha coast). `review.status` left as `"draft"` so the editorial gate forces **private** only — no human sign-off was obtained this session.
  - Rendered both formats successfully: `out/live_news/2026-11-29-live-news-sunday/2026-11-29-live-news-sunday_{short,wide}.mp4` (+ .hi.srt captions, .thumb.jpg, .upload.json with title/description/tags). Sent both mp4s to the user directly in-chat.
- Branch / PR: no new commit to this repo's tracked files besides this HANDOFF entry — the queue/out folders are gitignored by design (media + unreviewed specs never committed). `global-funn-ai` changes were deployed directly to Vercel (separate repo/project, not this one).
- Next:
  - Get the user's sign-off on the 3 stories in the queue spec (or route it through `/verification` + human review per AGENTS.md), flip `review.status` to `"approved"`, and the next render will be upload-eligible.
  - No Google OAuth client exists anywhere in this workspace (`secrets/client_secret.json` missing, `doctor` confirms `token=no` for every channel) — uploading to YouTube from here needs either (a) the user runs `python -m factory auth --channel live_news` on their own machine with a browser, then copies `secrets/live_news.token.json` to wherever renders happen, or (b) upload manually via YouTube Studio using the .upload.json title/description/tags.
  - GLOBAL FUNN AI still needs user action: a valid/fresh GEMINI_API_KEY, billing credits on ANTHROPIC_API_KEY/OPENAI_API_KEY, a free OPENROUTER_API_KEY, and a Google Cloud OAuth client (GOOGLE_CLIENT_ID/SECRET) for Gmail/Drive/Calendar/Sheets — none of these can be created by an agent.
  - 24x7 Live channel automation health could not be inspected this session — the Hostinger Connector MCP only exposes VPS lifecycle operations (start/stop/backup/restore), not shell/log access, so whether the VPS's own Ollama+Qwen cron pipeline is currently healthy is still unverified.
- Blocked / needs user: YouTube OAuth/token for any upload; vidIQ credit top-up for deeper analytics; API keys/billing above; human review of today's 3 stories before public/scheduled publish. 1 active strike (expires 4 Jan 2027): avoid mass/duplicate AI content — today's bulletin uses distinct, dated, sourced stories for this reason.

### 2026-11-23 — Claude — Multi-AI sync + Nord 6 review video
- Done: GEMINI.md and this log added; OnePlus Nord 6 review spec (tools/video_factory/explainers/oneplus_nord_6.json) rendering.
- Next: upload Vivo X500 + Nord 6 videos manually (UPLOAD_PACKAGE.txt in each out/ folder); decide upload automation (Google OAuth or VPS uploader).
- Blocked / needs user: YouTube login for channel creation and uploads. 1 active strike (expires 4 Jan 2027): avoid mass/duplicate AI content.
