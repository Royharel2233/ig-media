# ig-media: automated Instagram pipeline

This repo is public. It holds the input texts, the jobs Claude writes, the rendered media
(Instagram fetches media from raw.githubusercontent.com) and the GitHub Actions that publish.

## Who does what
| Step | Who | Where |
|---|---|---|
| Put the digest text | Roy | `inbox/<page>/<YYYY-MM-DD_HHMM>/news.txt` |
| Verify, choose stories, write slides and captions | Claude (scheduled run) | `jobs/<page>/<slot>/queries.json`, then `job.json` |
| Contact sheets of the candidate photos | Action `photos` | `jobs/<page>/<slot>/candidates/` |
| Download photos, render, publish posts and stories | Action `publish` | `media/<page>/<slot>/`, `jobs/<page>/<slot>/result.json` |

Pages are defined in `pages.json`. Only pages with `"enabled": true` are processed. Each page has a `mode`:
| mode | Page | Who makes the content | When |
|---|---|---|---|
| `news_carousels` | globalnews | Claude, from the digest in the inbox (this file) | scheduled Claude runs |
| `paper_daily` | 1paper | Claude picks the paper and writes it with the `one-paper-carousel` skill (see below) | separate scheduled Claude run at 07:15, posted at 08:00 Israel |
| `reels_daily` | howitworks | Roy, ready-made video + caption | Action `reels-daily`, 18:00 Israel. Claude does nothing for this page. |

## News run (13:00 and 19:00 Asia/Jerusalem): pages with mode `news_carousels` only
Changed 2026-12-07 after an audit of the last 50 posts: median reach 8 accounts per post (2% of 397 followers),
3 likes, 0 shares and 1 save in total. Posting 6-11 near-identical carousels a day taught Instagram that nobody
engages. The page now publishes **one post per run, two a day**, and tests Reels against carousels.

The slot is the run time rounded to the hour: `YYYY-MM-DD_1300` or `YYYY-MM-DD_1900` (Israel date).
- `_1300` reads the inbox of `_0800` and `_1300` of the same day and publishes **one Reel** (`"type": "reel"`).
- `_1900` reads the inbox of `_1900` (plus still-fresh unused stories from today's earlier slots) and publishes **one carousel** (`"type": "single"`).
- No summary carousel, no second single. Everything else in the digest is left out (list it as "not used" in the report).

For each enabled page with mode `news_carousels`:
1. `git pull`. Read every `.txt` in the inbox folders above. Never invent content.
   **Empty inbox fallback (Roy, 2026-12-13):** if there is no text for the slot, do not skip. Find the story yourself with WebSearch: news from the last 24 hours only, in the page's topics (tech, AI, economy, things that hit the reader's wallet or daily life), at least two independent reliable sources per fact, same rules as below (no sports, no tragedies, no politicians, nothing already in history). If nothing passes verification, skip and say so. The report must state on its first line that the inbox was empty and the story was chosen by Claude, and notify Roy that the digest feed (`RUN###` commits) did not arrive.
2. Read `history/<page>.md` (stories already published). Skip anything already covered.
3. **Pick the one story** most likely to be sent to a friend: Instagram ranks on sends per reach. Prefer a direct effect on the reader's wallet or daily life, one big simple number, a real surprise, tech/AI/economy. Never sports or tragedies. Avoid politicians so the post stays boostable.
4. Follow the `hebrew-news-carousel` skill for verification and writing: verify every fact with web search, drop what is unverified or old news presented as new. Covers: hook of at most 8 words, a number or a question. Last slide: CTA + source line. No em dashes. Write "דולר", not $. Every caption ends with the follow line "עקבו אחרי @globalnews.il לחדשות מהעולם כל יום", placed after the source line and before the hashtags.
   **Hook for both runs (added 2026-12-08):** pick the cover hook of the Reel *and* of the 19:00 carousel from one of the 26 formulas in the `ig-reel` skill's `hooks.json`, and name the formula id in the report. Load the `ig-reel` skill at 19:00 too, for the formulas only (the carousel keeps the `hebrew-news-carousel` layout).
   **Swipe file (added 2026-12-08):** before step 3, read `history/globalnews-swipe.md` if it exists (the output of the `ig-viral` skill, refreshed about monthly in a live session with Roy, because it needs his logged-in browser). Prefer the formulas it lists as over-indexing, and say in the report which one you used. If the file is missing or older than 45 days, say so in one line of the report. Never run `ig-viral` from a scheduled run: there is no browser here.
   **Virality rules (experiment from 2026-12-08, adapted from Ootto's `virality` skill; their evidence is one English AI account, medians over 2 months, no control. Re-check in the Sunday audit after 2 weeks):**
   - The cover hook talks to the reader ("אתם", "שלכם", "הכסף שלכם") rather than about the company, when the story allows it truthfully.
   - Use a curiosity or contrarian word in the hook when it is true ("לא הגיוני", "אל ... עד ש", "רוב האנשים לא יודעים"). Never overstate the slides.
   - The first line of the caption already asks for a comment (a short question), not only the end.
   - No abstract photos: no robots, code screens, tunnels, gradients, generic "AI" art. The cover shows something the reader recognizes at once: a real product, place, logo or object from the story.
   - Rotate the angle and never use the same one twice in a row (record it in the history line as `angle:`): result first, contrarian, pain first, something breaks, self-proving.
5. **For the Reel (13:00)** also follow the `ig-reel` skill's rules for the slides (the slides are the on-screen text of a silent video):
   - Pick the hook from one of the 26 formulas in the skill's `hooks.json` and name the formula id in the report. The cover head is the on-screen hook: 6 words or fewer, a number in it when there is one.
   - 4-6 slides. One fact per slide, head of a few words, at most 2 short sub lines (each slide shows for 2.5-4 s).
   - Last slide: deliver what the hook promised, one single ask, and echo one word of the hook so the replay loops.
   - `hookscore.py` and `beats.py` only understand English; do not run them on Hebrew. Do not run `ig-human` on Hebrew either (it deletes the direction marks Hebrew text needs).
   - The engine renders `reel_9x16` frames inside the Reels safe zone (still frames, used as the cover and for checking) and builds a ~18-24 s MP4, silent audio. Since 2026-12-08 the video moves from frame 0: the cover photo starts zoomed in and pulls back fast, the heading lands word by word (done by ~1.5 s on a 6-word cover), then the sub lines; the other slides push in slowly and build their heading word by word, 0.3 s crossfades. Keep cover heads at 6 words or fewer so the hook lands before 2 s. The Action renders and publishes in one go, so check the frames in `media/<page>/<slot>/<post>/reel_9x16/` once the render commit lands and report anything broken.
6. Write `jobs/<page>/<slot>/queries.json` (schema below), commit, push. Wait for `candidates.json` (poll `git pull` every 30 s, up to 10 min; if it never arrives, check the `photos` Action run and report).
7. Open every `candidates/sheet_<post>.jpg` and choose photos by the skill's photo rules (no wrong brands, no identifiable random faces, no wrong country, no dark covers, no photo reused in the same slot). The id is printed under each thumbnail. The subject of a cover photo must sit in the upper half of the frame.
8. Write `jobs/<page>/<slot>/job.json`, append the published headline to `history/<page>.md`, commit, push.
9. Wait for `result.json` with `"complete": true` (poll every 60 s, up to 30 min). Report to Roy: what was published (permalink), the hook formula, what was not used and why, sources, and any errors.
10. **Sundays at 19:00**, after publishing: follow the `ig-audit` skill on `history/globalnews-stats.md` and `history/1paper-stats.md` (refreshed daily by the `insights` Action). Compare Reels vs carousels on reach, shares per 1k reach and saves per 1k reach, rank by outlier multiple over the page median, and say plainly when the sample is too small. Boosted posts (listed in `ops/boosted.txt`) are left out of the comparison.

Roy authorized automatic publishing without per-post approval for these scheduled runs (2026-10-22). Publishing rules from the skill still apply: only verified stories.

## 1paper daily run (07:15 Asia/Jerusalem, posted at 08:00): mode `paper_daily`
The scheduled task for this run has been switched off since 2026-11-15; nothing posts until Roy turns it back on.
No inbox: Claude chooses the paper.
1. `git pull`. Read `history/1paper.md` and never repeat a paper.
2. Choose the paper with step 0 of the `one-paper-carousel` skill ("Choose the paper"): candidates from the last 7 days that people are already sharing (Reddit, Hacker News, Hugging Face trending, big general outlets), virality scorecard with a 12/18 gate, and a pillar balance. Never pick a paper by Anthropic or OpenAI without stating the conflict of interest in the report.
3. Follow the `one-paper-carousel` skill exactly (read the primary source, fact list, true hook, `check.py` must print ALL CHECKS PASSED, `render.py` must report `Overflow: none`, look at the contact sheet). Its rule about asking before publishing is replaced here: Roy authorized automatic daily publishing (2026-10-22).
4. Convert the Instagram PNGs (`out/en/ig/<id>/`) to JPEG quality 92 and commit them to `media/1paper/<YYYY-MM-DD>/<id>/01.jpg ... 08.jpg`.
5. Write `jobs/1paper/<YYYY-MM-DD>/job.json` and push it together with the media and the new line in `history/1paper.md`:
```json
{"page": "1paper", "slot": "2026-10-23", "stories": false, "publish_after": "2026-10-23T08:00:00+03:00",
 "posts": [{"name": "18-ai-example", "type": "single", "caption": "...",
            "images": ["media/1paper/2026-10-23/18-ai-example/01.jpg", "..."]}]}
```
`publish_after` is 08:00 Israel time today with the correct UTC offset (+03:00 in summer time, +02:00 in winter). The `publish` Action renders nothing for pre-rendered posts and waits until that time. If preparation runs past 08:00, set `publish_after` to now.
6. Wait for `result.json` `"complete": true` (poll every 60 s, up to 90 min), then report: the paper, why it was picked, the hook, the permalink, and sources.

## queries.json (candidate photos)
Pexels no longer issues API keys, so Claude finds candidates itself: run WebSearch with
`allowed_domains: ["pexels.com"]` and a concrete English query (e.g. "courtroom gavel photo").
Photo pages look like `https://www.pexels.com/photo/black-wooden-gavel-5668484/`; the number at the end is the id.
Search pages returned in those results (`https://www.pexels.com/search/gavel/`) may then be read with WebFetch for more ids.
Collect 8-15 ids per post (2-4 queries), then write:
```json
{"posts": {"single1_meta": [5668484, 34817075, 37732186], "summary": [10628030, 7567223]}}
```
Post names: `reel_<slug>` (13:00) or `single1_<slug>` (19:00).

## job.json
```json
{
  "page": "globalnews",
  "slot": "2026-10-23_0800",
  "stories": true,
  "posts": [
    {"name": "single1_meta", "type": "single", "caption": "...",
     "slides": [
       {"kind": "cover", "photo": 5668882, "kicker": "Meta · בית משפט", "head": "...", "sub": ["..."]},
       {"photo": 5668484, "head": "...", "sub": ["...", "..."]},
       {"kind": "cta", "photo": 5668882, "blur": 14, "head": "...", "sub": ["כתבו בתגובות."], "source": "מקורות: ..."}
     ]}
  ]
}
```
- `photo` is a Pexels id that appears in `candidates.json` (its thumbnail was on a contact sheet). The CTA slide reuses the cover photo with `blur: 14`.
- `"type"`: `"reel"` (rendered to an MP4 Reel, shared to the feed, cover = first slide), `"single"` (carousel) or `"summary"` (no longer used for globalnews).
- 2-10 slides per post (4-6 for a reel). Caption under 2,200 characters, at most 5 hashtags.
- Stories (automatic): the first slide of every reel or single, and every summary slide except the last (CTA).
- Feed posts are published in the order of `posts`, then the stories.
- Threads (globalnews only, `pages.json` > `threads`): every feed post is cross-posted to Threads as the same slides plus a text of at most 500 characters (emojis count as several). Write `"threads_text"` for each post: the hook, the 1-3 key facts and the source line, no hashtags, same verification rules as the caption. For the summary, list only as many stories as fit and end with "(ההמשך בתמונות)". Without `threads_text` the caption is trimmed automatically by whole lines. Result keys: `threads:<post>`.

## Secrets (repo Settings > Secrets and variables > Actions)
`IG_TOKEN_GLOBALNEWS`, `IG_TOKEN_1PAPER`, `IG_TOKEN_HOWITWORKS`, `THREADS_TOKEN_GLOBALNEWS` (created by the `threads-connect` Action; refreshed with the Instagram tokens), and optionally `GH_SECRETS_PAT` (fine-grained, Secrets read/write on this repo only) for the bi-weekly token refresh.
