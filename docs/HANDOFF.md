# Handoff log (newest first)

Every AI tool (Claude, Codex/ChatGPT, Antigravity/Gemini, VS Code) adds an entry here at session end. Short, no secrets.

### 2027-01-02 16:40 IST - Claude - Found while watching the first real runs
- Wikimedia refuses thumbnail widths outside its own list (429): use 960, 1280, 1920 or 3840, never 1600. Pixabay photo files answer 429 from the VPS; its videos work. `products.fetch` waits and retries, a site that refuses twice is left alone for that video.
- A slow maker's site (Samsung) is `Later`, not `Missing`: nothing is dropped for it. Empty model answers ask the next free model.
- `film.Plate(rigid=True)` for `m_` pictures: the depth move bent a phone. `spec`: the detail spoken in the line is shown beside the product, only words that are in the line.
- News clips: `HOUSE` refuses bathroom drains and campfires for 'pipe' and 'fire' stories.

### 2027-01-02 15:45 IST - Claude - Every gadget video shows its real product; news bulletins with one subject each
Owner: mobile and laptop videos all look alike; only the photo of the product that is spoken about; news must start with the logo, first a short national part, then Dhanbad, nothing mixed, a new bulletin every two hours; long videos are not watched.
- Causes: `global-funn-cloud-autopilot/daily_tech_unboxing_cloud.yml` put the same ten drawn pictures into every video (disabled in GitHub Actions; do not enable it). FunnCut's picture AI drew faces for lines about a phone. All written topics used one paper desk and one drawn phone on the thumbnail.
- New `products.py`: `dress()` puts a photo of exactly the named model on each line (maker's own page, then Wikimedia Commons, credited in the description), photos of things for guides, AI pictures of the thing only when nothing is found. No real photo of a product = no video (`Missing`). A thing's photo is never used twice in 90 days. Written topics are film videos now (`funncut.topic_project`, state `topic_film`), six colour looks. Stranger's QR codes are never shown.
- News: the national Google feed failed all day on one bad byte (`newsdesk.items_of` reads it item by item); BBC Hindi, Amar Ujala and NDTV feeds step in on 429. New subject "धनबाद". `maker_v3.PLAN`: 0/6/12/18 h national + Dhanbad, in between one subject each. No list of headlines. General stock clips are gone: a picture's own title must name the thing, otherwise the story's facts are shown. The Short is the story in the title (before, Top 10 Shorts showed another story).
- Views on 2 Jan: 20 long bulletins 0-3 views each, their Shorts 22-1,100.
- Blocked / needs user: phone verification of GLOBAL FUNN Live News (custom thumbnails are refused, and YouTube stops uploads after about a dozen a day, so a two-hour pace cannot hold until then).
- `tests/live_check.py` checks the real sources; it needs the open internet (push it with a small workflow on a test branch).

### 2027-01-02 12:00 IST - Claude - One scheduled YouTube live a day on GLOBAL FUNN and Julie Bhakti Sagar
Owner: "Julie bhakti aur global funn ke live setting on karo".
- New `tools/gfstudio/livebox.py`: GLOBAL FUNN 20:30, Julie Bhakti 6:00 IST, 45-120 minutes of the channel's own finished long videos, each once, none that was live in the last 3 days. Too little material = no live that day. It never loops: YouTube's inauthentic-content rule covers live too.
- GitHub turns finished videos into parts (job `live:<folder>`, type `livepart`); the server only copies the stream. Broadcast, stream key, chapters and AI label come from the YouTube API, so nobody pastes a key. The replay stays public (live hours count only then).
- Starts 5 Jan 2027 (`live_from`), after the strike. Settings: `live_blocks = off` stops it. State: `live_blocks` in /pulse/api/status.
- Do not restart gfstudio while a channel's state there is upcoming or live.
- Blocked / needs user: Julie Bhakti's token has upload permission only: Channels > Permission dobara dein, every box ticked.

### 2026-12-31 15:10 IST - Claude - Remade videos keep to 3 + 3; disk looked after without local renders
- A remade video whose hour was past went up at once and passed the day's count (Gaming 10, Tech AI 9 uploads; YouTube then stopped kitchen and lifestyle for 3 h). The publisher leaves it to `redo.tick()` on the newer channels.
- Free space fell to 4.7 GB: `disk_guard()` ran only before local renders. `redo_loop` calls it below 6 GB; then uploaded videos go after five hours.

### 2026-12-31 12:07 IST - Claude - The six newer channels strictly 3 long + 3 Shorts a day, published at once
Owner: the newer channels have no content, so a viewer has nothing to watch. Channels: Tech AI, Gaming, kitchen, health, lifestyle, travel (`pulse.NEWER`).
- `pulse.at_once()`: a finished video goes up now, one hour between two of a kind, from 7:00, until the day has 3 of that kind. `redo.pull_up()` also moves up the ones already planned. Older channels keep their best hours.
- `runner.in_turn()`: pictures and renders are made in rounds, one video for every channel first, newer channels in front.
- `runner.fill_new_channels()`: every two hours, a newer channel with fewer than 3 new videos in 24 h and fewer than 3 waiting gets one more.
- `images.py`: pictures at 1344x768 (film.py lifts them 4x anyway), 100 a job, two Kaggle jobs at a time while videos wait, weekly budget 1700 of 1800 minutes.
- Render workers stay up to an hour when videos wait only for pictures, so all three are used.
- `img_kernel.indian()`: every style line said "people ... clear well lit faces", so a bowl of chickpeas got strangers behind it. The kernel takes that out and names people only when the scene is about them. The picture keys are unchanged. Applies from the job after gf-img-20261231-22. New scripts ask for the thing itself.
- `funncut.clean_project()`: the AI wrote "जूलियन किचन" for julie kitchen; now "जूली".

### 2026-12-31 11:45 IST - Claude - Videos with drawn trees and hills instead of pictures were uploaded
- Cause: after 8 h `remote_take_stale()` gave FunnCut and katha jobs to the small server. It has no film engine and asks for its pictures under other names, so katha.py drew its old sets and nine such videos went up (kitchen, health, lifestyle, gaming and others).
- Now `runner.art_job()`: picture videos are made on GitHub only, however long that takes. `katha.build()` stops when under 60% of the pictures are there. `redo.bare()` finds the bad ones by `"film": false`; planned ones are held, uploaded ones (`bare_uploads()`) go private and are planned again after the new render.
- Never let a renderer replace missing pictures with drawings without failing.

### 2026-12-31 11:25 IST - Claude - Julie Bhakti had no upload for a day: held videos no longer block the calendar
- Cause: `redo.py` held 27 old renders (CLEAN raised to 3), but they kept today's hours, so finished ones were planned for 2 January.
- `pulse.next_slot_time()` skips held posts; `redo.pull_up()` moves finished videos (long, Short) of such a channel into the free hours of today and the next days. If you raise CLEAN again, remember that every planned video stops until it is rendered.

### 2026-12-30 16:50 IST — Claude — Global Movie Studio is a review channel now
- Owner's order: no cartoons, own films, film-making explainers or music on Global Movie Studio (slot c0cba58); film + web series reviews only.
- Engine (live-news-v2): `pulse.reviews_only()` (setting `movie_reviews_only`, off = old mix), `review_daily(series=True)` makes one web series review a day, new thumbnail and chapters in `review_ui.py`, `brand.py` dresses the channel. Progress: `gms` in /pulse/api/status.
- Done on YouTube (Studio): 13 cartoons private, logo, banner, description, keywords, country. Eight review thumbnails replaced.
- Blocked / needs user: the channel's token has upload permission only. After "Connect" with every box ticked, `brand.py` makes the playlists and home page by itself.
- Scheduled tasks "AI movie script doctor" and "Weekly film check" are switched off.

### 2026-12-30 (13:40) Film engine: videos that look like film, native 4K
- Owner: "clear 4K picture, full cinematic VFX, SFX, graphics, like a real film". Cause of the soft look: katha.py drew at 1280x720 and everything was stretched later, three encodes in a row.
- New `tools/gfstudio/film.py` renders all FunnCut projects and the bhakti series (katha) on the GitHub worker: AI pictures rebuilt 4x (Real-ESRGAN, `models/sr_x4.onnx`, converted from realesr-general-x4v3), depth from MiDaS (downloaded to GF_MODELS/midas_small.onnx), frames drawn at 3840x2160 / 2160x3840, 24 fps, camera moves with parallax, focus, grade, haze, dust, grain, one encode. Own score and place ambience per mood instead of a devotional bed everywhere. Short is full-frame vertical.
- Used when the machine has 4+ CPUs (`film.wanted`; FILM=0 off, FILM=1 force). Any error, too few pictures or `video:` art -> old katha.py + cine.py renderer. meta.json has `"film": true`; cine.py is skipped then.
- STYLES say people are fully dressed: "natural skin texture" had made shirtless men. Keep the word skin out of prompts (test checks).
- Tested on a GitHub runner: 44 s film + Short in 9-14 min (half of it waiting for free pictures).
- Not converted: phone-screen tech topics (phone_ui), Julie Comedy toon, movie reviews, music beds.

### 2026-12-30 11:55 IST - Claude - Wrong-sounding Hindi voice (owner's report on julie health); phone videos from real sources
- Cause: 14 of 57 FunnCut scripts were Hindi in English letters; Kokoro's Hindi voice reads that as nonsense. Now `funncut.devanagari()` rewrites them, and no script with more than 15% English letters is rendered.
- 6 planned videos were taken off the plan and rendered again. 6 uploaded ones are rendered again too, their old uploads are in series/hide_videos.txt. Julie Comedy's Sherkhan and Bholu videos (auto8f8e7ad0, autoaf1d8f1b) still have the bad voice: the channel must be connected again with all permissions first.
- GLOBAL FUNN: one phone comparison / budget guide / phone safety video every day at 20:00. `funncut.web_facts()` reads today's web pages; without 2 sources the video is skipped. GF_RULES: never claim unboxing or testing. Sources go into the description.

### 2026-12-30 11:35 IST - Claude - GLOBAL FUNN rebranded as tech; 128 old news videos go private
- Owner left the choice to us ("decide what is best for channel growth"). Public view counts on 30 Dec: 128 news videos 588 views together (best 24); the other 172 had 5,359 (best 1,400). So news goes private, tech stays.
- `series/hide_videos.txt` lists them (plus Julie Comedy's two second copies). `pulse.hide_copies()` makes up to 20 an hour, 60 a day private; never deletes. A video the owner makes public again is not touched twice.
- Done in YouTube Studio with his yes: new logo, banner and description on GLOBAL FUNN.
- What gets views there: phone unboxing and comparison, phone safety. Worth more topics of that kind.

### 2026-12-30 10:50 IST - Claude - Full check of the 12 channels; upload limits, thumbnails, duplicates
- YouTube quota (docs, June 2026): uploads have their own bucket (100 a day); everything else shares 10,000 units, a thumbnail try costs 50. The hourly tries on 9 unverified channels used about 10,800 units a day.
- Done: a refused thumbnail makes that channel wait 6 h, a quota refusal makes all thumbnails wait for 13:40 IST. `uploadLimitExceeded` now holds only that channel (3 h); before, one channel's limit stopped all 12. `quotaExceeded` still holds all.
- Done: same title + channel + kind within 30 days is not uploaded again (music excepted). News that waited over 3 h leaves the plan when a new bulletin comes. A reel waiting for Facebook keeps its file. No study music on Global Movie.
- Verified by phone on 30 Dec: GLOBAL FUNN Tech AI, Global Gaming. YouTube then said "too many attempts"; next ones from 31 Dec, two channels per number.
- Open: Julie Comedy has the umbrella cartoon twice (59R8bfR5Rno, 1TIh826k1po and Shorts moUzuloeU0c, 4BfJIRoXIxA); owner decides about making one private.

### 2026-12-29 19:00 IST - Claude - Extra batches moved to the night
- Done: MORE_HOURS default is now 0:00 and 4:00 IST (was 9:00 and 14:00); the 20:00 batch stays. Why: GitHub fires render.yml every 3-10 hours, not every 10 minutes. From 23 to 29 Dec it woke about 1-4 and 6-9 IST nearly every day, so videos are ready before the day's posting times and rarely wait 8 h, after which the small VPS renders them itself.
- Next: on 30 Dec about 10:00 IST check that both batches were rendered on GitHub.

### 2026-12-29 18:25 IST - Claude - Music (BGM) on two of the newer channels, from 5 Jan 2027
- Done: owner chose the recommended way. GLOBAL FUNN Tech AI gets one "focus" and Global Gaming one new "gaming" music video plus its Short a day (`NEW_MUSIC`, `new_channel_music` in runner.py). The four Julie channels and GLOBAL FUNN stay without music. Starts after the YouTube strike ends (4 Jan).
- Settings: `new_music = off` stops it, `new_music_from = YYYY-MM-DD` moves the start.
- bgm.py: "gaming" preset (synth beats, neon grid). "focus" and "gaming" rotate 7 titles/thumbnails (`THEMES`) by date, so daily uploads are not copies.
- Next: on 5 Jan check that both music videos were made and planned; if any channel shows a YouTube warning, set `new_music = off` first.

### 2026-12-29 18:10 IST — Claude — Newer channels: 3 long + 3 Shorts a day
- Owner asked for his 3+3+3 formula. more_for_new_channels() now starts a batch at 9:00 and 14:00 IST (MORE_HOURS), the 20:00 batch is the third. On 29 Dec the third one is the evening batch.
- The third "3" (BGM music videos) is still off on the newer channels: his 24 Dec rule was no BGM on Julie's channels. Asked him; do not switch it on before he answers.
- Disk: below 8 GB free, uploaded videos older than a day are removed (thumbnails that YouTube refused stay for the retry). Below 4 GB the older, wider cleaning runs as before.

### 2026-12-29 18:05 IST — Claude — Newer channels: two videos a day instead of one
- Owner: all newer channels need content. runner.more_for_new_channels(): from MORE_HOUR (9:00 IST) one more FunnCut video + Short per newer channel a day, next to the 20:00 batch. CreatorPulse setting fc_new_second = off stops it. On the day of deploy it runs at once.
- 45 new topics (techai, gaming, kitchen, health, lifestyle, travel); every wiki source was checked to exist.
- GitHub repo global-funn-cloud-autopilot: workflow daily_3plus3_cloud.yml disabled with the owner's go-ahead (it only made test news videos, never uploaded).
- Kept at two a day on purpose: one YouTube strike is active until 4 Jan 2027.

### Template
```
### YYYY-MM-DD HH:MM IST — <tool> — <title>
- Done:
- Branch / PR:
- Next:
- Blocked / needs user:
```

### 2026-12-29 15:20 IST — Claude — First fresh bulletin on Live News; Facebook limit respected
- Verified: superfast bulletin (21 stories, 9.8 min) built in 894 s and uploaded to GLOBAL FUNN Live News at 15:03 (TcgibEP3DoI); its Short follows 40 min later.
- Facebook answered "We limit how often you can post" on 2 Reels. meta.py now pauses that Page for 6 h and then sends one waiting post per 45 min (last 2 days only).
- Needs the owner: phone verification of 9 channels for thumbnails (youtube.com/verify). Old news on GLOBAL FUNN stays public until he asks.

### 2026-12-29 14:50 IST — Claude — News maker skips the live-stream loop while there is no stream key
- maker_v3.py with UPLOAD_ONLY=1 (set by livetv.py when yt_stream_key is empty) builds only the upload bulletin, not the 27-story loop for the 24x7 stream. That loop kept the 1-CPU VPS busy for an hour per round. With a stream key everything is as before.

### 2026-12-29 14:00 IST — Claude — GLOBAL FUNN Live News connected; no stale or repeated bulletins
- Owner approved and the channel is connected in slot gn (13:43 IST). First upload oSJ18f0d91A was the 05:30 bulletin again, because the "last uploaded" memory did not survive a restart.
- livetv.py: a bulletin already uploaded (uploaded_ids.json) or older than the upload pace + 1 h is not uploaded. New bulletins go out as soon as they are built.
- Live News also answers 403 for thumbnails: phone verification needed there too (9 channels in all).

### 2026-12-29 13:45 IST — Claude — Make.com news uploader is off; news maker builds one bulletin per upload
- Make.com scenario 9228717 "GLOBAL FUNN Live News 24x7 Auto-Publisher" (Drive to YouTube, every 30 min) switched to Inactive with the owner's approval. It was the last news route to GLOBAL FUNN.
- livetv.py: without a stream key the maker runs once per upload (news_upload_hours, default 2 h) instead of every 30 min.
- Thumbnails: 8 channels answer 403 (phone not verified): Julie Comedy, GLOBAL FUNN Bhakti, Tech AI, Gaming, kitchen, health, lifestyle, travel. 8 old Global Movie thumbnails were set by the retry.

### 2026-12-29 13:15 IST — Claude — Refused thumbnails retry themselves; no temples outside devotional videos
- The six new channels' first videos have no custom thumbnail. pulse.py now logs YouTube's reason and retries hourly for 14 days (thumb_retry); status "channels" shows no_thumb. A 403 means the owner must verify that channel's phone at youtube.com/verify.
- FunnCut's painted fallback scene showed a temple in the Minecraft video. katha.TEMPLES is off unless the project is devotional.

### 2026-12-29 12:55 IST — Claude — Line-up deployed and checked; six new channels have their first uploads
- Deployed 6682383 (gfstudio restart 11:26 IST). Line-up ran once: 3 non-tech posts (Guam Short, Emu War long + Short) left GLOBAL FUNN's plan, files kept.
- Six new channels had 0 uploads because their first renders were killed on the VPS (out of memory). Rendered on GitHub (3 workers, about 50 min a job), first video of each went out 11:47-12:37 IST; Shorts follow 30 min later.
- Bhajans a26122915/16 rendered at 1080p and are planned for Julie Bhakti Sagar.
- Hostinger CPU limit (40%, since 29 Dec ~00:20): removal requested 12:32 IST. Only one manual removal per 7 days.
- Slot "Global Gaming" is the YouTube channel still titled "crypto india" (@GlobalGamingIndiaOfficial). This is intended.
- Open, needs the user: connect GLOBAL FUNN Live News in Channels; stop or re-point the Make.com Drive to YouTube scenario (global_funn_live_news_*.mp4 still goes to GLOBAL FUNN). Old news videos stay public until he says so.

### 2026-12-29 11:45 IST — Claude — Every planned video on its own channel; heavy renders wait for GitHub
- Done:
  - runner.line_up(): one pass over the plan by how each video was made (topic list, show/bgm slot, review, toonfilm); wrong channel moves, no channel (Ajab Duniya) leaves the plan, file kept.
  - runner.first_videos_now(): a connected channel with no upload yet publishes its first video and Short at once (08:00-23:00).
  - Public /api/status has "channels": connected YouTube channel, uploads per day, scheduled, failed.
  - GitHub starts the render worker only every few hours, so jobs now wait up to 8 h for it instead of overloading the 1-CPU VPS after 90 min. render.yml (main) runs up to 3 workers.
  - Bhajan videos render in 1080p on the VPS (setting song_4k = on brings 4K back). News desk rests while no news channel or live key exists.
  - Cause of the slow VPS: news maker plus finishing passes held the CPU at ~90% for hours; Hostinger then caps it at 40%. The weekly film runs on Kaggle and was not the cause.
- Branch / PR: live-news-v2; render.yml on main.
- Blocked / needs user: connect GLOBAL FUNN Live News in CreatorPulse; Make.com sign-in to stop the Drive uploader.

### 2026-12-29 11:00 IST — Claude — GLOBAL FUNN is tech only; news goes only to the Live News channel
- Done:
  - Cause: livetv.py uploaded a bulletin + Short to slot gf every ~2 h. News now needs a connected token whose channel id is UCmcZKg3Ab7N2yGsshxrqtgQ; otherwise it is not uploaded (pulse.upload refuses it too) and the maker stays off.
  - Planned news posts on other channels move to the news channel, or leave the plan while it is not connected. The "GLOBAL FUNN Live News" slot (gn) is added to the saved channel list.
  - Ajab Duniya videos no longer go to GLOBAL FUNN; they wait until setting ajab_slot names another channel.
  - Out-of-memory crashes: a failed 4K bhajan render retries in 1080p and stops after 3 failures a day; failed autopilot videos (fc:auto) are retried like reviews.
  - Tests: tools/gfstudio/tests/test_news_routing.py.
- Branch / PR: live-news-v2.
- Next: switch off or re-point the Make.com Drive uploader (files global_funn_live_news_*.mp4 still go to GLOBAL FUNN).
- Blocked / needs user: connect GLOBAL FUNN Live News in CreatorPulse (Google sign-in); Make.com sign-in.

### 2026-12-28 22:45 IST — Claude — Weekly film on hold; unfinished film can be joined again
- Done:
  - Owner asked to hold the weekly film so the GPU can make short videos: movie.start() switches it off once; "Weekly movie chalu" on the Settings page starts it again.
  - Digital Chakravyuh (2026w52b): all shots and teasers were made, but no full film reached the server or the channel. The joining step is the likely failure; its log was never saved.
  - Joining now cuts one shot per CPU core, a failed join saves its log, and Settings has a button that joins the film again (CPU only) and plans its upload.
- Branch / PR: live-news-v2.
- Next: owner presses the button; watch the join time and log.
- Blocked / needs user: nothing.

### 2026-12-28 22:30 IST — Claude — "Topic do, video lo": one command makes one 1-3 min video
- Done:
  - New cmdfilm.py: topic from the CreatorPulse Home card -> script by our free AIs -> one Kaggle GPU kernel (movie/kernel.py mode "quick") -> video with voice, captions, music. Uploads only when a channel was picked for that film.
  - kernel.py: Hindi font now comes from this repo first; quick films stop instead of showing empty boxes when it is missing.
  - Tests: tools/gfstudio/tests/test_cmdfilm.py; joining was run locally on stand-in clips. The GPU part has NOT run on Kaggle yet.
- Branch / PR: live-news-v2.
- Next: restart gfstudio when no render is running, make one 30 s test film without upload, check speed and quality. Then try LTX-2.5 as the shot model (gated weights: needs a Hugging Face token).
- Blocked / needs user: VPS restart (Hostinger sign-in). The weekly film plans about 27.5 GPU hours a week, so few hours are left for these films.

### 2026-12-27 23:10 IST — Claude — Global Movie Studio: owner-approved Jan 3 film "Current Raja" fed to the movie engine
- Done:
  - movie.py reads movie/seeds/<week id>.json (this week: 2026w53 = Sunday 3 Jan 2027) and passes its title, cast, story outline and SEO to the screenplay writer; kernel.py skips the casting room when a seed cast is given and keeps the seed's title/SEO lines.
  - Release year now comes from the Sunday date (2027 in teaser/movie tags and SEO examples); channel name "Global Movie Studio" in teaser overlay, descriptions and tags; Tuesday teaser is now a heroine reel (was a second First Look).
  - Doctor note on SEO title now says <release year>.
- Branch / PR: live-news-v2 (this commit).
- Next: gfstudio restart before Mon 28 Dec 02:00 IST so day 1 uses the seed; check that week 2026w53 shows title करंट राजा.
- Blocked / needs user: nothing.

### 2026-12-27 23:10 IST — Claude — News uploads: source names/links and whole-word titles
- Done:
  - CreatorPulse bulletins: the story link now travels newsdesk.py -> maker_v3.py -> livetv.py, and the description lists each story's source (links while they fit YouTube's 5000 bytes, then outlet names). Lead titles cut at a word.
  - Separate repo global-funn-cloud-autopilot (main, 3ba2370): stories need a date within 36h AND a second outlet; whole-word titles; sources in the description; invented expert lines removed; no upload when too little real news.
- Branch / PR: live-news-v2 (this commit).
- Next: restart the gfstudio project when no render is running (a local render in progress is lost on restart), then check that a new bulletin's description has its sources.
- Blocked / needs user: whether the GitHub autopilot and the Make.com Drive uploader should stay on, as the owner chose one system (CreatorPulse) on 23 Dec.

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

## 30 Dec 2026 (evening): all other channels put in order
- `tools/gfstudio/dress.py`: banner, description, keywords and (both Bhakti channels) playlists, once per channel, only when the YouTube id matches. State `dress.json`, public status `dress`.
- Edit permission: all of Nitesh's 10 channels have it now (GLOBAL FUNN, Bhakti and Global Movie Studio were connected again on 30 Dec). Julie Bhakti Sagar (`jb`) and Julie Comedy (`jc`) are on another Google account and still have upload permission only: "Permission dobara dein" on the Channels page, signed in to that account.
- Music on Tech AI and Global Gaming (planned from 5 Jan) is off by default: setting `new_music` = "on" starts it.
- YouTube refused the name "Global Gaming"; the channel is called "Global Gaming India".
- GLOBAL FUNN: 133 old news / off-topic videos become private, 60 a day.

## 30 Dec 2026 (night): clean sound, silent cuts, clear pictures (all channels)
- Owner: a "tan tan" bell in every video, a sound on each picture change and a sunshine haze over the picture. Causes: plucked tanpura/piano/tabla beds, whoosh/boom/riser on cuts, god-rays/haze/light leaks/grain/flash/blurred backgrounds, 1280x720 drawings enlarged.
- Now: `bgm.soft_bed()` (slow swelling voices, nothing struck) under every voice, 26 dB below it; no sound on cuts, titles or cards; `cine.py` only sets loudness and copies the picture; `film.py` keeps everything in focus; katha, toon, songs and music loops are drawn in real 1920x1080; `aiart.clear()` takes haze/ray words out of every picture prompt; mantra videos show temple pictures instead of the bare mandala.
- `redo.py`: planned uploads made before this (no `"clean": 1` in meta.json) are held, rendered again (GitHub first) and get a new time. Public status: `redo`. Movie reviews and news are not touched. Bump `CLEAN` to make the plan again after the next big change.
- Bhajans keep their song (the music is the video); new songs are asked for without bells.

## 30 Dec 2026 (night): sharp pictures
- Looked at two finished videos: haze gone, but pictures still soft. Cause: film prompts never matched the keys of our own picture factory, so GitHub fell back to anonymous Pollinations (about 1015x580, with its mark). FLUX.1-schnell is behind a login now, so the factory itself fell to SDXL-Lightning.
- `images/img_kernel.py`: FLUX.2-klein-4B, then Z-Image-Turbo (both Apache-2.0), one copy per T4, 1568x896. First job is 40 pictures; check its log and `engine` in status `images`.
- `film.art_prompts()` is the only place that names film pictures; `images.job_prompts()` lists them per render job; `/api/remote/claim` hands out a video only when 92% of its pictures are there (`images.ready`), after 48 h with soft ones (`spec.soft`). `GF_SHARP=1` during renders stops anonymous Pollinations.
- `redo.CLEAN = 2`: AI-picture videos made earlier today are made once more. GPU budget `img_week_min` default 1300 min.
- Mantra videos: 4 of 8 picture ideas by seed; deity by the day of the video.
- 31 Dec: FLUX.2 klein ignores negations ("no people" draws people): `positive()` in the kernel drops every "no/without" part; `show.IDOL` describes each deity; mantra videos need clean 3. Kernel sums run in fp32 (fp16 gave a different picture, bf16 took 77-85 s each).
