import argparse
import json
import os
import subprocess
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifacts-dir", required=True)
    ap.add_argument("--timeline", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    tl = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    lang = tl["meta"]["language"]
    art_dir = Path(args.artifacts_dir)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Locate every shot MP4 (from either blender-shot-XX or playwright-2d artifact folders)
    concat_lines = []
    for sh in tl["shots"]:
        idx = sh["index"]
        fname = f"shot_{idx:02d}.mp4"
        matches = list(art_dir.rglob(fname))
        if not matches:
            raise FileNotFoundError(f"Missing rendered shot {fname} under {art_dir}")
        concat_lines.append(f"file '{matches[0].resolve().as_posix()}'")

    concat_txt = out_path.parent / f"concat_{lang}.txt"
    raw_mp4 = out_path.parent / f"stitched_base_{lang}.mp4"
    concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    # Step 1: Losslessly concatenate all 9 Blender + Playwright shots
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:v", "copy", str(raw_mp4)],
        check=True,
    )

    # Step 2: Composite transparent Playwright captions/HUD overlay + mux synced master audio
    overlay_matches = list(art_dir.rglob("ui_overlay.mov"))
    if not overlay_matches:
        raise FileNotFoundError(f"Missing ui_overlay.mov under {art_dir}")
    overlay_mov = overlay_matches[0]

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(raw_mp4),
            "-i", str(overlay_mov),
            "-i", str(args.audio),
            "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[vout]",
            "-map", "[vout]",
            "-map", "2:a",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "16",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(out_path),
        ],
        check=True,
    )
    print(f"[merge] Final hybrid 3D+2D video ready -> {out_path}")


if __name__ == "__main__":
    main()
