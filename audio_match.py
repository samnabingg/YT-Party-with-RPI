import numpy as np
from scipy import signal, ndimage
import sounddevice as sd

FS = 11025
FAN_OUT = 5        # pair each anchor with the next 5 peaks
MAX_DT = 64        # ...but only if they're at most 64 frames (~3 s) later


def record(seconds):
    # find the USB mic (same as record_test.py)
    index = None
    for i, d in enumerate(sd.query_devices()):
        if "USB" in d["name"] and d["max_input_channels"] > 0:
            index = i
            device = d
            break
    if index is None:
        raise RuntimeError("No USB microphone found. Is the webcam plugged in?")

    rate = int(device["default_samplerate"])
    frames = int(seconds * rate)
    audio = sd.rec(frames, samplerate=rate, channels=1, device=index, dtype="float32")
    sd.wait()
    return audio, rate          # return instead of saving to a file


def prepare(x, rate):
    # mono float32, resampled to FS (same as peaks_test.py)
    x = np.asarray(x).astype(np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    x = signal.resample_poly(x, FS, rate)
    return x


def peaks(x):
    # spectrogram -> log -> local maxima in the loudest 10% (same as peaks_test.py)
    f, t, S = signal.spectrogram(x, fs=FS, nperseg=1024, noverlap=512)
    S = np.log(S + 1e-10)
    local = ndimage.maximum_filter(S, size=(20, 10))
    threshold = np.percentile(S, 90)
    mask = (S == local) & (S > threshold)
    mask[f < 100, :] = False            # ignore rumble below 100 Hz
    freq_idx, time_idx = np.nonzero(mask)
    # list of (time, freq) bin numbers, sorted by time
    return sorted(zip(time_idx.tolist(), freq_idx.tolist()))


def hashes(pk):
    out = []
    for i, (t1, f1) in enumerate(pk):               # each peak is an anchor
        for (t2, f2) in pk[i + 1 : i + 1 + FAN_OUT]:  # pair with the next few peaks
            dt = t2 - t1
            if 0 < dt <= MAX_DT:
                out.append(((f1, f2, dt), t1))
    return out


import os, pickle, sys
from collections import Counter

DB_PATH = "songs.pkl"


def load_db():
    # read the saved hashes, or start with an empty dictionary
    if os.path.exists(DB_PATH):
        with open(DB_PATH, "rb") as f:
            return pickle.load(f)
    return {}


def save_db(db):
    with open(DB_PATH, "wb") as f:
        pickle.dump(db, f)


def enroll(name, seconds):
    print(f"Recording {seconds} s - press play on '{name}' NOW!")
    audio, rate = record(seconds)
    h = hashes(peaks(prepare(audio, rate)))
    db = load_db()
    # store every hash -> list of (song, time it happened in the song)
    for hash_, t in h:
        db.setdefault(hash_, []).append((name, t))
    save_db(db)
    print(f"Enrolled '{name}' with {len(h)} hashes")


def match(x):
    """x = prepared audio. Returns (best_song_name, score)."""
    db = load_db()
    votes = Counter()
    # every matching hash votes for (song, time offset)
    for hash_, t_clip in hashes(peaks(x)):
        for song, t_song in db.get(hash_, []):
            votes[(song, t_song - t_clip)] += 1
    if not votes:
        return (None, 0)
    (song, offset), count = votes.most_common(1)[0]
    return (song, count)


if __name__ == "__main__":
    # usage:
    #   python3 audio_match.py enroll "Last Christmas" 290
    #   python3 audio_match.py test
    cmd = sys.argv[1] if len(sys.argv) > 1 else "test"
    if cmd == "enroll":
        enroll(sys.argv[2], int(sys.argv[3]))
    else:
        print("Listening for 7 s...")
        audio, rate = record(7)
        song, score = match(prepare(audio, rate))
        print(f"best match: {song}   score: {score}")
