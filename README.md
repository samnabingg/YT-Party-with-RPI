# YT Party: detecting a YouTube song with eBPF on a Raspberry Pi

When someone on the network plays **"Last Christmas" by Wham!** on YouTube, the Pi notices, flashes an LED, takes a photo with the webcam and shows a "party mode" page on a small web dashboard.

Detection is split into two steps:

1. **Network (eBPF):** two small eBPF programs in the kernel watch the Pi's Wi-Fi interface and work out which phone is streaming a YouTube video.
2. **Audio:** YouTube traffic is encrypted, so the network can't tell *which* video is playing. When the network says "YouTube is playing", the Pi records 7 seconds from the webcam microphone and compares it against a stored fingerprint of the song.

Demo video: https://drive.google.com/file/d/1BOIjghrlRaEak7TldqL-wbSlOdBzLUmG/view?usp=sharing 

---

## How it fits together

```
 Internet -- router --(ethernet)-- Raspberry Pi --(Wi-Fi hotspot "YTParty")-- phone
                                        |
                       wlan0: two eBPF programs (TC hooks)
                         ingress: DNS questions from the phone
                         egress:  bytes sent to the phone
                                        |
                                   netwatch.py   "10.42.0.155 is streaming YouTube"
                                        |
                                    party.py ---- record 7 s ----> audio_match.py
                                        |  <--- ("Last Christmas", score 28)
                                        v
                 score >= 12: LED flashes, webcam photo, dashboard shows the party
```

The Pi runs its own Wi-Fi hotspot (`hotspot.sh`, using NetworkManager) and gets internet over ethernet. On a normal home network the phone talks to the router directly and its packets never pass through the Pi, so eBPF would have nothing to see. With the hotspot, every packet from the phone goes through `wlan0`.

---

## The eBPF part

All kernel code is in `yt_sniffer.c`. It is compiled and loaded at runtime with BCC from `netwatch.py`, and attached with `tc` (a `clsact` qdisc) to `wlan0`.

### 1. `dns_ingress`: which phone is asking for YouTube (TC ingress)

HTTPS hides the video itself, but before connecting the phone asks DNS where the server is, e.g. `rr3---sn-n4v7snls.googlevideo.com`. On the hotspot that question goes to the Pi as plain UDP on port 53, so it passes the ingress hook.

The program:
- checks the packet is IPv4 and UDP with destination port 53,
- reads the IP header length (`ihl * 4`) instead of assuming 20 bytes,
- skips the 8-byte UDP header and 12-byte DNS header,
- copies the query name byte by byte (at most 128 bytes) into an event,
- sends the event to user space with a **perf buffer** (`BPF_PERF_OUTPUT`).

Python decodes the name (DNS stores `www.youtube.com` as `\x03www\x07youtube\x03com\x00`) and records the time whenever a phone looks up a `googlevideo.com` name. That domain serves the actual video data, while `youtube.com` and `ytimg.com` only mean the app is open.

### 2. `count_bytes`: how much each phone is downloading (TC egress)

Video data flows from the internet through the Pi to the phone, which means out of `wlan0`. This program reads the destination IP of every IPv4 packet and adds the packet size to a **hash map** (`BPF_HASH`, phone IP to bytes). Python reads the map once a second and turns it into MB/s per phone.

### Map vs perf buffer

I used both on purpose. The byte counts are **state** that Python reads whenever it wants, so they fit a map. DNS lookups are **events** where each one matters, so they fit a perf buffer.

### Keeping the verifier happy

- Every packet read goes through `bpf_skb_load_bytes()`, which checks the bounds, and every return value is checked.
- The map lookup result is checked for `NULL` before use.
- The loop that copies the DNS name has a fixed limit (`QNAME_LEN`), so the verifier can prove it ends.
- The event struct is zero-initialised (`= {}`) before it is sent to user space.
- Counting uses `__sync_fetch_and_add` because packets can be processed on several CPU cores at once.
- Both programs always return `TC_ACT_OK`: they only observe and never drop traffic.

### "Is YouTube playing?"

`netwatch.py` says a phone is playing YouTube when **both** of these are true:
- it looked up a `googlevideo.com` name in the last 300 s, and
- it downloaded more than 0.1 MB/s at some point in the last 30 s.

---

## The audio part (`audio_match.py`)

This is a small Shazam-style fingerprint:

1. Resample to 11025 Hz and make a spectrogram (1024-sample windows).
2. Keep the local maxima in the loudest 10% of the spectrogram, ignoring everything below 100 Hz (hum).
3. Pair each peak with the next 5 peaks into hashes of `(freq1, freq2, time gap)`.
4. To match, every hash in the 7 s clip that exists in the stored song votes for the offset `t_song - t_clip`. The real song gives many votes for the **same** offset; random sound gives scattered votes. The score is the highest vote count.

I enrolled the song by playing it from my phone next to the webcam for 290 s, so the stored fingerprint went through the same speaker, room and mic as the live detection.

---

## Results

| Test | Score |
|---|---|
| "Last Christmas" near the webcam | 28 to 68 (depends on distance and volume) |
| a different song | 1 |
| silence | 1 |
| threshold used | 12 |

In the final run the first 7 s clip scored 4 (below the threshold, so it was ignored) and the second scored 28, which triggered the party. The LED flashed, a photo was saved and the dashboard switched to party mode. After the 60 s cooldown it triggered again while the song was still playing.

---

## Problems I ran into

- **False positive from other apps.** While testing I switched from YouTube to TikTok, and later Instagram, and netwatch kept saying "PLAYING YOUTUBE". The byte counter is per phone, not per app, and the `googlevideo` lookup was still within the 300 s window. I kept the network check as a cheap first filter and let the microphone make the final decision; other apps don't play the song, so nothing triggers. A better network-only fix would count bytes per (phone, server IP) and only count servers that `googlevideo.com` resolved to.
- **YouTube downloads in bursts.** It buffers ahead and then stops downloading. In one test the program didn't listen for almost a minute while the song was playing, because the rate had dropped to 0. I added a 30 s "hold" after the last burst.
- **The first clip can miss the song**, for example if an ad is playing or the phone is too far from the mic. Low scores are ignored and the Pi just listens again.

## Limitations

- **Encrypted DNS** (DoH/DoT) would hide the names. In my logs the iPhone checked whether the resolver supports it (`_dns.resolver.arpa`, `doh.att.net`); the Pi's resolver doesn't, so it fell back to normal DNS.
- **DNS caching:** a phone that already knows the address doesn't ask again. The 300 s window covers part of this.
- **Phones must be on the Pi's hotspot.** Devices that talk to the router directly are invisible.
- The song has to be audible in the room. Headphones or earbuds won't trigger it.

---

## Hardware

Raspberry Pi 3B (CanaKit), Logitech C270 webcam (camera + microphone), LED, HC-SR04 ultrasonic sensor, breadboard.

| Part | Pi pin |
|---|---|
| LED (through a resistor) | GPIO17 (pin 11), GND (pin 9) |
| HC-SR04 VCC | 5V (pin 2) |
| HC-SR04 Trig | GPIO23 (pin 16) |
| HC-SR04 Echo | GPIO24 (pin 18) through a 1 kΩ / 2 kΩ voltage divider |
| HC-SR04 GND | GND (pin 6), divider to GND (pin 20) |

The HC-SR04 echo pin outputs 5 V and the Pi's GPIO pins take at most 3.3 V, so the echo goes through a voltage divider (1 kΩ on top, two 1 kΩ in series below), giving about 3.3 V. If someone is standing within 80 cm during a party, the dashboard adds an extra message.

Photos: `docs/wiring-pi.jpg`, `docs/wiring-breadboard.jpg`

---

## Running it

```bash
./setup.sh                                          # packages: BCC, kernel headers, numpy/scipy, flask, gpiozero ...
./hotspot.sh YTParty <password>                     # Pi becomes a hotspot on wlan0, internet via eth0
python3 audio_match.py enroll "Last Christmas" 290  # play the song next to the webcam once
python3 audio_match.py test                         # check: song scores high, other audio about 1
sudo python3 party.py                               # sudo is needed to load eBPF and change tc
```

Dashboard: `http://10.42.0.1:5000` from the hotspot, or `http://<pi-ip>:5000` from the home network.
Settings (pins, threshold, cooldown, messages) are in `config.json`. `yt-party.service` can start it at boot.

## Files

| File | What it does |
|---|---|
| `yt_sniffer.c` | the two eBPF programs (DNS on ingress, bytes on egress) |
| `netwatch.py` | loads and attaches the eBPF programs, decodes DNS names, decides who is playing YouTube |
| `audio_match.py` | records from the webcam mic, fingerprints audio, enrolls and matches songs |
| `hardware.py` | LED, distance sensor and webcam photo |
| `party.py` | main loop that ties everything together, plus the Flask dashboard server |
| `dashboard.html` | dashboard page, polls `/api/status` every 2 s |
| `config.json` | settings |
| `setup.sh`, `hotspot.sh`, `yt-party.service` | install, hotspot and autostart |
| `experiments/` | the smaller programs I built on the way: LED/camera/sensor tests, a packet counter (`count.c`), bytes per phone (`bytes.c`), DNS logger (`dns.c`), recording and spectrogram tests |
