import argparse
import json
import os
import subprocess
import sys
import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "blender"))
from build_scene import build_scene_for_shot


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot-index", type=int, required=True)
    ap.add_argument("--quality", choices=["preview", "hd"], default="hd")
    ap.add_argument("--timeline", required=True)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def main():
    args = parse_args()
    with open(args.timeline, "r", encoding="utf-8") as f:
        tl = json.load(f)

    fps = int(tl["meta"]["fps"])
    shot = tl["shots"][args.shot_index]
    if shot["engine"] != "blender":
        print(f"[blender] Shot {args.shot_index} uses engine={shot['engine']}, skipping.")
        return

    scene, total_frames = build_scene_for_shot(shot, fps=fps, quality=args.quality)
    out_dir = os.path.dirname(os.path.abspath(args.out))
    frame_dir = os.path.join(out_dir, f"frames_shot_{args.shot_index:02d}")
    os.makedirs(frame_dir, exist_ok=True)

    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 95

    print(f"[blender] Rendering shot {args.shot_index:02d} ({shot['scene']}, {args.quality}): {total_frames} frames @ {fps}fps", flush=True)
    for f in range(1, total_frames + 1):
        scene.frame_set(f)
        scene.render.filepath = os.path.join(frame_dir, f"frame_{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        if f % 12 == 0 or f == total_frames:
            print(f"[blender] Shot {args.shot_index:02d}: {f}/{total_frames}", flush=True)

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(fps),
            "-i", os.path.join(frame_dir, "frame_%05d.jpg"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "veryfast",
            "-crf", "14",
            "-g", str(fps),
            "-movflags", "+faststart",
            args.out,
        ],
        check=True,
    )
    print(f"[blender] Encoded shot {args.shot_index:02d} -> {args.out}", flush=True)


if __name__ == "__main__":
    main()
