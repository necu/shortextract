"""Transcription worker: runs in its own process so the main tool keeps little RAM.

Usage: python _transcribe_worker.py <audio.wav> <outdir> [language] [model]
Writes transcript.txt / transcript.srt / transcript.json into outdir.
Exits 0 on success, 2 if Whisper could not run.
"""
import json
import os
import sys
import time
import wave
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")


def fmt(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def main():
    wav_path, outdir = sys.argv[1], Path(sys.argv[2])
    language = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "auto" else None
    wanted = sys.argv[4] if len(sys.argv) > 4 else "base"

    import numpy as np
    from faster_whisper import WhisperModel

    with wave.open(wav_path, "rb") as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

    model = None
    names = [wanted] + ([m for m in ("base", "tiny") if m != wanted])
    for attempt in range(6):
        for name in names:
            try:
                model = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=2)
                break
            except Exception as e:
                print(f"  whisper '{name}' load attempt {attempt + 1} failed: {e}", flush=True)
        if model is not None:
            break
        time.sleep(5)
    if model is None:
        sys.exit(2)

    segments, info = model.transcribe(pcm, language=language, beam_size=1, condition_on_previous_text=True)
    segs = []
    for s in segments:
        text = s.text.strip()
        if text:
            segs.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": text})

    srt_lines = []
    for i, s in enumerate(segs, 1):
        srt_lines += [str(i), f"{fmt(s['start'])} --> {fmt(s['end'])}", s["text"], ""]
    (outdir / "transcript.srt").write_text("\n".join(srt_lines), encoding="utf-8")
    (outdir / "transcript.txt").write_text(
        "\n".join(f"[{s['start']:6.1f}s] {s['text']}" for s in segs), encoding="utf-8"
    )
    (outdir / "transcript.json").write_text(
        json.dumps({"language": info.language,
                    "language_probability": round(info.language_probability, 3),
                    "segments": segs}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"OK {info.language} {len(segs)}", flush=True)


if __name__ == "__main__":
    main()
