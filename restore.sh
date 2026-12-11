#!/bin/bash
[ -f "$(dirname "$(readlink -f "$0")")/local.env" ] && . "$(dirname "$(readlink -f "$0")")/local.env"   # MC_OPERATOR etc., not in git
# Run the Bedrock server in ONE screen session and manage the "golden" world backup.
# Usage: ./restore.sh [start|stop|restart|status|backup [name] [note]|restore [name]|backups|delete-backup <name>|set KEY VALUE|cmd "console command"]
#   backup                    refresh the single "golden-city" backup (the default restore point)
#   backup my-name "note"     NAMED backup kept in ~/mc-bedrock/backups/named/<my-name> (world + a small info file); never overwritten (pick a new name)
#   backups                   list the golden backup and all named backups
#   restore [my-name]         put a backup back (no name = golden-city).  The current world is saved first as named backup "auto-before-restore-<time>", so a restore can be undone
#   delete-backup my-name     remove a named backup
#   set gamemode creative     change a server.properties setting (then run: restart)
#   cmd "difficulty peaceful" send a command to the running server's console, no restart needed

SERVER_DIR="$HOME/mc-bedrock/server"
WORLD_NAME="AtlantisMetro"          # must match level-name in server.properties
WORLD_DIR="$SERVER_DIR/worlds/$WORLD_NAME"
BACKUP_DIR="$HOME/mc-bedrock/backups/golden-city"
NAMED_DIR="$HOME/mc-bedrock/backups/named"
SESSION="mcbedrock"
LOG="$SERVER_DIR/console.log"       # full server console, recorded so it can be watched and searched

is_running() { screen -ls 2>/dev/null | grep -q "[0-9]\.$SESSION[[:space:]]"; }
send()       { screen -S "$SESSION" -p 0 -X stuff "$1"$'\r'; }
has_world()  { [ -f "$1/level.dat" ] && [ -d "$1/db" ]; }

server_port() { grep '^server-port=' "$SERVER_DIR/server.properties" | cut -d= -f2; }

is_listening() { ss -tln 2>/dev/null | awk -v p="$1" '$4 ~ (":" p "$") {f=1} END{exit !f}'; }

# A client that connected shortly before a restart leaves a TIME-WAIT socket on the server port for ~60s.
# The server then starts without error but never opens its TCP listener, so nobody can join. Wait it out.
wait_for_port_free() {
    local port="$1" waited=0
    while ss -tan 2>/dev/null | awk -v p="$port" '$1=="TIME-WAIT" && $4 ~ (":" p "$") {f=1} END{exit !f}'; do
        [ "$waited" -eq 0 ] && echo "Waiting for TIME-WAIT sockets on port $port to clear (a client connected recently; up to ~60s)..."
        if [ "$waited" -ge 90 ]; then
            echo "WARNING: port $port still has TIME-WAIT sockets; starting anyway."
            return 0
        fi
        sleep 1; waited=$((waited + 1))
    done
}

start_server() {
    if is_running; then
        echo "Already running in screen '$SESSION' - not starting another."
        return 0
    fi
    local port; port=$(server_port); port=${port:-19132}
    wait_for_port_free "$port"
    [ -f "$LOG" ] && mv -f "$LOG" "$SERVER_DIR/console.prev.log"
    screen -dmS "$SESSION" script -qfc "bash -c \"cd '$SERVER_DIR' && LD_LIBRARY_PATH=. exec ./bedrock_server\"" "$LOG"
    echo "Started in screen '$SESSION' (attach with: screen -r $SESSION)"
    for _ in $(seq 1 20); do
        if is_listening "$port"; then
            echo "Listening on TCP $port - ready for connections."
            return 0
        fi
        sleep 1
    done
    echo "WARNING: server is running but NOT listening on TCP $port, so players cannot connect."
    echo "         Try: ./restore.sh restart"
    return 1
}

stop_server() {
    if ! is_running; then
        echo "Server is not running."
        return 0
    fi
    send "save hold"; sleep 3; send "save query"; sleep 2; send "save resume"; sleep 1     # flush the world to disk first (the shutdown itself can hang, see below)
    send "stop"
    for _ in $(seq 1 45); do
        is_running || { echo "Server stopped."; return 0; }
        sleep 1
    done
    # Known issue (2026-11-16): the server can hang in "Stopping server..." (threads waiting, signaling connections in CLOSE-WAIT). The world was flushed above, so terminate it.
    local pid=""
    for p in $(pgrep -x bedrock_server); do [ "$(readlink /proc/$p/cwd 2>/dev/null)" = "$SERVER_DIR" ] && pid=$p; done
    if [ -n "$pid" ]; then
        echo "WARNING: server hung while stopping; terminating pid $pid (world was saved just before)."
        kill -TERM "$pid"; for _ in $(seq 1 10); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
        kill -0 "$pid" 2>/dev/null && { kill -9 "$pid"; sleep 2; }
        screen -S "$SESSION" -X quit 2>/dev/null
    fi
    is_running && { echo "ERROR: server still running."; return 1; }
    echo "Server stopped (forced)."; return 0
}

flush_world() { is_running && { send "save hold"; sleep 3; send "save query"; sleep 2; }; }     # flush to disk and pause writes while copying
resume_world() { is_running && send "save resume"; }

# copy the live world to directory $1 (atomically: written to $1.new first)
copy_world_to() {
    local dest="$1" tmp="$1.new" ok=1
    has_world "$WORLD_DIR" || { echo "ERROR: $WORLD_DIR is not a valid world; aborting."; return 1; }
    rm -rf "$tmp"; mkdir -p "$tmp"
    flush_world
    cp -r "$WORLD_DIR"/. "$tmp"/ || ok=0
    resume_world
    if [ "$ok" -ne 1 ]; then rm -rf "$tmp"; echo "ERROR: copy failed; nothing changed."; return 1; fi
    rm -rf "$dest"; mv "$tmp" "$dest"
}

safe_name() { echo "$1" | tr -c 'A-Za-z0-9._\n-' '-' | sed -E 's/^-+//; s/-+$//' | cut -c1-60; }

do_backup() {
    if [ -z "$1" ]; then                                                       # classic single golden backup
        echo "Creating clean golden backup..."
        copy_world_to "$BACKUP_DIR" || exit 1
        echo "Backup saved to $BACKUP_DIR"; return 0
    fi
    local name; name=$(safe_name "$1"); shift
    [ -n "$name" ] || { echo "ERROR: empty backup name."; exit 1; }
    local dest="$NAMED_DIR/$name"
    [ -e "$dest" ] && { echo "ERROR: a backup named '$name' already exists ($dest). Pick another name or run: ./restore.sh delete-backup $name"; exit 1; }
    mkdir -p "$NAMED_DIR"
    echo "Creating named backup '$name'..."
    copy_world_to "$dest" || exit 1
    printf 'name: %s\ncreated: %s\nnote: %s\nsize: %s\n' "$name" "$(date '+%Y-%m-%d %H:%M:%S')" "$*" "$(du -sh "$dest" | cut -f1)" > "$dest.info"
    echo "Backup '$name' saved to $dest  ($(du -sh "$dest" | cut -f1))"
}

list_backups() {
    echo "Golden backup (default restore point): $( [ -d "$BACKUP_DIR" ] && echo "$BACKUP_DIR  $(du -sh "$BACKUP_DIR" | cut -f1)  $(stat -c %y "$BACKUP_DIR" | cut -d. -f1)" || echo none)"
    echo "Named backups ($NAMED_DIR):"
    local any=0 d n
    for d in "$NAMED_DIR"/*/; do
        [ -d "$d" ] || continue; any=1; n=$(basename "$d")
        printf '  %-34s %-20s %-6s %s\n' "$n" "$(grep -m1 '^created:' "$NAMED_DIR/$n.info" 2>/dev/null | cut -d' ' -f2-)" "$(du -sh "$d" | cut -f1)" "$(grep -m1 '^note:' "$NAMED_DIR/$n.info" 2>/dev/null | cut -d' ' -f2-)"
    done
    [ "$any" -eq 1 ] || echo "  (none yet - make one with: ./restore.sh backup my-name \"what this is\")"
}

delete_backup() {
    local name; name=$(safe_name "$1")
    [ -n "$name" ] && [ -d "$NAMED_DIR/$name" ] || { echo "ERROR: no named backup '$1' (see: ./restore.sh backups)"; exit 1; }
    rm -rf "$NAMED_DIR/$name" "$NAMED_DIR/$name.info"; echo "Deleted named backup '$name'."
}

do_restore() {
    local src label
    if [ -z "$1" ]; then src="$BACKUP_DIR"; label="golden-city"; else local name; name=$(safe_name "$1"); src="$NAMED_DIR/$name"; label="$name"; fi
    if ! has_world "$src"; then
        echo "ERROR: $src has no world data (level.dat + db)."
        [ -z "$1" ] && echo "Run './restore.sh backup' first, or see './restore.sh backups'." || echo "See the list: ./restore.sh backups"
        echo "Refusing to wipe the current world."
        exit 1
    fi
    echo "Restoring world from backup '$label'..."
    stop_server || exit 1
    local safety="auto-before-restore-$(date +%Y%m%d-%H%M%S)"                   # undo point: the world as it is right now
    mkdir -p "$NAMED_DIR"; cp -r "$WORLD_DIR" "$NAMED_DIR/$safety" && printf 'name: %s\ncreated: %s\nnote: %s\nsize: %s\n' "$safety" "$(date '+%Y-%m-%d %H:%M:%S')" "world as it was just before restoring '$label'" "$(du -sh "$NAMED_DIR/$safety" | cut -f1)" > "$NAMED_DIR/$safety.info" \
        && echo "Current world saved first as '$safety' (restore it to undo)." || { echo "ERROR: could not save the current world first; aborting."; exit 1; }
    mkdir -p "$WORLD_DIR"
    # keep the world's add-on registrations (world_*_packs.json) unless the backup carries its own
    local keep; keep=$(mktemp -d)
    cp -f "$WORLD_DIR"/world_behavior_packs.json "$WORLD_DIR"/world_resource_packs.json "$keep"/ 2>/dev/null
    find "$WORLD_DIR" -mindepth 1 -delete
    cp -r "$src"/. "$WORLD_DIR"/
    for f in world_behavior_packs.json world_resource_packs.json; do
        [ -f "$WORLD_DIR/$f" ] || { [ -f "$keep/$f" ] && cp "$keep/$f" "$WORLD_DIR/$f"; }
    done
    rm -rf "$keep"
    start_server
    echo "Server restored from '$label' and restarted!"
}

set_prop() {
    local key="$1" val="$2" file="$SERVER_DIR/server.properties"
    if [[ ! "$key" =~ ^[a-z0-9-]+$ ]] || [ -z "$val" ]; then
        echo "Usage: ./restore.sh set KEY VALUE   (e.g. set difficulty peaceful)"
        exit 1
    fi
    if ! grep -q "^$key=" "$file"; then
        echo "ERROR: '$key' is not an active setting in server.properties."
        exit 1
    fi
    echo "$key: $(grep "^$key=" "$file" | cut -d= -f2-)  ->  $val"
    K="$key" V="$val" awk 'BEGIN{FS=OFS="="} $1==ENVIRON["K"]{print ENVIRON["K"]"="ENVIRON["V"]; next} {print}' "$file" > "$file.tmp" \
        && cat "$file.tmp" > "$file" && rm -f "$file.tmp"
    echo "Saved. Run './restore.sh restart' to apply."
}

do_cmd() {
    [ -n "$*" ] || { echo "Usage: ./restore.sh cmd \"difficulty peaceful\""; exit 1; }
    is_running || { echo "Server is not running."; exit 1; }
    send "$*"
    echo "Sent to console: $*"
}

# console text appended after byte offset $1, with terminal control codes removed
console_since() { tail -c +"$(( $1 + 1 ))" "$LOG" 2>/dev/null | tr -d '\r' | sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g'; }

# Where is everyone, and what are they looking at? (needs the Claude Chat Bridge add-on)
do_where() {
    is_running || { echo "Server is not running."; exit 1; }
    [ -f "$LOG" ] || { echo "No console log yet - run './restore.sh restart' once."; exit 1; }
    local before; before=$(stat -c %s "$LOG")
    send "scriptevent claude:where"
    for _ in $(seq 1 20); do
        sleep 0.5
        console_since "$before" | grep -a -q 'CLAUDE-WHERE' && break
    done
    console_since "$before" | grep -a 'CLAUDE-WHERE' | sed -E 's/^.*\[CLAUDE-WHERE\] //'
}

# Send a chat line to the operator in-game.
do_tell() {
    [ -n "$*" ] || { echo "Usage: ./restore.sh tell \"message\""; exit 1; }
    is_running || { echo "Server is not running."; exit 1; }
    local t="${*//[\"\\]/}"      # strip quotes/backslashes so the JSON stays valid
    send "tellraw \"${MC_OPERATOR:-@a}\" {\"rawtext\":[{\"text\":\"§7[Claude] $t\"}]}"
}

case "$1" in
    start)   start_server ;;
    stop)    stop_server ;;
    restart) stop_server && start_server ;;
    status)  if is_running; then echo "running (screen '$SESSION')"; else echo "stopped"; fi ;;
    backup)  shift; do_backup "$@" ;;
    backups|list-backups) list_backups ;;
    delete-backup) delete_backup "$2" ;;
    restore) do_restore "$2" ;;
    set)     set_prop "$2" "$3" ;;
    cmd)     shift; do_cmd "$@" ;;
    where)   do_where ;;
    tell)    shift; do_tell "$@" ;;
    *)       echo "Usage: ./restore.sh [start|stop|restart|status|backup [name] [note]|backups|restore [name]|delete-backup <name>|set KEY VALUE|cmd \"console command\"|where|tell \"message\"]"; exit 1 ;;
esac
