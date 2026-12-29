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

### 2026-12-29 22:00 IST — Antigravity — Cloud Drive Vault (/drive) added to global-funn-ai
- Done:
  - Researched TechGPTX video `-1e1NUh1Iu4` (*"I Built My Own Cloud Storage App Using Google Drive & AI!"*) — Google Drive-backed personal cloud storage with `Phone Backup` / `Images` / `Videos` / `Projects` folders, duplicate finder, hidden dotfiles viewer (`.gitignore`), 30-day Trash restore, and media preview.
  - Built & pushed to `global-funn-ai` `main` (`5105162`, cleanly on top of `b1a8050`):
    - `src/app/drive/page.tsx` — styled with `gx-` / `saaf` theme; supports real Google Drive REST API v3 via in-memory browser OAuth (`NEXT_PUBLIC_GOOGLE_CLIENT_ID`), quota bar, backup folder creation, multipart file upload, MD5 duplicate detector, hidden files toggle, 30-day Trash restore/delete, media preview modal, AI cleanup/organize tips via `/api/chat`, and an honest Demo Mode when `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is not set.
    - `src/app/api/drive-config/route.ts` — safe `GET` returning configuration status & setup steps (never exposes secrets).
    - `src/app/home/page.tsx` — listed `/drive` under `Automation aur AI` in Saare tools (keeping `/` clean per `global-funn-ai/HANDOFF.md`).
  - Verified with `npm run build` (`exit 0`).
- Branch / PR: `global-funn-ai` `main` (`5105162`), `global-funn-live-news` `main` (this HANDOFF update).
- Next / user-only:
  - Enable Google Drive API in Google Cloud Console, create Web OAuth Client ID with origin `https://ai.globalfunn.in`, add `NEXT_PUBLIC_GOOGLE_CLIENT_ID` on Vercel, and redeploy to activate live Google Drive sync on `https://ai.globalfunn.in/drive`.

### 2026-12-28 23:02 IST — Antigravity — WhatsApp AI Agent webhook + Video Styles/Skills API in global-funn-ai
- Done:
  - Researched both requested YouTube videos:
    - `j6XAxUoAGGM`: *Build Your AI Agent in 12 Minutes & Connect with WhatsApp (No Coding)* (*Learning and Earning with Anjum Iqbal*) — WhatsApp AI agent + security warning against storing secrets/passwords on the agent host.
    - `Ei2Lf3fP_6I`: *How to Recreate ANY Viral Short Film with AI (100% Free)* (*LABS `@canal-labs`*) — save reusable workflows as GitHub-hosted skills/plugins to save local storage; free/open-source vs closed cloud video models.
  - Implemented & pushed to `global-funn-ai` `main` (`0db2a98`, cleanly rebased on top of `e4092d1 feat(video): free text/image to video with sound via LTX-2.5`):
    - `src/app/api/whatsapp/route.ts` — Meta WhatsApp Cloud API webhook (`GET` verification + safe status, `POST` incoming message routed through `/api/chat` engine mode) with automatic secret-probe blocking safeguard.
    - `src/app/api/video-styles/route.ts` — Reusable GitHub-hosted video styles & skills registry (`GET` lists 6 presets; `POST` generates JSON production specs via `/api/chat` with `remotion_reels_autopilot.yml` dispatch hints).
- Branch / PR: `global-funn-ai` `main` (`0db2a98`), `global-funn-live-news` `main` (this HANDOFF update).
- Next / user-only:
  - To activate live WhatsApp replies on `ai.globalfunn.in/api/whatsapp`, add Meta Cloud API env vars on Vercel (`WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`).
  - Run `.\Setup_All_Channels.ps1` on PC for `@GLOBALFUNNLiveNews` and Julie G's 3 channels. Active YouTube strike note expires 4 Jan 2027.

### 2026-12-28 21:25 IST — Antigravity — Remotion 9:16 Reels autopilot built & first Short live on YouTube
- Done:
  - Built & pushed `global-funn-cloud-autopilot` (`e5de6f1`, `9e26c89`): **Global Funn AI + Remotion 9:16 Reels Autopilot** (`remotion_reels/` + `.github/workflows/remotion_reels_autopilot.yml`), supporting 7 channel themes (`tech`, `news`, `bhakti`, `julie_cooking`, `julie_health`, `julie_travel`, `movies`).
  - Integrated directly with `https://ai.globalfunn.in/api/chat` (Groq/11-provider router), `edge-tts` (`gTTS` fallback), Remotion `1080x1920 @ 30fps` Aurora Glass motion graphics, thumbnail extraction, and isolated per-channel YouTube upload.
  - First live run **`52329598680`** (`channel=tech`, `5m 14s`) **succeeded**:
    - AI script via `groq` (`openai/gpt-oss-120b`) + Hindi TTS `hi-IN-MadhurNeural` (`266 KB`)
    - Rendered `gf_remotion_tech_20261228_1548.mp4` (`46.44s`, `6.53 MB`)
    - Uploaded **LIVE** to `GLOBAL FUNN`: **https://youtu.be/1_-tCe-SQ5A** (`[THUMB OK]`).
- Branch / PR: `global-funn-cloud-autopilot` `main` (`9e26c89`), `global-funn-live-news` `main` (this HANDOFF update).
- Next / user-only:
  - Run `.\Setup_All_Channels.ps1` on PC to generate OAuth secrets for `@GLOBALFUNNLiveNews` and Julie G's 3 channels (`julie_cooking`, `julie_health`, `julie_travel`), then dispatch `remotion_reels_autopilot.yml` for any channel. Active YouTube strike note expires 4 Jan 2027.

### 2026-12-28 18:10 IST — Antigravity — image-gen free fallback + unified OAuth setup for News & Julie G
- Done:
  - `global-funn-ai` (`bc35062` pushed to `main`): added free Pollinations default-tier image fetch fallback to `src/app/api/image-gen/route.ts` before falling back to static SVG when Cloudflare keys are unset.
  - `global-funn-cloud-autopilot` (`6e8bd6b` pushed to `main`): added `auth_channel.py` (presets: `news`, `julie_cooking`, `julie_health`, `julie_travel`, `movies`) and one-click `Setup_All_Channels.ps1` to authorize each channel and push tokens directly via `gh secret set`.
  - User confirmed Julie G's new YouTube channel(s) are now created.
- Branch / PR: `global-funn-ai` `main` (`bc35062`), `global-funn-cloud-autopilot` `main` (`6e8bd6b`), `global-funn-live-news` `main` (this HANDOFF update).
- Remaining user-only items:
  - Run `.\Setup_All_Channels.ps1` on PC (interactive Google OAuth login is required to generate `YT_TOKEN_NEWS_JSON`, `YT_TOKEN_JULIE_COOKING_JSON`, `YT_TOKEN_JULIE_HEALTH_JSON`, `YT_TOKEN_JULIE_TRAVEL_JSON`).
  - Optional: add Cloudflare keys on Vercel and run `scp`/`ssh` to `root@201.18.192.185:/opt/gf-studio` from PC for Vanraj VPS upload. Active YouTube strike note expires 4 Jan 2027.

### 2026-12-28 16:45 IST — Antigravity — Pushed AI/Bhakti fixes + Julie G 3-channel launch kit
- Done:
  - `global-funn-ai` (`3c96535` pushed to `main`): fixed UTF-8 mojibake (`â€”` → `—`) in `src/app/api/nano-banana/route.ts` and `src/app/api/creatorpulse/generate/route.ts`; removed `&model=flux` from Pollinations fallback URL (was returning `402 Payment Required` under rapid calls).
  - `global-funn-cloud-autopilot` (`605adb3` pushed to `main`): updated `upload_powerhouse_pack.py` to emit a visible GitHub Actions `::warning::` annotation and log exact `remaining` track count in `GITHUB_STEP_SUMMARY` when YouTube hits `uploadLimitExceeded` / `quotaExceeded`. Verified with `py_compile` (`PY_CHECK_OK`).
  - Built **Julie G 3-channel launch kit** (`Julie G Cooking`, `Julie G Lifestyle & Health`, `Julie G Travel`) in `/home/antigravity/julie_g_channels/` (`SETUP_GUIDE.md`, `channels_config.json`, 9 exact-size YouTube PNGs: `2560x1440` banners, `800x800` logos, `150x150` watermarks); uploading to Google Drive.
- Branch / PR: `global-funn-ai` `main` (`3c96535`), `global-funn-cloud-autopilot` `main` (`605adb3`), `global-funn-live-news` `main` (this HANDOFF update).
- Remaining user-only items:
  - Create the 3 Julie G Brand Channels at `https://www.youtube.com/account` (YouTube API cannot create channels) and add OAuth secrets (`YT_TOKEN_JULIE_COOKING_JSON`, `YT_TOKEN_JULIE_HEALTH_JSON`, `YT_TOKEN_JULIE_TRAVEL_JSON`).
  - Add `YT_TOKEN_NEWS_JSON` (`auth_news_channel.py`) for `@GLOBALFUNNLiveNews` and optional Cloudflare/Pexels keys in Vercel/GitHub Secrets.
  - Active YouTube strike note expires 4 Jan 2027.

### 2026-12-28 16:10 IST — Antigravity — Vanraj pilot rendered + full cross-channel audit
- Done:
  - Built & rendered original copyright-safe 6-chapter animated pilot for **Global Movie Studio ("वनराज का रक्षक")** in `/home/antigravity/vanraj_movie/` (synced to Google Drive folder `1T1h9-jL_0x69JrJ2GKpR8ngdGdKwgOIq`):
    - `output/vanraj_ka_rakshak_pilot_1080p.mp4` (`1920x1080`, `h264`/`aac`, `24fps`, `134.00s`, `24,029,977 bytes` / `22.92 MB`) — 6 real stylized 3D keyframes (Pollinations default free tier, NOT Disney), Hindi narration (`edge-tts` `hi-IN-MadhurNeural`), 100% original numpy synthesized ambient bed (zero copyright risk), Ken Burns zoompan.
    - `assets/character_bible.json` (6 locked characters), `assets/shot_list_60.json` (60-shot storyboard for `ch1_01..ch3_20`), `build_movie.ps1` (tested with pwsh 7.4.6 + ffmpeg), `output/metadata.json` (`madeForKids: true`, brand-safe tag `"hindi jungle kahani 3d"`).
  - Re-audited all channels & workflows:
    - `@JulieBhakti` (`52248354963`): 4/13 tracks live, hit YouTube `uploadLimitExceeded` (HTTP 400); `upload_powerhouse_pack.py` catches it and exits 0 (silent green workflow).
    - `@GLOBALFUNNLiveNews` (`52237501363`): `YT_TOKEN_NEWS_JSON` still unset so scheduled runs dry-run; direct LLM keys (`GROQ/GEMINI/OPENROUTER`) unset so it falls back to `Zero-Key-v6-LocalDesk`.
    - `@niteshkumar0326` Tech (`52259089524`): healthy (`Nothing Phone 4c 5G` live at https://youtu.be/hsQN0qCRFxg); `PEXELS_API_KEY` empty (uses 3D renders).
    - CreatorPulse VPS worker (`52275055167`): live & healthy, reached `http://201.18.192.185:8090/api/remote/peek` (`waiting=0`).
    - `global-funn-ai` (`ai.globalfunn.in`): `/`, `/chat`, `/deploy`, `/studio`, `/api/health` return `200`; `/api/image-gen` returns SVG fallback (Cloudflare keys missing); `/api/nano-banana` uses Pollinations `&model=flux` which returned `402 Payment Required` during rapid tests (default endpoint without `model=flux` works with spacing); mojibake (`â€”`) in `nano-banana/route.ts` and `creatorpulse/generate/route.ts`; `/api/connectors/status` returns `404`.
- Branch / PR: `global-funn-live-news` `main` (this HANDOFF update only).
- Next / blocked on user:
  - Set `YT_TOKEN_NEWS_JSON` (`auth_news_channel.py`) for `@GLOBALFUNNLiveNews` and a dedicated `YT_TOKEN_MOVIES_JSON` for `@GlobalMovieStudio`.
  - Space `@JulieBhakti` uploads across days (and consider exiting non-zero or annotating summary on `uploadLimitExceeded`).
  - Fix `/api/image-gen` Cloudflare keys, `/api/nano-banana` `model=flux` 402 fallback, and mojibake in `global-funn-ai`.
  - Full 30-min Vanraj feature still needs 60 full-motion video clips (`ch1_01..ch3_20`) from Veo/Kling/Runway/Blender using `assets/shot_list_60.json` + keyframes; VPS upload (`201.18.192.185:/opt/gf-studio`) needs user's PC SSH access. Active YouTube strike note expires 4 Jan 2027.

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
