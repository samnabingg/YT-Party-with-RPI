import sounddevice as sd
from scipy.io import wavfile

SECONDS = 5

# 1. Find the webcam mic: name contains "USB" and it can record (input channels > 0)
index = None
for i, d in enumerate(sd.query_devices()):
    if "USB" in d["name"] and d["max_input_channels"] > 0:
        index = i          # its position in the list (sd.rec needs this)
        device = d         # its details (name, sample rate...)
        break

if index is None:
    print("No USB microphone found. Is the webcam plugged in?")
    raise SystemExit

# 2. Its sample rate = how many measurements per second
rate = int(device["default_samplerate"])
print(f"Using: {device['name']} (device {index}) at {rate} Hz")

# 3. Record. frames = total number of samples = seconds x samples per second
frames = SECONDS * rate
print(f"Recording {SECONDS} seconds... play some music near the webcam!")
audio = sd.rec(frames, samplerate=rate, channels=1, device=index, dtype="float32")
sd.wait()            # sd.rec records in the background; wait until it's done

# 4. Save it as a WAV file
wavfile.write("test1.wav", rate, audio)

# 5. How loud was it? Near 0 = silence, 0.1-1.0 = it heard something
loudness = abs(audio).max()
print(f"Saved test1.wav  |  loudness: {loudness:.3f}")
