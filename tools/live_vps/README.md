# GLOBAL FUNN Live News — VPS stack (v2)

Runs on the Hostinger VPS as the Docker Manager project `gfnews`.

- `maker` downloads `maker_v2.py` from this branch at start-up and makes a new bulletin every hour
  (skips market hours 09:00–15:45 IST on weekdays, keeping the last bulletin on air).
  v2 adds topic photos from Wikimedia Commons (free licences, credited, marked "प्रतीकात्मक तस्वीर"),
  slow camera pans, animated lower-thirds, pulsing LIVE badge, ticker and a soft news bed.
- `streamer` loops `/data/current.mp4` to YouTube Live with `-c copy` (no re-encode, low CPU).
  It waits until `YT_STREAM_KEY` is set in the project's environment in hPanel.
- `/data/status.json` describes the bulletin on air (for CreatorPulse OS).

Encode settings must stay identical between bulletins (720p30 H.264 1500k GOP 60, AAC 128k 44.1k stereo)
because the streamer copies streams.
