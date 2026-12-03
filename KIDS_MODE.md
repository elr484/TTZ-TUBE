# TTZ-TUBE Kids Mode (ttz41)

Kids Mode is switched on/off from **TTZ Mobile** (TV tab, "TTZ-TUBE Watch Log & Kids Filter" card).
When it is **OFF nothing is filtered**; the PC keeps classifying what's watched in the background so the lists are ready.

## Where things live
- Lists and Eric's decisions: `ttz_kids_lists.json` on the PC (next to `ttz_kids_filter.json`, not committed).
- Classifier: `antigravity-mobile/server/ttz_kids_classifier.py`; API in `app.py` (`/api/tv/ttztube/kids/*`).
- The TV gets the lists through the TizenBrew relay (`/ttz/filter`, `/ttz/telemetry`) every ~12 s and re-checks expiry on every play and feed render.

## Free signals used
1. YouTube's own flags: age-restricted / `isFamilySafe` (keyless InnerTube lookup from the PC), and `madeForKids` + `ytAgeRestricted`
   from the YouTube Data API **only if** a key is configured on the PC (env `YOUTUBE_API_KEY` or `server/ttz_youtube_api_key.txt`; 1 quota unit per 50 videos).
2. Title, tags, description and category word rules.
3. Eric's manual decisions.
Results are cached; background lookups are capped at 150 per 10 minutes.

## Rule order for one video (first match wins)
1. Eric's decision on the **video**.
2. Eric's decision on the **channel**.
3. Eric's **topic** decisions (word, category, or rule group): a blocked topic blocks; approved topics switch the matching word rules off.
4. YouTube age-restricted, or a **hard** word (sexual, strong swearing, gore) -> blocked.
5. YouTube "made for kids" -> safe.
6. A **soft** word (violence, horror, creepy-kids, drugs, gambling, Eric's custom blocked words) -> blocked.
7. Category approved by Eric -> safe.
8. Channel on the auto **Blocked** list -> blocked; on the auto **Safe** list -> safe.
9. News & Politics -> blocked; anything else with no red flags -> safe.
10. Not checked yet -> **unknown** (see policy).

## Channel auto lists
- Any hard-blocked video -> channel Blocked.
- Any made-for-kids video -> channel Safe.
- 3+ safe videos and no more than 25% flagged -> channel Safe.
- 3+ flagged videos and more flagged than safe -> channel Blocked.
- Otherwise "Learning".
Eric's decisions are stored separately (`source: "Eric"`, timestamp, optional `expires_at`) and are never overwritten by the classifier.

## Timed approvals
Approve a channel, video or topic for 1 h, 3 h, 24 h, 7 days, Always, or custom hours. When time runs out the item goes back
to its automatic verdict (the TV checks `expires_at` against the PC clock on every play/feed render; the PC sweeps expired entries every minute).
TTZ Mobile shows the time left with Extend and Revoke buttons, and each block event has "Allow this video for 3h".

## Unknown videos (policy, set in TTZ Mobile)
- `check` (default): tiles still show; on play the TV shows "Checking this video for Kids Mode..." and asks the PC (about 0.5 s).
  If the PC can't answer within 7 s the video is blocked.
- `block`: also hides not-yet-checked tiles in feeds and search.
- `allow`: unknown videos play.

## What the TV shows
- Blocked video: "This video isn't available in Kids Mode" / "It looks like it has <scary stuff | violence | grown-up language ...>.
  Ask a grown-up if you think this is a mistake." with Try: suggestions and **Go Back** / **Home** buttons (Back key = Go Back).
- Blocked search: "That search isn't available in Kids Mode" / "Try one of these instead - we searched "<suggestion>" for you." + suggestion chips, **OK**.
Blocks are logged to the watch history (`kind: blocked` / blocked searches) and shown in TTZ Mobile.
