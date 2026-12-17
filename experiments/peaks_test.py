import numpy as np
from scipy import signal, ndimage
from scipy.io import wavfile

FS = 11025          # the sample rate we analyse at

rate, x = wavfile.read("test1.wav")
x = x.astype(np.float32)
if x.ndim > 1:                  # if stereo, average down to mono
    x = x.mean(axis=1)
print(f"loaded {len(x)} samples at {rate} Hz")


x = signal.resample_poly(x, FS, rate)
# TODO 1: resample from `rate` to FS.
#         hint: signal.resample_poly(x, up, down) - what should up and down be?
f, t, S = signal.spectrogram(x, fs=FS, nperseg=1024, noverlap=512)
print(S.shape)
# TODO 2: make the spectrogram:
#         f, t, S = signal.spectrogram(x, fs=FS, nperseg=1024, noverlap=512)
#         then print S.shape. Which number is frequency bins and which is time frames?
S = np.log(S+1e-10)
# TODO 3: take the log of S:  S = np.log(S + 1e-10)
#         (why the + 1e-10? what is log(0)?)
local = ndimage.maximum_filter(S, size=(20, 10))
threshold = np.percentile(S, 90)
mask = (S == local) & (S > threshold)
freq_idx, time_idx = np.nonzero(mask)
print(f"found {len(freq_idx)} peaks")
print(f"first 5 peak pitches (Hz): {f[freq_idx][:5]}")
# TODO 4: find the peaks:
#   - local = ndimage.maximum_filter(S, size=(20, 10))
#   - mask = (S == local) & (S > some threshold)
#     try threshold = np.percentile(S, 90)  -> only the loudest 10% can be peaks
#   - freq_idx, time_idx = np.nonzero(mask)   -> the positions of the True values
#   - print how many peaks you found, and the first few (freq in Hz = f[freq_idx])
