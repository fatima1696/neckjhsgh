import argparse
import asyncio
import difflib
import json
import os
import re
import subprocess
import wave
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SR = 44100


def fmt_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def norm_tok(s: str) -> str:
    return re.sub(r"[^a-z0-9áéíóúüñ%]+", "", s.lower())


def get_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


async def synth_edge_tts(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> bool:
    try:
        import edge_tts
        comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch)
        await comm.save(str(out_mp3))
        return out_mp3.exists() and out_mp3.stat().st_size > 2000
    except Exception as exc:
        print(f"[tts] edge-tts failed ({exc}), trying fallback...")
        return False


def synth_fallback_tts(text: str, lang: str, out_mp3: Path) -> bool:
    try:
        from gtts import gTTS
        tts = gTTS(text=text, lang=lang)
        tts.save(str(out_mp3))
        return out_mp3.exists() and out_mp3.stat().st_size > 1000
    except Exception as exc:
        print(f"[tts] gTTS failed ({exc}), using espeak-ng...")
    wav_tmp = out_mp3.with_suffix(".espeak.wav")
    subprocess.run(["espeak-ng", "-v", lang, "-w", str(wav_tmp), text], check=True)
    subprocess.run(["ffmpeg", "-y", "-i", str(wav_tmp), "-b:a", "192k", str(out_mp3)], check=True)
    wav_tmp.unlink(missing_ok=True)
    return True


def trim_and_to_wav(src_mp3: Path, dst_wav: Path):
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(src_mp3),
            "-af", "silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:stop_duration=0.18:stop_threshold=-45dB",
            "-ar", str(SR), "-ac", "2",
            str(dst_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def write_wav(path: Path, stereo: np.ndarray):
    stereo = np.clip(stereo, -0.98, 0.98)
    pcm = (stereo * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def to_stereo(m: np.ndarray) -> np.ndarray:
    return np.stack([m, m], axis=1)


def synth_sfx_stems(sfx_dir: Path, total_dur: float):
    sfx_dir.mkdir(parents=True, exist_ok=True)

    # 1. Warm dark documentary ambient bed
    n = int((total_dur + 0.5) * SR)
    t = np.linspace(0, total_dur + 0.5, n, endpoint=False)
    bed = (
        0.15 * np.sin(2 * np.pi * 110.0 * t) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.06 * t))
        + 0.10 * np.sin(2 * np.pi * 164.81 * t) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.09 * t + 1.1))
        + 0.06 * np.sin(2 * np.pi * 220.0 * t)
    )
    fade_in = np.minimum(1.0, t / 1.0)
    fade_out = np.minimum(1.0, np.maximum(0.0, (total_dur + 0.5 - t) / 1.6))
    write_wav(sfx_dir / "ambient_bed.wav", to_stereo(bed * fade_in * fade_out * 0.44))

    # 2. Crisp neck crack transient
    dur = 0.26
    t = np.linspace(0, dur, int(dur * SR), endpoint=False)
    rng = np.random.default_rng(101)
    crack = np.sin(2 * np.pi * (1480 * np.exp(-40 * t) + 165) * t) * np.exp(-42 * t) * 0.85
    crack += rng.normal(0, 0.42, len(t)) * np.exp(-72 * t)
    write_wav(sfx_dir / "neck_crack.wav", to_stereo(crack))

    # 3. Arterial blood-flow whoosh
    dur = 0.52
    t = np.linspace(0, dur, int(dur * SR), endpoint=False)
    env = np.sin(np.pi * t / dur) ** 1.4
    phase = 2 * np.pi * (170 * t + 0.5 * (640 - 170) * (t ** 2) / dur)
    noise = np.random.default_rng(202).normal(0, 0.16, len(t))
    write_wav(sfx_dir / "artery_whoosh.wav", to_stereo((0.36 * np.sin(phase) + noise) * env * 0.68))

    # 4. Lub-dub heartbeat pulse
    dur = 1.05
    t = np.linspace(0, dur, int(dur * SR), endpoint=False)
    hb = np.zeros_like(t)
    for beat_t in [0.06, 0.26, 0.64, 0.82]:
        dt = t - beat_t
        m = (dt >= 0) & (dt < 0.14)
        hb[m] += np.sin(2 * np.pi * (78 * np.exp(-9 * dt[m]) + 36) * dt[m]) * np.exp(-24 * dt[m]) * 0.88
    write_wav(sfx_dir / "heartbeat.wav", to_stereo(hb))

    # 5. Deep clot occlusion thud
    dur = 0.45
    t = np.linspace(0, dur, int(dur * SR), endpoint=False)
    thud = np.sin(2 * np.pi * (130 * np.exp(-12 * t) + 42) * t) * np.exp(-10 * t) * 0.86
    write_wav(sfx_dir / "clot_thud.wav", to_stereo(thud))

    # 6. Medical alert ping
    dur = 0.36
    t = np.linspace(0, dur, int(dur * SR), endpoint=False)
    ping = (0.55 * np.sin(2 * np.pi * 880 * t) + 0.35 * np.sin(2 * np.pi * 1318.5 * t)) * np.exp(-10.5 * t) * 0.45
    write_wav(sfx_dir / "alert_ping.wav", to_stereo(ping))

    # 7. Soft calm chime
    dur = 0.85
    t = np.linspace(0, dur, int(dur * SR), endpoint=False)
    chime = (0.45 * np.sin(2 * np.pi * 440 * t) + 0.30 * np.sin(2 * np.pi * 659.25 * t)) * np.exp(-4.0 * t) * 0.30
    write_wav(sfx_dir / "soft_chime.wav", to_stereo(chime))


def align_words(whisper_words, script_text: str, clip_offset: float, clip_dur: float):
    ref_tokens = script_text.strip().split()
    if not ref_tokens:
        return []
    if not whisper_words:
        step = clip_dur / len(ref_tokens)
        return [
            {"text": tok, "start": round(clip_offset + k * step, 3), "end": round(clip_offset + (k + 1) * step, 3)}
            for k, tok in enumerate(ref_tokens)
        ]

    w_norm = [norm_tok(w["text"]) for w in whisper_words]
    r_norm = [norm_tok(t) for t in ref_tokens]
    sm = difflib.SequenceMatcher(None, r_norm, w_norm, autojunk=False)
    aligned = []
    for _, i1, i2, j1, j2 in sm.get_opcodes():
        r_slice = ref_tokens[i1:i2]
        w_slice = whisper_words[j1:j2]
        if not r_slice:
            continue
        if w_slice:
            t_start = clip_offset + w_slice[0]["start"]
            t_end = clip_offset + w_slice[-1]["end"]
        else:
            prev_end = aligned[-1]["end"] if aligned else clip_offset
            t_start = prev_end
            t_end = min(clip_offset + clip_dur, prev_end + 0.22 * len(r_slice))
        span = max(0.08 * len(r_slice), t_end - t_start)
        step = span / len(r_slice)
        for k, tok in enumerate(r_slice):
            aligned.append({
                "text": tok,
                "start": round(t_start + k * step, 3),
                "end": round(t_start + (k + 1) * step, 3),
            })
    return aligned


def build_phrases(words):
    phrases, buf = [], []
    for w in words:
        buf.append(w)
        joined = " ".join(x["text"] for x in buf)
        ends_punct = w["text"][-1:] in ".,!?;:—"
        if len(buf) >= 4 or len(joined) >= 26 or ends_punct:
            phrases.append({"start": buf[0]["start"], "end": buf[-1]["end"], "text": joined, "words": buf})
            buf = []
    if buf:
        phrases.append({"start": buf[0]["start"], "end": buf[-1]["end"], "text": " ".join(x["text"] for x in buf), "words": buf})
    for i, p in enumerate(phrases):
        nxt = phrases[i + 1] if i + 1 < len(phrases) else None
        p["displayEnd"] = round(nxt["start"] - 0.03, 3) if (nxt and nxt["start"] - p["end"] < 0.55) else round(p["end"] + 0.18, 3)
    return phrases


async def main_async(lang: str, whisper_model_name: str):
    cfg = json.loads((ROOT / "config" / "scripts.json").read_text(encoding="utf-8"))
    fps = int(cfg["meta"]["fps"])
    pad_sec = float(cfg["meta"].get("padSeconds", 0.35))
    end_pad = float(cfg["meta"].get("endPadSeconds", 0.75))
    lang_cfg = cfg["languages"][lang]
    voice = lang_cfg["voice"]
    shots_cfg = lang_cfg["shots"]

    out_dir = ROOT / "output"
    clips_dir = out_dir / f"clips_{lang}"
    sfx_dir = out_dir / f"sfx_{lang}"
    clips_dir.mkdir(parents=True, exist_ok=True)

    # Load Whisper once to align each beat accurately to its own clip
    from faster_whisper import WhisperModel
    w_model = WhisperModel(whisper_model_name, device="cpu", compute_type="int8")

    timeline_shots = []
    all_words = []
    srt_entries = []
    cur_t = 0.0

    for idx, sh in enumerate(shots_cfg):
        mp3_path = clips_dir / f"shot_{idx:02d}.mp3"
        wav_path = clips_dir / f"shot_{idx:02d}.wav"

        ok = await synth_edge_tts(sh["narration"], voice, sh.get("rate", "+0%"), sh.get("pitch", "+0Hz"), mp3_path)
        if not ok:
            synth_fallback_tts(sh["narration"], lang, mp3_path)
        trim_and_to_wav(mp3_path, wav_path)

        clip_dur = get_duration(wav_path)
        pad = end_pad if idx == len(shots_cfg) - 1 else pad_sec
        shot_dur = clip_dur + pad

        # Frame-exact boundaries (guaranteed contiguous, zero overlap!)
        start_f = int(round(cur_t * fps))
        end_f = int(round((cur_t + shot_dur) * fps))
        if end_f <= start_f:
            end_f = start_f + fps
        exact_start_t = start_f / fps
        exact_end_t = end_f / fps

        # Whisper word alignment on this exact beat
        segs, _ = w_model.transcribe(str(wav_path), language=lang, word_timestamps=True, vad_filter=False)
        raw_w = []
        for s in segs:
            for w in (s.words or []):
                txt = (w.word or "").strip()
                if txt:
                    raw_w.append({"text": txt, "start": float(w.start), "end": float(w.end)})
        aligned_w = align_words(raw_w, sh["narration"], exact_start_t + 0.04, clip_dur)
        all_words.extend(aligned_w)

        srt_entries.append((idx + 1, exact_start_t + 0.04, exact_start_t + 0.04 + clip_dur, sh["narration"]))

        timeline_shots.append({
            "index": idx,
            "id": sh["id"],
            "engine": sh["engine"],
            "scene": sh["scene"],
            "badge": sh.get("badge", ""),
            "accent": sh.get("accent", "amber"),
            "sfx": sh.get("sfx", "artery_whoosh"),
            "wav": str(wav_path.relative_to(ROOT)),
            "start_sec": round(exact_start_t, 4),
            "end_sec": round(exact_end_t, 4),
            "duration_sec": round(exact_end_t - exact_start_t, 4),
            "start_frame": start_f,
            "end_frame": end_f,
            "frame_count": end_f - start_f,
        })
        print(f"[audio] Shot {idx:02d} ({sh['engine']:10s} | {sh['scene']:22s}): {exact_start_t:5.2f}s -> {exact_end_t:5.2f}s ({end_f - start_f} frames)")
        cur_t = exact_end_t

    total_frames = timeline_shots[-1]["end_frame"]
    total_dur = total_frames / fps

    # Synthesize SFX stems and mix master_audio_<lang>.wav
    synth_sfx_stems(sfx_dir, total_dur)
    master_wav = out_dir / f"master_audio_{lang}.wav"

    inputs = ["-y", "-i", str(sfx_dir / "ambient_bed.wav")]
    filters = ["[0:a]aresample=44100,aformat=channel_layouts=stereo,volume=-27dB[bed]"]
    labels = ["[bed]"]
    inp_idx = 1

    for sh in timeline_shots:
        ms = int(round((sh["start_sec"] + 0.04) * 1000))
        inputs.extend(["-i", str(ROOT / sh["wav"])])
        filters.append(f"[{inp_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.0,adelay={ms}|{ms}[vo{sh['index']}]")
        labels.append(f"[vo{sh['index']}]")
        inp_idx += 1

        sfx_file = sfx_dir / f"{sh['sfx']}.wav"
        if sfx_file.exists():
            sfx_ms = max(20, int(round((sh["start_sec"] + 0.08) * 1000)))
            inputs.extend(["-i", str(sfx_file)])
            filters.append(f"[{inp_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=-15dB,adelay={sfx_ms}|{sfx_ms}[sf{sh['index']}]")
            labels.append(f"[sf{sh['index']}]")
            inp_idx += 1

    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0,alimiter=limit=0.95[outa]")
    subprocess.run(
        [
            "ffmpeg", *inputs,
            "-filter_complex", ";".join(filters),
            "-map", "[outa]",
            "-t", f"{total_dur:.4f}",
            "-ar", str(SR), "-ac", "2",
            str(master_wav),
        ],
        check=True,
    )

    # Write timeline_<lang>.json (single source of truth for Blender, Playwright & FFmpeg merge!)
    phrases = build_phrases(all_words)
    timeline_payload = {
        "meta": {
            "language": lang,
            "fps": fps,
            "total_frames": total_frames,
            "duration": round(total_dur, 4),
        },
        "keyWords": lang_cfg["keyWords"],
        "ui": lang_cfg["ui"],
        "shots": timeline_shots,
        "phrases": phrases,
    }
    tl_path = out_dir / f"timeline_{lang}.json"
    tl_path.write_text(json.dumps(timeline_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Write captions_<lang>.srt
    srt_lines = []
    for num, st, en, txt in srt_entries:
        srt_lines.append(f"{num}\n{fmt_srt_time(st)} --> {fmt_srt_time(en)}\n{txt}\n")
    (out_dir / f"captions_{lang}.srt").write_text("\n".join(srt_lines), encoding="utf-8")
    print(f"[audio] Done ({lang}): {total_dur:.2f}s / {total_frames} frames -> {master_wav}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=["en", "es"], required=True)
    ap.add_argument("--model", default="base")
    args = ap.parse_args()
    asyncio.run(main_async(args.lang, args.model))
