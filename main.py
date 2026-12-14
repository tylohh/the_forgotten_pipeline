import os
import sys
import random
import textwrap
import requests
import subprocess
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont

print("=== STARTING DETERMINISTIC DOCUMENTARY PIPELINE ===")

os.makedirs("assets", exist_ok=True)

# 1. Scene Scripts, Search Queries & Optional Direct Video Sources
scenes_data = [
    {
        "id": 1,
        "text": "Deep in the dense wilderness lies an ancient mystery that history almost forgot.",
        "query": "dark misty forest wilderness",
        "palette": ((12, 24, 28), (32, 58, 52)),
        "url": ""
    },
    {
        "id": 2,
        "text": "Centuries ago, an entire settlement vanished without leaving a single trace behind.",
        "query": "abandoned ancient ruins fog",
        "palette": ((24, 18, 28), (62, 42, 48)),
        "url": ""
    },
    {
        "id": 3,
        "text": "Only cryptic symbols remained carved into the trees, leaving scholars baffled to this day.",
        "query": "ancient forest trees mystery",
        "palette": ((14, 18, 32), (38, 48, 72)),
        "url": ""
    }
]

headers = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}


def download_video_url(url, dest_path):
    if not url:
        return False
    try:
        resp = requests.get(url, headers=headers, stream=True, timeout=30)
        content_type = resp.headers.get("Content-Type", "")
        if resp.status_code != 200 or ("video" not in content_type and "octet-stream" not in content_type):
            print(f"WARNING: Skipping URL (HTTP {resp.status_code}, Content-Type: {content_type})")
            return False
        with open(dest_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=16384):
                if chunk:
                    f.write(chunk)
        return os.path.exists(dest_path) and os.path.getsize(dest_path) >= 50000
    except Exception as exc:
        print(f"WARNING: Video download error: {exc}")
        return False


def generate_cinematic_scene_video(scene_id, text, palette, dest_path):
    print(f"Generating cinematic fallback video for Scene {scene_id}...")
    width, height = 1080, 1920
    top_rgb, bot_rgb = palette
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)

    # Vertical atmospheric gradient
    for y in range(height):
        t = y / (height - 1)
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Subtle ambient particles for documentary texture
    rng = random.Random(scene_id * 1009)
    for _ in range(280):
        x = rng.randint(0, width - 1)
        y = rng.randint(0, height - 1)
        rad = rng.randint(1, 3)
        shade = rng.randint(160, 230)
        draw.ellipse([x - rad, y - rad, x + rad, y + rad], fill=(shade, shade, shade))

    # Accent bar and scene label
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 38)
        font_body = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 56)
    except Exception:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()

    draw.rectangle([width // 2 - 90, 680, width // 2 + 90, 686], fill=(220, 185, 110))
    label = f"SCENE 0{scene_id}"
    label_bbox = draw.textbbox((0, 0), label, font=font_title)
    draw.text(((width - (label_bbox[2] - label_bbox[0])) // 2, 615), label, fill=(220, 185, 110), font=font_title)

    lines = textwrap.wrap(text, width=24)
    y_cursor = 760
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font_body)
        line_w = bbox[2] - bbox[0]
        x_pos = (width - line_w) // 2
        draw.text((x_pos + 3, y_cursor + 3), line, fill=(0, 0, 0), font=font_body)
        draw.text((x_pos, y_cursor), line, fill=(245, 245, 245), font=font_body)
        y_cursor += 78

    img_path = f"assets/scene_{scene_id}_frame.png"
    img.save(img_path)

    # Render smooth 10-second Ken Burns zoom-in clip with subtle film grain
    cmd_gen = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", img_path,
        "-vf", "zoompan=z='min(zoom+0.0006,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=300:s=1080x1920:fps=30,noise=alls=8:allf=t+u",
        "-t", "10",
        "-c:v", "libx264", "-b:v", "2500k", "-pix_fmt", "yuv420p",
        dest_path
    ]
    res = subprocess.run(cmd_gen, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"FFmpeg Fallback Render Error on Scene {scene_id}:\n{res.stderr}")
        sys.exit(1)


processed_scenes = []

for item in scenes_data:
    scene_id = item["id"]
    text = item["text"]
    url = item.get("url", "")
    palette = item.get("palette", ((15, 20, 30), (40, 50, 65)))

    audio_path = f"assets/audio_{scene_id}.mp3"
    raw_video_path = f"assets/raw_video_{scene_id}.mp4"
    synced_scene_path = f"assets/synced_scene_{scene_id}.mp4"

    # Step A: Generate Audio via gTTS
    print(f"Generating TTS narration audio for Scene {scene_id}...")
    tts = gTTS(text=text, lang='en')
    tts.save(audio_path)

    if not os.path.exists(audio_path) or os.path.getsize(audio_path) < 1000:
        print(f"ERROR: Audio generation failed for Scene {scene_id}")
        sys.exit(1)

    # Step B: Acquire HD Vertical Video Clip (Direct URL with validation -> Deterministic Ken Burns Fallback)
    print(f"Acquiring HD video clip for Scene {scene_id}...")
    if not download_video_url(url, raw_video_path):
        generate_cinematic_scene_video(scene_id, text, palette, raw_video_path)

    if not os.path.exists(raw_video_path) or os.path.getsize(raw_video_path) < 50000:
        print(f"ERROR: Video generation failed for Scene {scene_id}")
        sys.exit(1)

    # Step C: Combine Audio & Video using FFmpeg Directly (Loop video to match audio length)
    print(f"Rendering QuickTime-compatible Scene {scene_id} with FFmpeg...")
    cmd_sync = [
        "ffmpeg", "-y",
        "-stream_loop", "-1", "-i", raw_video_path,
        "-i", audio_path,
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-c:v", "libx264", "-b:v", "2500k", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        synced_scene_path
    ]
    res = subprocess.run(cmd_sync, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"FFmpeg Error on Scene {scene_id}:\n{res.stderr}")
        sys.exit(1)

    processed_scenes.append(synced_scene_path)

# 2. Concatenate All Scenes into output_video.mp4
print("Concatenating all synced scenes into final output_video.mp4...")
concat_list_path = "assets/concat_list.txt"
with open(concat_list_path, "w") as f:
    for p in processed_scenes:
        f.write(f"file '{os.path.abspath(p)}'\n")

cmd_concat = [
    "ffmpeg", "-y",
    "-f", "concat", "-safe", "0", "-i", concat_list_path,
    "-c:v", "libx264", "-b:v", "2500k", "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "192k",
    "output_video.mp4"
]
res_concat = subprocess.run(cmd_concat, capture_output=True, text=True)
if res_concat.returncode != 0:
    print(f"FFmpeg Concat Error:\n{res_concat.stderr}")
    sys.exit(1)

# 3. Final Verification
if os.path.exists("output_video.mp4") and os.path.getsize("output_video.mp4") > 500000:
    print(f"SUCCESS: output_video.mp4 generated successfully ({os.path.getsize('output_video.mp4')} bytes)!")
else:
    print("ERROR: Final video generation failed verification check!")
    sys.exit(1)
