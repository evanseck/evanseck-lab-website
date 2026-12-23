"""
Voiceover for the research videos. Each video folder has a story.json: one list of sentences per scene,
in plain words, saying only what the paper says.

    python3 tools/video/narrate.py get-voice DIR                           # once: downloads the voice into DIR
    python3 tools/video/narrate.py speak tools/video/organic --voice DIR   # speaks story.json
    python3 tools/video/organic/org.py                                     # draws the scenes, timed to the voice, adds the sound

speak needs Piper (pip install --break-system-packages piper-tts) and the voice en_US-ryan-high, which
get-voice takes from Piper's own GitHub release (the same file as on huggingface.co/rhasspy/piper-voices).
The voice is for non-commercial use with credit (its model card says CC BY-NC-SA, the RyanSpeech paper
CC BY-NC-ND): credit it in the last scene, and never put the voice files in this repository.
It writes voice/scene<n>.wav (not in the repository) and cues.json (when each sentence starts and ends).
The scripts take their timing from cues.json, so stills can be drawn without the voice.
"""
import json
import os
import subprocess
import sys
import wave

PAUSE = 0.42          # seconds between sentences
RATE = 1.04           # above 1: slower
CREDIT = ("Narration: our plain-language summary of the paper, AI-generated voice (Piper, \u201cryan\u201d; "
          "RyanSpeech corpus, Zandie et al., 2021).")


VOICE_URL = "https://github.com/rhasspy/piper/releases/download/v0.0.2/voice-en-us-ryan-high.tar.gz"
VOICE_SHA256 = "b3990d7606e183ec8dbfba70a4607074f162de1a0c412e0180d1ff60bb154eca"


def get_voice(folder):
    """Download the voice (about 105 MB) and check that it is the one the other videos use."""
    import hashlib
    import tarfile
    os.makedirs(folder, exist_ok=True)
    pack = os.path.join(folder, "voice.tar.gz")
    subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", pack, VOICE_URL], check=True)
    with tarfile.open(pack) as t:
        for m in t.getmembers():
            if m.isfile() and m.name.endswith((".onnx", ".onnx.json")):
                name = "en_US-ryan-high.onnx" + (".json" if m.name.endswith(".json") else "")
                with open(os.path.join(folder, name), "wb") as f:
                    f.write(t.extractfile(m).read())
    os.remove(pack)
    got = hashlib.sha256(open(os.path.join(folder, "en_US-ryan-high.onnx"), "rb").read()).hexdigest()
    if got != VOICE_SHA256:
        sys.exit("This is not the expected voice file; do not use it.")
    print("Voice ready in", folder)


def speak(folder, voice_dir):
    import numpy as np
    from piper import PiperVoice, SynthesisConfig
    voice = PiperVoice.load(os.path.join(voice_dir, "en_US-ryan-high.onnx"))
    cfg = SynthesisConfig(length_scale=RATE)
    os.makedirs(os.path.join(folder, "voice"), exist_ok=True)
    cues = {}
    for i, sentences in enumerate(json.load(open(os.path.join(folder, "story.json"), encoding="utf-8")), 1):
        parts, t, marks = [], 0.0, []
        for s in sentences:
            chunks = list(voice.synthesize(s, syn_config=cfg))
            sr = chunks[0].sample_rate
            x = np.concatenate([c.audio_float_array for c in chunks])
            loud = np.where(abs(x) > 0.012)[0]
            x = x[max(loud[0] - 400, 0):loud[-1] + 1200]
            marks.append([round(t, 2), round(t + len(x) / sr, 2)])
            parts += [x, np.zeros(int(PAUSE * sr))]
            t += len(x) / sr + PAUSE
            print(i, marks[-1], s, "\n     ", "".join("".join(p) for p in voice.phonemize(s)))
        a = np.concatenate(parts[:-1])
        with wave.open(os.path.join(folder, "voice", f"scene{i}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(a, -1, 1) * 32000).astype(np.int16).tobytes())
        cues[str(i)] = marks
    json.dump(cues, open(os.path.join(folder, "cues.json"), "w"))


class Timing:
    """When things happen in each scene (1, 2, ...), in seconds from the start of that scene."""
    def __init__(self, folder, start=0.7, tail=1.1, credits=9.0, lead=2.0, starts=None, hold=None):
        self.folder = folder
        self.cues = {int(k): v for k, v in json.load(open(os.path.join(folder, "cues.json"))).items()}
        self.start = {i: (starts or {}).get(i, start) for i in self.cues}
        last = max(self.cues)
        # hold: extra seconds at the end of a scene, for quotations that take longer to read
        self.end = {i: self.start[i] + c[-1][1] + tail + (hold or {}).get(i, 0) for i, c in self.cues.items()}
        self.credits = self.start[last] + self.cues[last][-1][1] - lead      # the credits come in as the voice ends
        self.end[last] = self.credits + credits
        self.end = {i: round(v * 30) / 30 for i, v in self.end.items()}

    def at(self, scene, sentence):
        """When the voice reaches this sentence (1 = the first)."""
        return self.start[scene] + self.cues[scene][sentence - 1][0]

    def before(self, scene):
        """How long the video has run when this scene starts."""
        return sum(self.end[i] for i in range(1, scene))

    def add_sound(self, silent, out):
        """Lay the voice under the finished, silent video."""
        import numpy as np
        sr = 22050
        a = np.zeros(int(sum(self.end.values()) * sr) + 1)
        for i in self.cues:
            with wave.open(os.path.join(self.folder, "voice", f"scene{i}.wav")) as w:
                assert w.getframerate() == sr
                x = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768
            k = int((self.before(i) + self.start[i]) * sr)
            assert k + len(x) <= int((self.before(i) + self.end[i]) * sr), f"scene {i}: the voice is longer than the scene"
            a[k:k + len(x)] += x
        track = os.path.join(self.folder, "voice", "all.wav")
        with wave.open(track, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", track, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "48000", "-ac", "2", "-c:a", "aac",
                        "-b:a", "128k", "-movflags", "+faststart", out], check=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "get-voice":
        get_voice(sys.argv[2])
        sys.exit()
    if len(sys.argv) < 5 or sys.argv[1] != "speak" or sys.argv[3] != "--voice":
        sys.exit(__doc__)
    speak(sys.argv[2], sys.argv[4])
