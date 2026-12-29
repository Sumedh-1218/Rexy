"""One local engine per child. JSON lines only on stdout, no transcript logs."""
import base64
import contextlib
import io
import json
import math
import os
from pathlib import Path
import sys
import wave

ROOT = Path(__file__).resolve().parents[3]
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                  DO_NOT_TRACK="1", WANDB_MODE="disabled", OMP_NUM_THREADS="4")


def wav_bytes(pcm, rate):
    if not pcm or len(pcm) > 4_000_000:
        raise ValueError("Invalid audio length")
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", ""))
        f.writeframes(pcm)
    return out.getvalue()


def wav(pcm, rate):
    return base64.b64encode(wav_bytes(pcm, rate)).decode("ascii")


def decode(raw, rate):
    """Decode up to 30 seconds of a local recording to mono PCM in memory."""
    import av

    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("Recording too large")
    pcm = bytearray()
    convert = av.AudioResampler(format="s16", layout="mono", rate=rate)
    with av.open(io.BytesIO(raw), options={"protocol_whitelist": "pipe", "format_whitelist":
                 "wav,mp3,flac,ogg,aac,mov,matroska,aiff,asf"}) as source:
        for frame in source.decode(audio=0):
            for block in convert.resample(frame):
                pcm.extend(bytes(block.planes[0])[:block.samples * 2])
            if len(pcm) >= rate * 60:
                break
        for block in convert.resample(None):
            pcm.extend(bytes(block.planes[0])[:block.samples * 2])
    return bytes(pcm[:rate * 60])


def load(name):
    if name in ("piper", "tiny", "base", "small"):
        try:
            import onnxruntime as ort
        except ImportError:
            pass
        else:
            ort.disable_telemetry_events()
    import numpy as np
    folder = ROOT / "data" / name
    if name in ("base", "tiny", "small"):
        from faster_whisper import WhisperModel
        model = WhisperModel(str(folder), device="cpu", compute_type="int8",
                             cpu_threads=4, local_files_only=True)

        def transcribe(q):
            # Both microphone and reference audio enter Whisper as 16 kHz samples.
            pcm = decode(base64.b64decode(q["reference"]), 16000) if "reference" in q else base64.b64decode(q["pcm"])
            samples = np.frombuffer(pcm, dtype="<i2").astype("float32") / 32768
            segments, _ = model.transcribe(samples, language=q["language"], beam_size=1,
                                           condition_on_previous_text=False, without_timestamps=True,
                                           hotwords="Rexy", temperature=0)
            kept=[s for s in segments if s.no_speech_prob < .85]
            text="".join(s.text for s in kept).strip()[:1000]
            if q.get("details"):
                scores=[math.exp(min(0.,s.avg_logprob))*(1.-s.no_speech_prob) for s in kept]
                return dict(text=text,confidence=round(sum(scores)/len(scores),3) if scores else None)
            return text
        return transcribe

    if name == "piper":
        from piper import PiperVoice
        from piper.config import SynthesisConfig
        model = PiperVoice.load(str(folder / "en_US-lessac-medium.onnx"))

        def speak(q):
            config = SynthesisConfig(length_scale=1 / q["rate"])
            return wav(b"".join(c.audio_int16_bytes for c in model.synthesize(q["text"], config)),
                       model.config.sample_rate)
        return speak

    import torch
    torch.set_num_threads(4)
    if name == "kokoro":
        from kokoro import KModel
        from misaki.espeak import EspeakFallback
        from types import SimpleNamespace
        model = KModel(repo_id="hexgrad/Kokoro-82M", config=str(folder / "config.json"),
                       model=str(folder / "kokoro-v1_0.pth")).eval()
        pack = torch.load(folder / "af_heart.pt", map_location="cpu", weights_only=True)
        phonemes = EspeakFallback(british=False)

        def render(q):
            sounds, _ = phonemes(SimpleNamespace(text=q["text"]))
            return model(sounds, pack[min(len(sounds), len(pack))-1], speed=q["rate"]).numpy()
    elif name == "f5tts":
        from importlib.resources import files
        from omegaconf import OmegaConf
        from torchaudio.transforms import GriffinLim, MelScale
        from f5_tts.model import DiT
        from f5_tts.infer.utils_infer import load_model, infer_batch_process
        cfg = OmegaConf.load(str(files("f5_tts") / "configs" / "F5TTS_v1_Base.yaml"))
        model = load_model(DiT, cfg.model.arch, str(folder / "model_1250000.safetensors"),
                           vocab_file=str(folder / "vocab.txt"), device="cpu")

        # Invert F5's log-magnitude mel features locally. The upstream neural
        # vocoder checkpoint is outside the master specification's allowlist.
        class Decoder:
            inverse = torch.linalg.pinv(MelScale(n_mels=100, sample_rate=24000, n_stft=513).fb.T)
            reconstruct = GriffinLim(n_fft=1024, hop_length=256, power=1, n_iter=32)

            def decode(self, mel):
                return self.reconstruct((self.inverse @ mel.exp()).clamp_min(0))

        def render(q):
            with wave.open(io.BytesIO(base64.b64decode(q["reference"]))) as f:
                audio = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype("float32") / 32768
                sr = f.getframerate()
            result = infer_batch_process((torch.from_numpy(audio)[None], sr), q["script"],
                                         [q["text"]], model, Decoder(), device="cpu",
                                         nfe_step=16, speed=q["rate"], progress=None)
            return next(result)[0]
    else:
        raise ValueError("Unknown worker")

    def synth(q):
        audio = np.asarray(render(q))
        if not np.isfinite(audio).all() or np.max(np.abs(audio)) < 1e-5:
            raise ValueError("Invalid output")
        return wav((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes(), 24000)
    return synth


if __name__ == "__main__":
    if sys.argv[1] == "normalize":
        source = sys.stdin.buffer.read(32 * 1024 * 1024 + 1)
        sys.stdout.buffer.write(wav_bytes(decode(source, 24000), 24000))
        raise SystemExit
    engine = None
    for line in sys.stdin.buffer:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                engine = engine or load(sys.argv[1])
                request = json.loads(line)
                result = engine(request) if request else "ready"
            response = {"value": result}
        except Exception as error:
            detail = type(error).__name__
            if isinstance(error, ModuleNotFoundError):
                detail += ": " + str(error.name)
            response = {"error": detail}
        print(json.dumps(response, ensure_ascii=True), flush=True)
