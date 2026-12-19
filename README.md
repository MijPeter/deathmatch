# Deathmatch server

An ET: Legacy deathmatch server: everybody is an enemy, Omni-bot bots fill the server up, and
players spawn in hand-drawn spawn squares. Maps can be played as smaller variants with their own
mapscripts (barriers), e.g. `etl_adlernest_first_stage`.

There are two deathmatch servers, on ports 27960 and 27962. They're the same apart from their
homepath, see [Second deathmatch server](#second-deathmatch-server).

## Files

| Path | What it is |
|---|---|
| `compose.yaml` | The server containers (`oksii/etlegacy` image). Mounts the folders below. |
| `maps/` | Map pk3s. |
| `qagame/qagame.mp.x86_64.so` | Custom qagame, see [Building qagame](#building-qagame). |
| `homepath/legacy/maps/<variant>.variant` | Map variant definitions, see [Map variants](#map-variants). |
| `homepath/legacy/deathmatch/<map>.txt` | Spawn squares, one file per BSP, shared by its variants. The server writes these when you draw squares in game. |
| `homepath2/` | The second server's homepath. It exists only on the server and is never uploaded. |
| `omni-nav/` | Omni-bot waypoints for maps the image has none for. Each file is mounted in `compose.yaml`. |
| `practice/` | A second, independent server. See [Practice server](#practice-server). |
| `straferun/` | The straferun (strafe jump training) server. See [Straferun server](#straferun-server). |
| `../legacy-configs/configs/deathmatch.config` | The server config: cvars, Lua modules, map vote settings, `g_excludedMaps`. |
| `../legacy-configs/mapscripts/<map or variant>.script` | Mapscripts. Variants and barriers live here. |
| `../legacy-configs/luascripts/deathmatch_*.lua` | Lua modules: bots and map vote rules, spawns, and the in-game dev tools. |

## Deploying

| Command | What it does |
|---|---|
| `./deploy.sh etserver` | Uploads this folder (without `maps/` and `practice/`) and restarts both deathmatch servers. |
| `./deploy.sh configs` | Uploads `../legacy-configs/` (configs, mapscripts, Lua) and restarts both deathmatch servers. |
| `./deploy.sh practice` | Uploads `practice/` (without its `homepath/`) and restarts the practice server. |
| `./deploy.sh straferun` | Uploads `straferun/` (without `homepath/` and `www/`), pulls the latest straferun image and restarts the straferun server. |
| `./deploy.sh runs` | Uploads only the straferun server's runs and mapscripts (`straferun/timeruns/`, `straferun/mapscripts/`) and restarts its game server, without pulling. |
| `./deploy.sh maps` | Uploads `maps/` and restarts all servers. |
| `./fetch_zones.sh` | Downloads the spawn squares (`homepath/legacy/deathmatch/`) from the server. |

| `./aimtest_report.py` | Reads the aim test database from the server and opens `aimtest-report.html`, see [Aim test report](#aim-test-report). |

Squares drawn in game are saved on the server only, so run `./fetch_zones.sh` before committing
them, and before `./deploy.sh etserver`, which would otherwise overwrite them with your local copy.

The custom qagame (`qagame/qagame.mp.x86_64.so`, built from the `deatchmatch` branch of etlegacy)
adds the commands below. All of it is server side, so players use the stock ET: Legacy client.

## Building qagame

From the root of the etlegacy checkout, this builds a Linux qagame that works on the
`oksii/etlegacy` image:

```sh
docker run --rm --platform linux/amd64 \
  -v "$PWD":/code -w /code \
  etlegacy/lnx-build:latest \
  bash -c "./easybuild.sh build -64 -mod --build=/code/build-linux"
```

It builds into `build-linux/`, because `build/` may hold a CMake cache from a local (e.g. macOS)
build, which CMake refuses to reuse inside the container.

Then copy `build-linux/legacy/qagame.mp.x86_64.so` to `etserver/qagame/qagame.mp.x86_64.so`.
`compose.yaml` mounts it into the container, and `./deploy.sh etserver` uploads it and restarts the
server.

Players call votes with `\callvote <vote> <args>`. Referees run the same votes right away with
`\ref <vote> <args>`, and they can also run votes that the `vote_allow_*` cvars have turned off.
Typing a vote without arguments, or with `?`, prints its usage and current setting.

## Map variants

A map variant is a regular map (the same BSP) with a mapscript of its own, so one map can have
several layouts, e.g. `etl_adlernest_first_stage` and `etl_adlernest_second_stage`.

- Define a variant with `maps/<variant>.variant` in the homepath. The file holds just the name of
  the regular map, e.g. `homepath/legacy/maps/etl_adlernest_first_stage.variant` contains
  `etl_adlernest`.
- The variant's mapscript is `mapscripts/<variant>.script` (`g_mapScriptDirectory`), or else
  `maps/<variant>.script`. If neither exists, the regular map's script is used.
- The Omni-bot waypoints of the regular map are shared by all of its variants.

### Commands

| Command | Who | What it does |
|---|---|---|
| `mapvariant <variant>` | server console / rcon | Loads the regular map with the variant's mapscript. Prints `Can't find map variant` if the `.variant` file or its BSP is missing. |
| `\callvote mapvariant <variant>` | players (needs `vote_allow_map 1`) | Vote to load a variant. The variant is checked before the vote starts. When the vote passes, the match is reset, the variant loads and `nextmap` is kept. |
| `\ref mapvariant <variant>` | referees | Same as the vote, but runs right away. Works even with `vote_allow_map 0`. |

- A `map_restart` keeps the current variant. Loading a map in any other way (`map`, `\callvote map`,
  `nextmap`) loads the regular map.
- The end-of-map map vote lists the variants next to the regular maps. Only the map or variant
  that was just played is held back from the next vote, not its other variants.
- If a variant's regular map is missing, the variant is skipped and a message is printed in the
  server log.

### Cvars

| Cvar | Description |
|---|---|
| `g_mapVariant` | Read only. The variant being played, empty for the regular map. Lua scripts can read it. |
| `g_mapVariantNext` | Read only. Used internally to pass the variant on to the next map load. |

The server log gets a `mapvariant: <variant>` line after the `map:` line when a variant loads.

## Bots vote

| Command | Who | What it does |
|---|---|---|
| `\callvote bots <0\|1>` | players (needs `vote_allow_bots 1`) | Vote to turn the bots on or off. Sets `g_bots`. |
| `\ref bots <0\|1>` | referees | Same, but runs right away. |

| Cvar | Default | Description |
|---|---|---|
| `g_bots` | `1` | Bots on (1) or off (0). The game doesn't act on it by itself: whatever manages the bots (e.g. a Lua module) has to read it. |
| `vote_allow_bots` | `1` | Allows players to vote on `bots`. |

## Start match vote

| Command | Who | What it does |
|---|---|---|
| `\callvote startmatch` | players (needs `vote_allow_startmatch 1`) | Vote to set everybody ready and start the match. |
| `\ref startmatch` | referees | Same, but runs right away. |

| Cvar | Default | Description |
|---|---|---|
| `vote_allow_startmatch` | `1` | Allows players to vote on `startmatch`. Before this, the vote couldn't be turned off. |

## Removed votes and commands

These have no meaning when everybody is an enemy, so they were removed:

- Votes `shuffleteams`, `shuffleteams_norestart`, `friendlyfire`, `surrender`. Their buttons are
  hidden from players' in-game vote menu. Referees still see them, because the stock client shows
  referees every button, but clicking one does nothing.
- Player command `readyteam`.
- Cvar `g_syringeHealing`.

`\callvote kick` can now target any player. Before, players could only vote to kick
teammates or spectators. The kick vote counts the votes of everybody on the server, not just one team.

## Map vote and bots

`luascripts/deathmatch_bots.lua` has a `MAP_RULES` table, keyed by map or variant name in lower
case. It decides:

- `players = { min, max }`: how many humans must be connected (spectators count) for the map to be
  offered in the end-of-map vote. `-1` means no limit. The script writes these limits to
  `mapvoteplayerscount.cfg`, which the mod reads when a map loads, so a change applies from the
  map after next.
- `bots = { [humans] = bots }`: how many bots to keep while that many humans are on a team. A count
  that isn't listed uses the nearest lower entry.

Current rules:

| Maps | Offered | Bots |
|---|---|---|
| Stage variants (`etl_adlernest_first_stage`, `etl_adlernest_second_stage`, `operation_first_stage`, `supply_last_stage`, `missile_first_stage`) | always | `STAGE_BOTS`: 8 minus 2 per human |
| Small maps (`mp_sillyctf`, `te_valhalla`) | always, but excluded (see below) | `SMALL_BOTS`: 5 minus 1 per human |
| Full maps (`etl_adlernest`, `et_operation_b8`, ...) | from 10 players (`FULL_MAP`) | `DEFAULT_BOTS` |

Maps in `g_excludedMaps` (`deathmatch.config`) never show up in the vote, whatever `MAP_RULES`
says. That keeps out maps without spawn squares or waypoints yet (e.g. `supply`, `radar`). The list
matches the name in the vote, so excluding a map doesn't exclude its variants.

Players can turn the bots off with `\callvote bots 0`. They stay off while anyone is playing and
come back once nobody is on a team. At intermission the map vote ends as soon as every human has
voted.

When no human is connected at all (spectators and players still loading count as connected), the
server drops all its bots and stays empty until someone joins. Then the bots are added again, one
per second. Being empty is what lets the image's autorestart daemon restart the server, see
[Automatic restarts](#automatic-restarts). In the server browser, an empty server shows 0 players
instead of its bots.

Bots play any class but covert ops: the qagame swaps a covert ops pick for one of the other four
classes, at random. The `team_max*` class limits in `deathmatch.config` (soldiers only) apply to
humans, not to bots.

## Dev tools: spawn squares and barriers

`luascripts/deathmatch_squares.lua` adds console commands for drawing spawn squares and barriers
in game. It's loaded through `lua_modules` in `deathmatch.config`, and anyone on the server can use
it, so take it out once the maps are done. `/phelp` lists the commands in game.

### Spawn squares

Humans respawn at a random spot in one of the map's squares, and bots spawn in squares too
(see `deathmatch_spawns.lua`). Squares are saved to `homepath/legacy/deathmatch/<map>.txt`, one
per line: `x1 y1 x2 y2 z [variant ...]`. A regular map uses every square in its file. A variant
uses only the squares tagged with its name.

| Command | What it does |
|---|---|
| `/phelp` | Lists the commands and shows which map or variant is being played. |
| `/pshow` | Turns the outlines on or off for you (off at first). Green: the square you're in. Red: other squares. Yellow: the one being drawn. Blue: squares this variant doesn't use. |
| `/ppos` | Prints your position. |
| `/pcorner [variant] [label]` | Stand in one corner and use it, then walk to the opposite corner and use it again to add the square. With a variant name, the square is tagged with it. |
| `/pcancel` | Forgets the first corner. |
| `/pinfo` | Shows the square you're in, or the nearest one. |
| `/ptest` | Teleports you to a random spot in that square. |
| `/ptag <variant> [...]` | Tags the square you're in with variants. |
| `/puntag <variant> [...]` | Removes those tags. |
| `/pdel` | Deletes the square you're in. |
| `/preload` | Re-reads the file after you've edited it by hand. |

### Barriers

Barriers are invisible walls (`func_fakebrush`) in a variant's mapscript. They aren't saved by the
server: each one is printed as a `create` block to paste into the mapscript.

| Command | What it does |
|---|---|
| `/bcorner [height] [solid]` | Stand in one corner, then in the opposite one. The barrier spans between the two spots, from the lower floor up to `height` (default 256) above the higher one. It blocks players only, or shots too with `solid`. |
| `/bcancel` | Forgets the first corner. |
| `/btest` | Turns the barriers made this level on or off, to try them. |
| `/bundo` | Drops the last barrier made this level. |
| `/blist` | Prints the barriers made this level again. |

Outlines (with `/pshow`): magenta for barriers already in the mapscript, cyan for ones made this
level.

Copy the `create` blocks from the server console or `etconsole.log`, since the client console shows
`'` instead of `"`. Paste them into `game_manager` → `spawn` in
`../legacy-configs/mapscripts/<variant>.script`, under the barriers comment. The origin's z is the
floor height, and `maxs` is the size. To leave a gap in a barrier, split it into boxes around the
gap.

## Adding a map variant

Using `supply_last_stage` as the example:

1. Create `homepath/legacy/maps/supply_last_stage.variant` containing the BSP name, `supply`.
2. Copy the map's mapscript to `../legacy-configs/mapscripts/supply_last_stage.script`. The base
   script must already have the `deathmatch_removals` block, which removes doors, windows and
   objectives.
3. Add it to `MAP_RULES` in `deathmatch_bots.lua`, e.g. `supply_last_stage = { bots = STAGE_BOTS }`.
4. Make sure the BSP has Omni-bot waypoints: the image's own, or files in `omni-nav/` mounted in
   `compose.yaml`.
5. Deploy (`./deploy.sh configs` and `./deploy.sh etserver`), then load it: `\ref mapvariant
   supply_last_stage` or `rcon mapvariant supply_last_stage`.
6. In game, draw squares with `/pcorner supply_last_stage` (or tag existing ones with `/ptag`), and
   barriers with `/bcorner`. Paste the barriers into the script and redeploy configs.
7. Run `./fetch_zones.sh` to get the squares back, and commit both repositories.

## Second deathmatch server

`etserver2` in `compose.yaml` (container `et2`, port 27962) is a copy of `etserver` (container
`et`, port 27960). It `extends` it, so it runs the same image, qagame, configs, Lua and waypoints,
and anything mounted into `etserver` later is mounted into it too. Only these differ:

- The port: `ports: !override` replaces `etserver`'s port (without `!override` compose would add
  27962 to it), and `MAP_PORT` sets the port inside the container.
- The hostname.
- `ADVERT` 0 (`sv_advert 0`): it sends no heartbeats, so it isn't in the server browser and is
  joined by IP and port (`/connect <host>:27962`). Only `etserver` is listed.
- The homepath, `homepath2/`: logs, map vote state and the engine's database (`etl.db`, skill
  ratings), which is kept apart on purpose. `./deploy.sh` makes it if it's missing.

The spawn squares (`homepath/legacy/deathmatch/`), the map variants (`homepath/legacy/maps/`) and
the aim test database (`homepath/legacy/aimtest/aimtest.sqlite`) are mounted from `homepath/` into
`homepath2/`, so both servers use the same files: one aim test leaderboard, and `./fetch_zones.sh`
gets the squares drawn on either. The aim test database is a folder mount, not a file mount,
because SQLite keeps its journal next to the database, and both servers have to see it. Spawns read the squares when a map loads, so
squares drawn on one server are used on the other from its next map load.

UDP port 27962 has to be open on the host.

## Automatic restarts

All three servers restart themselves when they are empty, with the image's autorestart daemon. It
is set in `compose.yaml` and `practice/compose.yaml`, with the image's defaults:

| Variable | Value | What it does |
|---|---|---|
| `AUTORESTART` | `true` | Runs the daemon. |
| `AUTORESTART_INTERVAL` | `120` | Minutes between checks, counted from the container's start. |
| `AUTORESTART_PLAYERS` | `0` | The most clients a server can have and still be restarted. |

Every two hours the daemon counts the clients the server lists, and at `AUTORESTART_PLAYERS` or
fewer it stops the server, which docker then starts again (`restart: unless-stopped`). The daemon
counts bots as clients. So the deathmatch servers drop all their bots once no human is connected
(see [Map vote and bots](#map-vote-and-bots)). Otherwise they would never be empty, and since a
server with one human has fewer clients than an empty one with bots, no `AUTORESTART_PLAYERS`
value could tell the two apart.

`docker logs et | grep -E "Autorestart|threshold"` shows the restarts. `docker inspect -f
'{{.RestartCount}}' et` counts them.

## Aim test report

`./aimtest_report.py` reads every run from `homepath/legacy/aimtest/aimtest.sqlite` on the server
(over `ssh et`, read only) and writes `aimtest-report.html` next to it, then opens it. Run it again
to refresh. `--no-open` only writes the file, `--out FILE` writes it elsewhere. The page needs
internet access for Chart.js, from cdnjs.

- Filters: mode, weapon class (SMG/pistol), gun, players (click to toggle, several can be
  compared), and a minimum damage to hide runs ended early with `/aimtest stop`.
- Metrics: damage, damage per minute (to compare the 1 and 3 minute modes), accuracy, headshots
  as a share of hits, and kills.
- For each player selected, the average of their first and last N runs (N = the rolling average
  window), and the linear trend per 10 runs and per week.
- Charts: each run with a rolling average and a trend line, by date or by run number, and the
  average and best of each day played. Below them, a table of the runs.

## Demos

No server records demos automatically, and neither do players' clients:

- Server side, `sv_autodemo` is 0 (the image's `SVAUTODEMO` default, as `%CONF_SVAUTODEMO%` in
  `etl_server.cfg`).
- Client side, the client records a demo when the match starts if bit 1 of its `cg_autoAction` is
  set. `deathmatch.config` and `practice/practice.config` turn that bit off with
  `sv_cvar cg_autoaction WOB 1`. `deathmatch.config` used to force it on (`WB 1`, as the stock
  `legacy*.config` do), and `cg_autoAction` is saved in the player's config, so just dropping the
  restriction would leave it on for everyone who had joined before. Players can still record by
  hand with `/record`.

## Practice server

A separate server on port 27961 that has nothing to do with the deathmatch ones: its own container
(`et-practice`), homepath, configs and qagame. It shares only the map pk3s in `maps/`.

| Path | What it is |
|---|---|
| `practice/compose.yaml` | The container: the same image as the deathmatch server, with `MAP_PORT` 27961. |
| `practice/qagame/qagame.mp.x86_64.so` | Its qagame, built from the `kimster-qagame` branch of etlegacy, which adds the missile trajectory preview and infinite ammo. |
| `practice/extra.cfg` | Cvars prepended to `etl_server.cfg`, for anything the stock configs don't set: `g_missilePreview 1`, `g_infiniteAmmo 1`. |
| `practice/practice.config` | A copy of the image's stock `configs/practice.config`, mounted over it, with one change: `sv_cvar cg_autoaction WOB 1` instead of `IN 2 7`, see [Demos](#demos). |
| `practice/homepath/` | Logs and state the server writes. It exists only on the server and is never uploaded. |

- The configs are the stock legacy-configs that come with the image, with `SERVERCONF` `practice`
  (`sv_cheats 1`, `sv_fps 125`). Nothing in `../legacy-configs` applies to this server, and its
  configs only change with the image version, apart from `practice/practice.config`: when the image
  is updated, copy its `/legacy/server/settings/configs/practice.config` over it again and redo the
  change.
- `AUTO_UPDATE` stays off, as on the deathmatch server: it also updates the server binary, which
  has to stay the version the qagame was built for.
- `ADVERT` is 0 (`sv_advert 0`), so it isn't in the server browser: join it with
  `/connect <host>:27961`.
- Build its qagame with the command in [Building qagame](#building-qagame), from the etlegacy
  checkout on the `kimster-qagame` branch, and copy `build-linux/legacy/qagame.mp.x86_64.so` to
  `practice/qagame/qagame.mp.x86_64.so`. `./deploy.sh practice` refuses to run without it.
- UDP port 27961 has to be open on the host.

### Missile trajectory preview

Hold Activate with a rifle grenade (or the K43/Garand before switching to it), a grenade, dynamite,
landmine, satchel, smoke marker, smoke bomb, panzerfaust, bazooka or deployed mortar. The server
simulates the shot and shows it on the stock client:

- The arc in orange, with a red marker where it detonates. The last arc stays up after you let go,
  through weapon switches, death and respawn, until you hold Activate again with one of the weapons
  above. Going spectator or the end of the map removes it.
- The missile camera looks at the detonation point (only with `sv_cheats 1`).
- A centerprint with the flight time (or `to rest` for thrown rounds), the height above the ground,
  and with a target placed, the distance and damage to it: `1.35s | 177 (z:49) | 158u 92 dmg DIRECT`.

| Command | What it does |
|---|---|
| `/missiletarget` | Places a player sized box where you stand, or removes the one that is up. |
| `/missiletarget <x> <y> <z> [<mins> <maxs>]` | Places it at those coordinates, optionally with its own size. The command to restore it is printed on every placement. |

The box is solid to everyone's missiles (not to players or bullets), but only once its owner has
stepped out of it. Real hits on it are reported with the damage they did.

| Cvar | Default | Description |
|---|---|---|
| `g_missilePreview` | `1` | 0 off, 1 only with `sv_cheats`, 2 always. Without `sv_cheats` the client shows no missile camera. |

### Infinite ammo

With `g_infiniteAmmo 1` (set in `practice/extra.cfg`), the server keeps the reserve ammo of every
weapon a player carries full, after each move. Grenades, rifle grenades, panzerfaust and mortar
rounds never run out. Clips still empty and reload as usual. Classes with a single grenade (medic,
field ops) show two: the last grenade can't be thrown, because throwing it would take the grenade
away and switch weapons.

| Cvar | Default | Description |
|---|---|---|
| `g_infiniteAmmo` | `0` | 1 keeps every player's reserve ammo full. |

## Straferun server

The strafe jump training mod from the `strafejump` branch of etlegacy, on port 27963: speedometer,
jump speeds, strafe accuracy and timed runs (`/straferuns`, `/straferun <n>`). Unlike the other
servers it runs a mod of its own (`fs_game straferun`), so players need the mod pk3; they download it
when they join, together with any missing map.

| Path | What it is |
|---|---|
| `straferun/compose.yaml` | Three containers: the game server (`et-straferun`, UDP 27963), a one-off copy of the mod pk3 out of the image, and the web server for downloads (`et-straferun-web`, nginx, TCP 27963). |
| `straferun/timeruns/<map>.json` | The strafe runs of each map: teleport spots, zones and runs. They replace the ones built into the mod. |
| `straferun/mapscripts/<map>.script` | Mapscripts, e.g. `decay_sw` without doors and objectives. They replace the ones built into the mod. |
| `straferun/straferun.config` | The server config (`SERVERCONF straferun`): permanent warmup, so the round timer never runs out, and no damage. |
| `straferun/homepath/` | Logs and state the server writes. It exists only on the server and is never uploaded. |
| `straferun/www/` | The web server's copy of the mod pk3, refreshed on every start. Only on the server. |
| `straferun/.env` | `STRAFERUN_DL_URL`, the download URL (`sv_wwwBaseURL`), written by `./deploy.sh straferun`. Only on the server. |

- The image, `ghcr.io/mijpeter/straferun-server`, is built by the "Straferun mod" workflow of the
  etlegacy repo (`.github/workflows/straferun-mod.yml`, run it by hand on the `strafejump` branch).
  It's the `oksii/etlegacy` image with the `etlded` built from that branch and the mod
  (`/legacy/server/straferun/`: the pk3 with every platform's client libraries and the qagame).
  Each run pushes it tagged with its version and `latest`; `compose.yaml` uses `latest`.
- The image is pulled without logging in, so its package on GitHub has to be public (package
  settings, "Change visibility"). Otherwise run `sudo docker login ghcr.io` on the server once.
- Downloads: the web server serves `/straferun/<mod pk3>` from the image and `/etmain/<map>.pk3`
  from `maps/`. The download URL uses the host name `ssh et` connects to; set `STRAFERUN_DL_HOST`
  when deploying to use another one. TCP port 27963 has to be open in the server's firewall.
- The master server lists it (`ADVERT` `1`).

### Adding or changing runs

Runs don't need a new image. `straferun/timeruns/` and `straferun/mapscripts/` are mounted into the
server's homepath, which the game searches before the mod pk3, so a file there replaces the mod's
file of the same name (`decay_sw.json`, `decay_sw.script`).

1. Edit or add `straferun/timeruns/<map>.json`, see the format below. A new map also needs its pk3
   in `maps/`, then `./deploy.sh maps`.
2. Optionally add `straferun/mapscripts/<map>.script`, e.g. to remove doors in the way.
3. `./deploy.sh runs`, which restarts the game server: runs are read when a map loads. The server log
   shows `timerun: N runs, ... loaded from timeruns/<map>.json`.

Players need nothing new: the server sends them the zones of the run they select.

The run file, with `decay_sw.json` as a full example:

```json
{
	"teleports": [
		{ "id": "allied_camp", "origin": [3700, 500, 40], "yaw": 135 }
	],
	"zones": [
		{ "id": "camp_exit", "mins": [3080, 975, 0], "maxs": [3365, 1035, 150] },
		{ "id": "flag", "mins": [108, -345, 60], "maxs": [188, -265, 180] }
	],
	"runs": [
		{
			"number": 1,
			"name": "Allies first spawn -> Flag",
			"teleport": "allied_camp",
			"start": ["camp_exit"],
			"checkpoints": [],
			"finish": ["flag"]
		}
	]
}
```

- A teleport is where `/straferun <number>` puts the player: `origin` is the player's position
  (feet + 24, i.e. `/viewpos` minus about 40 standing), `yaw` the view direction.
- A zone is a box (`mins`, `maxs`), at least 30 units wide on every axis. Use `/straferun_debug` in
  game to see the selected run's zones.
- A run has one teleport, 1 or more start zones (the timer starts on entering one), checkpoints to
  reach in order and 1 or more finish zones. Runs and teleports can share zones.
