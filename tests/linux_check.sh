#!/usr/bin/env bash
# Plays Animal Showz in a private test setup: its own runtime folder, home,
# D-Bus session, hidden display (Xvfb :92 to :97), silent sound server and a
# stand-in for Linda. Nothing reaches your screen, speakers or the screen
# reader you are using. Pictures go to tests/shots.
# PART=1 is a new game, PART=2 the show and games, PART=3 shopping, the salon
# and lists, PART=4 ten animals and a goodbye, PART=5 What Animal Are You, the
# Pet Spa and signing in, PART=6 Your Nature Name, Your
# Animal Spirit and choosing who to be. They can run side by side.
# Run: nix-shell -p 'python3.withPackages(p:[p.pygobject3])' dbus xvfb pulseaudio xdotool imagemagick --run tests/linux_check.sh
# It tests result/bin/animal-showz, so run nix-build first.
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
GAME=${GAME:-$HERE/result/bin/animal-showz}
if [ -z "${AZ_PRIVATE:-}" ]; then
  T=$(mktemp -d /tmp/azshow.XXXX); mkdir -p "$T/run" "$T/home"; chmod 700 "$T/run"
  unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
  AZ_PRIVATE=1 XDG_RUNTIME_DIR="$T/run" HOME="$T/home" XDG_CONFIG_HOME="$T/home/.config" XDG_DATA_HOME="$T/home/.local/share" \
    GAME="$GAME" T="$T" HERE="$HERE" dbus-run-session -- "$0"; rc=$?
  rm -rf "$T"; exit $rc
fi
case "$XDG_RUNTIME_DIR" in /tmp/azshow.*) ;; *) echo "Not in the private setup, stopping."; exit 1;; esac
SHOTS=$HERE/tests/shots; mkdir -p "$SHOTS"
LOG=$T/spoken.txt; : > "$LOG"
printf 'pcm.!default { type null }\n' > "$T/asound.conf"; export ALSA_CONFIG_PATH=$T/asound.conf
G=""; FL=""; SPD=""; XVFB=""; PA=""
# Stops only the process numbers this test started, even if it ends early.
cleanup() { kill $G $FL $SPD $XVFB $PA 2>/dev/null; sleep 1; kill -9 $G 2>/dev/null; }
trap cleanup EXIT
pulseaudio -n --daemonize=no --exit-idle-time=-1 -L module-null-sink -L module-native-protocol-unix >/dev/null 2>&1 & PA=$!
python3 "$HERE/tests/fake_linda.py" "$LOG" & FL=$!
Xvfb :$((91 + ${PART:-1})) -screen 0 1280x1000x24 -nolisten tcp >/dev/null 2>&1 & XVFB=$!
# No real speech-dispatcher: a silent stand-in answers on a private socket
# (tests/fake_speechd.py), and do-nothing stand-ins come first on PATH, so
# nothing can talk over the screen reader. The game speaks to the stand-in
# for Linda.
mkdir -p "$T/bin"
for b in speech-dispatcher spd-say; do printf '#!/bin/sh\nexit 0\n' > "$T/bin/$b"; chmod +x "$T/bin/$b"; done
python3 "$HERE/tests/fake_speechd.py" "$T/run/speechd.sock" "$LOG" & SPD=$!
export PATH="$T/bin:$PATH" SPEECHD_ADDRESS="unix_socket:$T/run/speechd.sock"
[ "$(command -v speech-dispatcher)" = "$T/bin/speech-dispatcher" ] || { echo "Stand-in not found first, stopping."; exit 1; }
sleep 2
export DISPLAY=:$((91 + ${PART:-1}))
SAVE="$XDG_DATA_HOME/SonaGroop/AnimalShowz"; mkdir -p "$SAVE"
shot() { import -window root "$SHOTS/$1.png"; }
key() { xdotool key "$1"; sleep "${2:-0.25}"; }
said() { grep "^SAY: " "$LOG" | tail -1 | cut -c6-; }
bad=0
# Moves down until the game says a choice that starts with these words, then
# chooses it. Counts a problem if the words never come.
pick() {
  local n
  for n in $(seq 1 "${2:-30}"); do
    case "$(said)" in "$1"*) key Return 0.9; return 0;; esac
    key Down
  done
  echo "NOT FOUND: $1 (last heard: $(said))"; bad=1; return 1
}
# Keeps pressing Enter until the game has said something with these words.
play_until() {
  local n from; from=$(wc -l < "$LOG")
  for n in $(seq 1 "$2"); do
    tail -n +$((from + 1)) "$LOG" | grep -q "$1" && return 0
    key Return 0.7
  done
  echo "NEVER HEARD: $1"; bad=1; return 1
}
# Spells a password: the number that is this many steps up from Done, four times.
secret() { local n; sleep 0.5; for n in $(seq 1 "$1"); do key Up; done; key Return 0.6; enter 3; pick "Done"; }
enter() { local n; for n in $(seq 1 "$1"); do key Return 0.45; done; }
leo() { # a saved game with Leo the Lion at this level
  { printf 'version=5\nmoney=20000\nplace=7\ncompanion=1\nnext_id=11\ngift_day=0\nplayer_name=Josh\n'
    echo "pet=1,46,1,5,0,2,20,Leo,2,3,1,-1;-1;-1;-1;-1;-1,$1,-1,-1,-1,0,0"; } > "$SAVE/save.txt"
}
P=${PART:-1}
case $P in 2|3|6) leo 5;; 4) leo 60; for i in 2 3 4 5 6 7 8 9 10; do echo "pet=$i,$i,1,0,0,0,0,~,0,0,1,-1;-1;-1;-1;-1;-1,5,-1,-1,-1,0,0"; done >> "$SAVE/save.txt"; echo "golden=1,499,0" >> "$SAVE/save.txt";; esac
"$GAME" >"$T/game.log" 2>&1 & G=$!
sleep 5; shot $P-0-title
key Return 2
case $P in
1)
  pick "Later"; pick "Go back"; sleep 1; shot 1-1-choose
  pick "Pony"; shot 1-2-adopted; pick "Give your new pet a name"; pick "Luna"; pick "Girl"; sleep 1; shot 1-3-grounds
  pick "Your daily gift"; pick "Cozy Barn"; shot 1-4-barn
  pick "Fill the food bowl"; pick "Give a warm bath"; shot 1-5-bath
  key Up; key Return 0.9; key Escape 0.9
  pick "Play with Luna"; pick "Teach a trick"; shot 1-6-trick; key Escape 0.9
  pick "Take Luna for a walk"; play_until "Home from your" 12; shot 1-7-walk
  W=("Welcome to Animal Showz" "Choose your first animal. This one is free" "Welcome home! You adopted a Pony" "Show Grounds. Luna" "Day 1 gift" "Cozy Barn" "eats it all up" "warm bath" "Teach a trick" "walk");;
2)
  pick "Enter the show"; shot 2-1-show; pick "Smartest Pet"; shot 2-2-ring; play_until "Enter Smartest Pet again" 14; shot 2-3-result
  key Escape 0.9; key Escape 0.9
  pick "Training games"; shot 2-4-training; pick "Word Hunt"; shot 2-5-word; play_until "of 5 right" 12; key Escape 0.9; key Escape 0.9
  pick "Races"; shot 2-6-races; enter 1; key Down; play_until "Race again" 30; shot 2-7-race; key Escape 0.9; key Escape 0.9
  pick "Ribbon wall"; shot 2-8-ribbons
  W=("26 kinds of ribbons" "walk into the ring for Smartest Pet" "Word Hunt, show level" "of 6 in the" "ribbon wall");;
3)
  pick "Animal Shopping Center"; shot 3-1-mall; pick "Jackets and Coats"; pick "Red Racing Jacket"; pick "Put it on"; shot 3-2-jacket; key Escape 0.8
  pick "Costumes"; pick "Costumes for Leo"; pick "Royal King Robe"; sleep 1; shot 3-3-costume; key Escape 0.8; key Escape 0.8; key Escape 0.8
  pick "Beauty Salon"; shot 3-4-salon; key Return 1.5; key Escape 0.9
  pick "Treat jar"; enter 2; key Escape 0.8
  pick "Daily goals"; shot 3-5-goals; key Escape 0.8
  pick "Achievements"; shot 3-6-achievements; key Escape 0.8
  pick "Make friends"; shot 3-7-friends; key Escape 0.8
  key s 1; pick "Hear how Leo is doing"; shot 3-8-card
  W=("Animal Shopping Center. Ten shops" "You bought the Red Racing Jacket" "Royal King Robe" "Beauty Salon. Choose" "never empty" "Today's goals" "Other pets are here" "Leo the Lion. Leo, show level");;
4)
  pick "My Animals"; shot 4-1-animals; pick "Adopt an animal"; sleep 1; key Escape 0.9
  pick "Training games"; pick "Spelling Bee"; play_until "of 5 right" 12; key Escape 0.9; key Escape 1.5; shot 4-2-goodbye
  pick "Say goodbye to Leo"; pick "Adopt a new animal"; pick "Goat"; key Escape 0.9; shot 4-3-after
  pick "My Animals"; pick "Memory book"; shot 4-4-memories
  W=("there is room for 10 at a time" "Leo lived a long and happy life" "room for 1 new animal" "You adopted a Goat" "Memory book. 1 animal you loved" "Leo the Lion, boy");;
5)
  pick "Yes! Find my animal"; sleep 1; shot 5-1-question; enter 10; sleep 0.5; key Return 2; shot 5-2-answer
  pick "I am the"; pick "L"; pick "E"; pick "O"; pick "Done" 45; sleep 1; shot 5-3-me; pick "Go on"; sleep 1
  pick "Pet Spa"; sleep 1; shot 5-4-spa; pick "Warm Stone"; pick "Mud Bath"; pick "Royal"; sleep 0.5; key Escape 0.9
  pick "My Animals"; pick "Adopt an animal. This one is free"; pick "Pony"; pick "Not now"; sleep 0.5
  pick "Game menu"; pick "Sign in and save"; pick "Make a new player"; pick "Use the name Leo"; pick "Yes, it is my game"
  pick "Yes, make a password"; secret 3; secret 3; sleep 1; shot 5-signed-in
  pick "Save my progress now"; pick "Copy a backup code"; pick "Sign out"; sleep 1; key Escape 1; shot 5-guest-title
  pick "Sign in and save"; pick "Sign in"; pick "Leo"; secret 4; sleep 1
  pick "Sign in"; pick "Leo"; secret 3; sleep 1; key Escape 1
  pick "Continue your game"; sleep 1; shot 5-continued
  W=("What Animal Are You? 11 questions" "Question 11" "You are... the" "Your animal name is" "Hello, Leo the" "Pet Spa. Take a deep breath" "Warm stones" "warm mud" "Royal Spa Day" "You adopted a Pony" "Welcome, Leo! You are signed in, and all your progress is kept" "Your password is set" "You are signed in as Leo" "Your progress is saved" "Your backup code is copied" "You are signed out" "Who is playing" "That is not the right password" "Welcome back, Leo! You are signed in" "Show Grounds");;
6)
  pick "Your Nature Name"; sleep 1; shot 6-1-nature; enter 7; key Return 1.5; shot 6-2-name; pick "Use "; sleep 1.5
  pick "Your Animal Spirit"; sleep 1; enter 7; key Return 1.5; shot 6-3-spirit; pick "Thank you"; sleep 1; shot 6-4-who
  pick "The Tiger, my animal spirit"; sleep 0.5; pick "Tall Stone"; sleep 0.5; pick "Go on"; sleep 1; shot 6-5-animal
  pick "Choose your avatar"; pick "A person"; pick "Spell another"; pick "J"; pick "O"; pick "Done"; sleep 0.5; pick "Go on"; sleep 1; shot 6-6-person; key Up; sleep 1; key Down
  pick "Your Animal Spirit"; sleep 1; key Escape 1
  W=("Your Nature Name. 8 questions" "It is not a Native American name" "Your nature name is" "Hello, " "Your Animal Spirit. 8 questions" "Your animal spirit is the .* It brings you" "Hear its words for today" "Its words for today" "A gift for a developer of Animal Showz: 50000 coins" "Who do you want to be" "Hello, Tall Stone the Tiger" "You are Jo, a person. Your own animal, Tall Stone the Tiger" "Your animal is Tall Stone the Tiger");;
esac
sleep 0.5; cleanup; trap - EXIT
fail=$bad
for want in "${W[@]}"; do grep -qi "SAY: .*$want" "$LOG" && echo "ok: $want" || { echo "MISSING: $want"; fail=1; }; done
if [ "${PART:-1}" = 5 ]; then # the files: one player, their game, no guest game, and never the password
  grep -q "^player=1,Leo,[0-9a-f]\{32\},[0-9a-f]\{64\}$" "$SAVE/players.txt" && [ -s "$SAVE/player-1.txt" ] && [ ! -e "$SAVE/save.txt" ] && echo "ok: the files" || { echo "The files are not right:"; ls "$SAVE"; fail=1; }
fi
[ -n "${SPOKEN_COPY:-}" ] && cp "$LOG" "$SPOKEN_COPY"
[ $fail = 0 ] && echo "Animal Showz check, part $P, passed." || { echo "Animal Showz check, part $P, failed. Game output:"; tail -20 "$T/game.log"; }
exit $fail
