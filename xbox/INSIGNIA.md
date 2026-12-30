# Insignia on the original Xbox

## Play → Xbox

Supported covers show an Insignia badge automatically. Highlight a game to see its
online count beside the title on the wall or in the details on Filmstrip and List.
An absent count means no current figure is available. Support remains visible offline.

Select **Insignia** in the Xbox or All games side menu to show supported titles.
Select it again to clear the filter. For games with matchmaking, choose
**Filter → Insignia → Matchmaking**. Combine this with Genre or another field.

Play uses the title ID from each installed `default.xbe` certificate. It fills missing
IDs during indexing. Existing libraries can show the previous view until the background
refresh finishes. A renamed folder is fine. A launcher with a different ID,
a missing certificate or a game absent from the bundled list can go unmatched.
Rescan after replacing a game or updating the bundled catalog. A match means the
service lists the title. It cannot verify console registration, a particular disc
revision, installed updates or whether a game has a joinable lobby.

## See who is playing

After focus settles for 300 ms, Play checks the selected title through the
[Insignia v2 API](https://insignia.live/api/v2/titles/4D530064). Online users can
be outside matchmaking. The session figure counts matches. **Collections → Insignia activity**
lists games with active users from the [title list](https://insignia.live/api/v2/titles?sort=active_user_count).
Choose an installed title and confirm the local path to launch. Join inside the game.
Neither endpoint provides the previous homepage event calendar.

Play and MCP share one-minute caches. Detail requests send a hexadecimal title ID.
No credentials, library paths or save data are sent. An unavailable response leaves
the badge and offline filters usable. Play fills missing posters on the loaded page
in the background, prioritizing the selected game. It tries the front cover and
then the icon from Insignia's CDN, with a 2 MiB limit per file. The profile cache
leaves the game folder, existing posters and custom covers alone.

## Ask through MCP

Use the existing `games` tool. Each line is a separate arguments object.

```json
{"action":"filter_values","field":"insignia"}
```
```json
{"action":"search","filters":{"insignia":["Supported"]}}
```
```json
{"action":"show_results","filters":{"insignia":["Matchmaking"]}}
```

Search leaves the TV alone. The last call displays the matching wall.
Supported rows include `insignia.hex_id` and `insignia.active_user_count`.
Pass a returned `game_id` to `details` for `insignia.online_count` and
`insignia.match_sessions_count`. A null count means unavailable.

## Refresh and verify the catalog

The December 30, 2026 snapshot of [Insignia’s supported games](https://insignia.live/games)
has 216 distinct title IDs, 143 marked for matchmaking. Run
`python xbox/tools/update_insignia.py` on a development host and review the generated
diff before building. The importer skips both dashboards, checks for duplicate
IDs and fetches each game's features. Allow several minutes for rate limiting.
No Python runs on the console.

The [Insignia Info script by Rocky5](https://github.com/Rocky5/XBMC4Gamers/blob/f99d9de56e861adc1c1eaec77f4bbb076b110e95/Mod%20Files/system/scripts/XBMC4Gamers%20Extras/Insignia%20Info/resources/lib/default.py)
inspired the activity view. [Team Xodi's InsigniaJob.cpp](https://github.com/antonic901/xbmc4xbox-redux/blob/d130de383fc25ff7a1c4b4cc7e8a3a731e524d1e/xbmc/insignia/InsigniaJob.cpp)
identified the v2 list and detail endpoints.

Run the host test in `xodk/application/addons/tests/InsigniaTest.cpp` with an optional
saved v2 titles JSON response as its argument. For hardware acceptance, compare MCP and wall counts
after a scan with Halo 2 (both filters), Phantasy Star Online Episode I & II (support
only) and an unlisted title. Repeat offline after reboot. Check an active installed
title, cancel the launch picker once and then verify a confirmed launch reaches the
selected game. Record console RAM, XBE hash, observed IDs and the time of the live check.

## xemu verification, December 30, 2026

The 128 MiB guest ran XODK XBE SHA-256
`d77ec54153d0e4500249f646bd7bb18a935ab8c84b8299406194e0f2a87c64bf`
with 18 metadata fixtures. MCP found 12 supported titles and nine with matchmaking.
Around 18:47, Play showed Halo 2 changing from eight to seven online with one
session. MCP details and a direct API check agreed after refresh. The missing
Halo 2 poster reappeared after reopening Play. The profile JPEG matched the CDN
file byte for byte and Amped 2 retained its original poster.

Several boots gave null counts. A diagnostic build reported XODK's known
[TLS initialization failure](XODK-UPSTREAM-CANDIDATES.md). A fresh boot worked
with certificate checks enabled. Physical hardware and game launch remain untested.
