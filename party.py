import json, time
from hardware import Hardware
from netwatch import NetWatch
import audio_match as am
import threading, logging
from flask import Flask, jsonify, send_from_directory

logging.getLogger("werkzeug").setLevel(logging.ERROR)   # hide the "GET /api/status" lines

# Shared state: the main loop WRITES it, Flask READS it
state = {
    "status": "idle",      # "idle", "youtube", "listening" or "party"
    "playing": [],         # IPs currently playing YouTube
    "song": None,
    "score": 0,
    "message": "",
    "photo": None,         # filename of the latest snapshot
    "updated": "",         # time of the last change, e.g. "15:30:12"
}

def set_state(**changes):
    state.update(changes)
    state["updated"] = time.strftime("%H:%M:%S")

app = Flask(__name__)

@app.route("/")
def page():
    return send_from_directory(".", "dashboard.html")

@app.route("/api/status")
def status():
    return jsonify(state)

@app.route("/photo/<name>")
def photo(name):
    # send_from_directory refuses names like "../../etc/passwd", so this is safe
    return send_from_directory(".", name)

# Start the web server in the background
threading.Thread(target=app.run,
                 kwargs={"host": "0.0.0.0", "port": 5000},
                 daemon=True).start()

# 1. Settings
with open("config.json") as f:
    cfg = json.load(f)

# 2. Start the parts
hw = Hardware(led_pin=cfg["led_pin"], trig_pin=cfg["trig_pin"], echo_pin=cfg["echo_pin"])
nw = NetWatch(iface=cfg["ap_iface"], window=cfg["youtube_window_s"])

last_trigger = 0          # time of the last celebration
next_check = time.time() + 1
print("yt-party is running... Ctrl+C to stop")

try:
    while True:
        nw.poll()
        if time.time() < next_check:
            continue
        next_check = time.time() + 1

        # is anyone playing YouTube right now? (call every second so the byte rates stay right)
        players = nw.playing()

        # did we just celebrate? leave the "party" status alone during the cooldown
        if time.time() - last_trigger < cfg["cooldown_s"]:
            continue

        if not players:
            set_state(status="idle", playing=[])
            continue

        set_state(status="youtube", playing=[ip for ip, rate in players])

        # listen
        ip, mbps = players[0]
        set_state(status="listening")
        print(f"▶ {ip} is playing YouTube ({mbps:.1f} MB/s) - listening for {cfg['chunk_s']} s...")
        audio, rate = am.record(cfg["chunk_s"])
        song, score = am.match(am.prepare(audio, rate))
        set_state(song=song, score=score)      # show every attempt, not only matches
        print(f"   heard: {song}   score: {score}   loudness: {abs(audio).max():.2f}")

        # is it the song? then celebrate!
        if song is not None and score >= cfg["match_threshold"]:
            template = cfg["messages"].get(song, cfg["messages"]["default"])
            message = template.format(song=song)
            print(message)
            hw.flash()
            filename = hw.snapshot()
            print(f"   photo: {filename}")
            if hw.distance_cm() < cfg["near_cm"]:
                print(cfg["near_message"])
                message = message + "  " + cfg["near_message"]
            last_trigger = time.time()
            set_state(status="party", message=message, photo=filename)
        else:
            set_state(status="youtube")

except KeyboardInterrupt:
    pass
finally:
    nw.close()
    print("bye")
