"""PEAL assembly. Requirements are Python 3.11+, FFmpeg with libx264 and ffprobe.
Reads the 288 released frames in shot order. Writes only to a new directory.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import json
import subprocess as sp
import tempfile
import shutil

ROOT = Path(__file__).resolve().parents[1]
FPS = 24
CUTS = [(1, 51, 26), (52, 98, 75), (99, 122, 110), (123, 176, 149), (177, 288, 232)]
FF = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-xerror", "-n",
      "-threads", "1", "-filter_threads", "1", "-filter_complex_threads", "1"]
FRAMES = ["-f", "image2pipe", "-framerate", str(FPS), "-vcodec", "png", "-i", "pipe:0"]


def frame(assets, n, f):
    return assets / f"SH{n:02d}" / f"Peal_{f:04d}.png"


def feed(command, paths):
    """Concatenate complete PNG datastreams in display order."""
    with sp.Popen(command, stdin=sp.PIPE) as p:
        try:
            for path in paths:
                with path.open("rb") as stream:
                    shutil.copyfileobj(stream, p.stdin, 1024*1024)
        finally:
            p.stdin.close()
        if p.wait():
            raise RuntimeError("FFmpeg could not assemble " + Path(command[-1]).name)


def inspect_movie(path, n, width, height):
    info = sp.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                            "-show_entries", "stream=codec_name,pix_fmt,width,height,nb_read_frames,r_frame_rate,duration",
                            "-of", "json", str(path)])
    stream, = json.loads(info)["streams"]
    actual = (stream["codec_name"], stream["pix_fmt"], stream["width"], stream["height"],
              int(stream["nb_read_frames"]), stream["r_frame_rate"])
    if actual != ("h264", "yuv420p", width, height, n, "24/1") or abs(float(stream["duration"])-n/FPS) > 0.00001:
        raise ValueError(f"Movie check failed on {path.name} {actual}")
    print(f"{path.name}  {n} frames  {n/FPS:.3f} s", flush=True)


def movie(paths, out, preview=False):
    paths = list(paths)
    width, height = (640, 360) if preview else (1280, 720)
    matrix = f"scale={width}:{height}:flags=lanczos+accurate_rnd:in_range=full:out_range=tv:out_color_matrix=bt709"
    rate = ["-crf", "20", "-maxrate", "1800k", "-bufsize", "2000k"] if preview else ["-crf", "15"]
    command = FF + FRAMES + [
        "-map_metadata", "-1", "-an", "-vf", matrix + ",format=yuv420p",
        "-c:v", "libx264", "-threads", "1", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1", "-color_range", "tv",
        "-g", "24", "-bf", "2", "-sc_threshold", "0", "-movflags", "+faststart",
        "-movie_timescale", "24000", "-video_track_timescale", "24000"]
    if not preview:
        command.extend(["-force_key_frames", ",".join(f"{(a-1)/FPS:.8f}" for a, _, _ in CUTS)])
    out.parent.mkdir(parents=True, exist_ok=True)
    feed(command + rate + [str(out)], paths)
    inspect_movie(out, len(paths), width, height)


# A small hand-drawn label alphabet. Each integer is a five-bit scan line.
GLYPHS = {
    "0": (14,17,19,21,25,17,14), "1": (4,12,4,4,4,4,14),
    "2": (14,17,1,2,4,8,31), "3": (30,1,1,14,1,1,30),
    "4": (2,6,10,18,31,2,2), "5": (31,16,16,30,1,1,30),
    "6": (6,8,16,30,17,17,14), "7": (31,1,2,4,8,8,8),
    "8": (14,17,17,14,17,17,14), "9": (14,17,17,15,1,2,12),
    "S": (15,16,16,14,1,1,30), "H": (17,17,17,31,17,17,17),
    "F": (31,16,16,30,16,16,16), "P": (30,17,17,30,16,16,16),
    "E": (31,16,16,30,16,16,31), "A": (14,17,17,31,17,17,17),
    "L": (16,16,16,16,16,16,31),
}


def title_strip(path, n, marks, width, gap):
    """Create only a title graphic. A three-frame tile is laid below it by FFmpeg."""
    w, h = width*3+gap*4, 54
    ink, light, gold, ice = b"\x09\x15\x28", b"\xe4\xf3\xf8", b"\xfc\xbc\x65", b"\x81\xe8\xf6"
    pixels = bytearray(ink*(w*h))

    def bar(x, y, dx, dy, color):
        for row in range(y, y+dy):
            k = (row*w+x)*3
            pixels[k:k+dx*3] = color*dx

    def words(x, y, text, color, size=3):
        for letter in text:
            for v, bits in enumerate(GLYPHS[letter]):
                for u in range(5):
                    if bits & (16 >> u):
                        bar(x+u*size, y+v*size, size, size, color)
            x += 7*size

    for j, f in enumerate(marks):
        x = gap+(width+gap)*j
        words(x+2, 18, "PEAL", gold)
        words(x+116, 18, f"SH{n:02d}", light)
        words(x+width-95, 18, f"F{f:03d}", ice if j == 1 else light)
        bar(x+230, 27, width-361, 2, b"\x27\x3e\x58")
        bar(x+230, 27, round((width-361)*f/288), 2, ice)
    with path.open("xb") as target:
        target.write(f"P6\n{w} {h}\n255\n".encode("ascii"))
        target.write(pixels)


def sheet(assets, n, out):
    start, last, mid = CUTS[n-1]
    marks = [start, mid, last]
    width, height, gap = 544, 306, 10
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        banner = Path(temp) / "header.ppm"
        title_strip(banner, n, marks, width, gap)
        graph = (f"[0:v]scale={width}:{height}:flags=lanczos,format=rgb24,"
                 f"tile=3x1:nb_frames=3:padding={gap}:margin={gap}:color=0x091528[stills];"
                 "[1:v]format=rgb24[legend];[legend][stills]vstack=inputs=2:shortest=1,setsar=1[page]")
        feed(FF + FRAMES + ["-i", str(banner), "-filter_complex", graph, "-map", "[page]",
                            "-frames:v", "1", "-threads", "1", "-c:v", "png", str(out)],
             [frame(assets, n, i) for i in marks])
        if not out.is_file() or not out.stat().st_size:
            raise RuntimeError("Failed to assemble contact sheet")


def all_sheets(sheets, out):
    inputs = []
    for shot in sheets:
        inputs.extend(["-i", str(shot)])
    sp.run(FF + inputs + ["-filter_complex", "vstack=inputs=5,setsar=1", "-frames:v", "1",
                         "-threads", "1", "-c:v", "png", str(out)], check=True)


def build_shot(assets, out, n):
    a, z, _ = CUTS[n-1]
    files = [frame(assets, n, i) for i in range(a, z+1)]
    if not all(p.is_file() for p in files):
        raise FileNotFoundError(f"Frame sequence missing in SH{n:02d}")
    movie(files, out / "clips" / f"SH{n:02d}.mp4", True)
    sheet(assets, n, out / "sheets" / f"SH{n:02d}.png")


def assemble(assets, destination):
    preview = destination / "08_preview"
    for i in range(1, 6):
        build_shot(assets, preview, i)
    all_sheets([preview / "sheets" / f"SH{i:02d}.png" for i in range(1, 6)], preview / "contact.png")
    files = [frame(assets, n, f) for n, (a, z, _) in enumerate(CUTS, 1) for f in range(a, z+1)]
    movie(files, destination / "07_output" / "Peal.mp4")


def main():
    parser = argparse.ArgumentParser(description="Assemble PEAL, the shot previews and contact sheets")
    parser.add_argument("destination", type=Path, help="new output directory outside the release")
    parser.add_argument("--frames", type=Path, default=ROOT / "04_render", help="directory with SH01 through SH05")
    args = parser.parse_args()
    src, dst = args.frames.resolve(), args.destination.resolve()
    if dst.is_relative_to(ROOT) or dst.exists():
        parser.error("Use a new destination outside this package")
    if not all(shutil.which(k) for k in ["ffmpeg", "ffprobe"]):
        parser.error("Install FFmpeg and ffprobe first")
    for n, (a, z, _) in enumerate(CUTS, 1):
        missing = next((f for f in range(a, z+1) if not frame(src, n, f).is_file()), None)
        if missing is not None:
            parser.error(f"Missing SH{n:02d} frame {missing}")
    dst.mkdir(parents=True)
    assemble(src, dst)
    print("PASS 288 frames at 24 fps, 12 seconds")


if __name__ == "__main__":
    main()
