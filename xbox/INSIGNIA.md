# Insignia on the original Xbox

## Find supported games offline

Open a Games collection under **Play**, choose **Update library** and let the scan finish.
In the Games filter choose **Game features → Insignia** for all listed titles or
**Insignia matchmaking** for the narrower multiplayer selection. Combine one of these
with another field such as Genre. Choices in the same field are alternatives.

The scan reads the title ID from each installed `default.xbe` certificate and stores it
in the profile database. A renamed folder is fine. A launcher with a different ID,
a missing certificate or a game absent from the bundled list can go unmatched.
Rescan after replacing a game or updating the bundled catalog. A match means the
service lists the title. It cannot verify console registration, a particular disc
revision, installed updates or whether a game has a joinable lobby.

## See who is playing

Open **Xbox add-ons → Insignia** to fetch the [public Insignia homepage](https://insignia.live/).
Reopen to refresh. Online includes people signed in outside a match. Public session
figures count players. Upcoming events use UTC. Choose a matching installed title,
then confirm the local launch path. This starts the game. Joining a match happens
inside the game. No Insignia credentials are required to browse the list.

The live display reads public HTML on demand. Site changes, TLS failures or an
oversized response can interrupt it. The catalog filters work without network access.
The app never takes an executable path from the website.

## Ask through MCP

Use the existing `games` tool. Each line is a separate arguments object.

```json
{"action":"filter_values","field":"feature","query":"Insignia"}
```
```json
{"action":"search","filters":{"feature":["Insignia"]}}
```
```json
{"action":"show_results","filters":{"feature":["Insignia matchmaking"]}}
```

Search leaves the TV alone. The last call displays the matching wall.
MCP filters reflect support, independent of the live activity list.

## Refresh and verify the catalog

The December 30, 2026 snapshot of [Insignia’s supported games](https://insignia.live/games)
has 216 distinct title IDs, 143 marked for matchmaking. Run
`python xbox/tools/update_insignia.py` on a development host and review the generated
diff before building. The importer checks the advertised total, unique IDs and the
matchmaking field before writing. No Python runs on the console.

The [Insignia Info script by Rocky5](https://github.com/Rocky5/XBMC4Gamers/blob/f99d9de56e861adc1c1eaec77f4bbb076b110e95/Mod%20Files/system/scripts/XBMC4Gamers%20Extras/Insignia%20Info/resources/lib/default.py)
inspired the player and event view. This native implementation reads Insignia directly.

Run the host test in `xodk/application/addons/tests/InsigniaTest.cpp` with an optional
saved homepage as its argument. For hardware acceptance, compare MCP and wall counts
after a scan with Halo 2 (both filters), Phantasy Star Online Episode I & II (support
only) and an unlisted title. Repeat offline after reboot. Check an active installed
title, cancel the launch picker once and then verify a confirmed launch reaches the
selected game. Record console RAM, XBE hash, observed IDs and the time of the live check.
