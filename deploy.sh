#!/usr/bin/env bash
# Copies server files to the server, then restarts the containers that use them.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

usage() {
    cat <<USAGE
Usage: ./deploy.sh <target>

Targets:
  etserver   deathmatch servers: copy this whole folder except maps/, practice/ and straferun/
  configs    deathmatch servers: copy only ../legacy-configs/
  practice   practice server: copy practice/ except its homepath/
  straferun  straferun server: copy straferun/ except its homepath/ and www/, pull its image
  runs       straferun server: copy only straferun/timeruns/ and mapscripts/, restart the game
  maps       all servers: copy only maps/
  help      show this message

The servers using what was copied are restarted after every copy.
USAGE
}

# The leading slash limits an exclude to the top-level folder of that name.
copy_etserver() { rsync -avP --exclude /maps/ --exclude /practice/ --exclude /straferun/ "$SCRIPT_DIR/" et:etserver/; }
copy_maps()     { rsync -avP "$SCRIPT_DIR/maps/" et:etserver/maps/; }
copy_configs()  { rsync -avP "$SCRIPT_DIR/../legacy-configs/" et:legacy-configs/; }

copy_practice() {
    if [[ ! -f "$SCRIPT_DIR/practice/qagame/qagame.mp.x86_64.so" ]]; then
        echo "Missing practice/qagame/qagame.mp.x86_64.so, see \"Practice server\" in README.md" >&2
        exit 1
    fi

    # homepath/ is state the practice server owns (logs, configs it writes)
    rsync -avP --exclude /homepath/ "$SCRIPT_DIR/practice/" et:etserver/practice/
}

# homepath/ is state the straferun server owns, www/ the web server's copy of the mod pk3, .env
# is written by restart_straferun.
copy_straferun() { rsync -avP --exclude /homepath/ --exclude /www/ --exclude /.env "$SCRIPT_DIR/straferun/" et:etserver/straferun/; }

# Both deathmatch servers. Docker would create a missing homepath2/ owned by root, so make it
# first, with the folders mounted into it from homepath/. The same goes for homepath/legacy/aimtest/,
# which etserver2 mounts too.
restart_deathmatch() {
    ssh et "mkdir -p etserver/homepath/legacy/aimtest etserver/homepath2/legacy/deathmatch etserver/homepath2/legacy/maps etserver/homepath2/legacy/aimtest && cd etserver && sudo docker compose up -d --force-recreate"
}

# Docker would create a missing homepath/ owned by root, so make it first.
restart_practice() {
    ssh et "mkdir -p etserver/practice/homepath && cd etserver/practice && sudo docker compose up -d --force-recreate"
}

# The straferun server: its download URL goes into .env, from the host name ssh connects to (or
# STRAFERUN_DL_HOST), then the latest image is pulled. Docker would create missing folders owned
# by root, so make them first.
restart_straferun() {
    local host="${STRAFERUN_DL_HOST:-$(ssh -G et | awk '$1 == "hostname" { print $2; exit }')}"

    ssh et "mkdir -p etserver/straferun/homepath etserver/straferun/www && cd etserver/straferun && echo 'STRAFERUN_DL_URL=http://$host:27963' > .env && sudo docker compose pull && sudo docker compose up -d --force-recreate"
}

# New runs and mapscripts are read when a map loads: restart only the game server, no pull.
copy_runs() {
    rsync -avP --delete "$SCRIPT_DIR/straferun/timeruns/" et:etserver/straferun/timeruns/
    rsync -avP --delete "$SCRIPT_DIR/straferun/mapscripts/" et:etserver/straferun/mapscripts/
}

restart_straferun_game() {
    ssh et "cd etserver/straferun && sudo docker compose restart straferun"
}

restart_straferun_if_deployed() {
    ssh et "if [ -f etserver/straferun/.env ]; then cd etserver/straferun && sudo docker compose up -d --force-recreate; fi"
}

# For targets shared with the practice server, which may not have been deployed yet.
restart_practice_if_deployed() {
    ssh et "if [ -f etserver/practice/compose.yaml ]; then cd etserver/practice && sudo docker compose up -d --force-recreate; fi"
}

target="${1:-help}"

case "$target" in
    etserver)       copy_etserver; restart_deathmatch ;;
    configs)        copy_configs;  restart_deathmatch ;;
    practice)       copy_practice;  restart_practice ;;
    straferun)      copy_straferun; restart_straferun ;;
    runs)           copy_runs;      restart_straferun_game ;;
    maps)           copy_maps;      restart_deathmatch; restart_practice_if_deployed; restart_straferun_if_deployed ;;
    help|-h|--help) usage ;;
    *)
        echo "Unknown target: $target" >&2
        usage >&2
        exit 1
        ;;
esac
