"""Offline package, timing and render checks for PEAL. No external Python packages."""
from pathlib import Path
from array import array
from hashlib import sha256
import argparse
import csv
import json
import shutil
import struct
import subprocess
import sys
import zlib

BASE = Path(__file__).resolve().parents[1]
SHOTS = [(1,51,26), (52,98,75), (99,122,110), (123,176,149), (177,288,232)]


def require(value, label):
    if not value:
        raise ValueError(str(label))


def file_hash(path):
    h = sha256()
    with path.open("rb") as fp:
        for block in iter(lambda: fp.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def registered():
    sums = {}
    for line in (BASE/"SHA256SUMS.txt").read_text("utf-8").splitlines():
        digest, key = line.split("  ", 1)
        file = BASE/key
        require(file.resolve().is_relative_to(BASE) and file.is_file(), key + " missing")
        require(key not in sums and file_hash(file) == digest, key + " SHA-256")
        sums[key] = digest
    meta = json.loads((BASE/"manifest.json").read_text("utf-8"))
    require(meta["project"]["frames"] == 288 and meta["project"]["fps"] == 24, "project")
    index = set()
    for record in meta["files"]:
        key = record["path"]
        require(key not in index and sums.get(key) == record["sha256"], key + " manifest")
        require((BASE/key).stat().st_size == record["bytes"], key + " size")
        index.add(key)
    require(index | {"manifest.json"} == set(sums), "manifest coverage")
    print(f"Verified {len(sums)} files plus the checksum list", flush=True)


def png(path, size, depth):
    """Read the lossless header, chunk bounds and CRC values, including the final chunk."""
    found = False
    with path.open("rb") as h:
        require(h.read(8) == b"\x89PNG\r\n\x1a\n", path)
        first = True
        while True:
            header = h.read(8)
            require(len(header) == 8, path)
            n, kind = struct.unpack(">I4s", header)
            require(n <= 32000000, path)
            raw = h.read(n)
            require(len(raw) == n and h.read(4) == struct.pack(">I", zlib.crc32(raw, zlib.crc32(kind))), path)
            if first:
                require(kind == b"IHDR" and struct.unpack(">IIBB", raw[:10]) == (*size, depth, 2), path)
                first = False
            if kind == b"IDAT":
                found = True
            if kind == b"IEND":
                require(not h.read(1) and found and not raw, path)
                break


def cinema(path, n, w, h, main=False):
    args = ["ffprobe", "-v", "error", "-threads", "1", "-show_entries",
            "stream=codec_type,codec_name,width,height,pix_fmt,nb_frames,r_frame_rate,duration:"
            "frame=best_effort_timestamp_time,key_frame", "-of", "json", str(path)]
    data = json.loads(subprocess.check_output(args))
    stream, = data["streams"]
    require(stream["codec_type"] == "video" and stream["codec_name"] == "h264", path)
    require(stream["pix_fmt"] == "yuv420p" and (stream["width"], stream["height"]) == (w,h), path)
    require(int(stream["nb_frames"]) == n and stream["r_frame_rate"] == "24/1", path)
    require(abs(float(stream["duration"]) - n/24) < 0.00001, path)
    require(len(data["frames"]) == n, path)
    for i, frame in enumerate(data["frames"]):
        require(abs(float(frame["best_effort_timestamp_time"]) - i/24) < 0.00001, f"{path.name} time {i}")
    if main:
        for cut, _, _ in SHOTS:
            require(data["frames"][cut-1]["key_frame"] == 1, f"Opening frame {cut}")
    print(f"{path.name}   {n} frames   {n/24:.3f} s", flush=True)


def pixels(path):
    command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", "-threads", "1",
               "-filter_threads", "1", "-i", str(path), "-frames:v", "1", "-pix_fmt", "rgb48le",
               "-f", "rawvideo", "-threads", "1", "-"]
    raw = subprocess.check_output(command)
    require(len(raw) == 1280*720*6, path)
    return raw


def compare(source, rerender):
    a, b = pixels(source), pixels(rerender)
    h1, h2 = sha256(a).hexdigest(), sha256(b).hexdigest()
    if a == b:
        return h1, h2, 0, 0.0, 0
    x, y = array("H", a), array("H", b)
    if sys.byteorder == "big":
        x.byteswap()
        y.byteswap()
    worst = total = changed = 0
    for p, q in zip(x, y):
        d = abs(p-q)
        total += d
        if d:
            changed += 1
            worst = max(worst,d)
    return h1, h2, worst, total/len(x), changed


def csv_data(relative):
    with (BASE/relative).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def validate(decode):
    registered()
    shots = csv_data("shotlist.csv")
    table = csv_data("08_preview/resonance.csv")
    fresh = csv_data("08_preview/match/comparison.csv")
    require((len(shots), len(table), len(fresh)) == (5,288,5), "table size")
    require(len(list((BASE/"04_render").rglob("*.png"))) == 288, "PNG count")
    require(len(list((BASE/"08_preview/pilot").glob("*.png"))) == 9, "pilot count")
    for f in [15,85,98,99,105,118,126,139,264]:
        png(BASE/f"08_preview/pilot/F{f:03d}.png", (1280,720),16)
    png(BASE/"08_preview/contact.png", (1672,1900),8)
    for j,(start,end,mid) in enumerate(SHOTS, 1):
        name = f"SH{j:02d}"
        row = shots[j-1]
        require(row["shot"] == name and row["camera"].startswith(name+" | "), name)
        require([int(row[k]) for k in ("first","last","middle","frames","fps")] ==
                [start,end,mid,end-start+1,24], name)
        for f in range(start,end+1):
            path = BASE/(row["sequence"] % f)
            require(path == BASE / "04_render" / name / f"Peal_{f:04d}.png", name)
            png(path, (1280,720),16)
            sample = table[f-1]
            require(sample["take"] == name and int(sample["frame"]) == f, path)
            require(bool(sample["cyan_m"]) == (99 <= f <= 154), path)
            require(bool(sample["amber_m"]) == (107 <= f <= 142), path)
        require(row["sheet"] == f"08_preview/sheets/{name}.png", name)
        require(row["proxy"] == f"08_preview/clips/{name}.mp4", name)
        require(row["check"] == f"08_preview/match/{name}_{mid:04d}.png", name)
        png(BASE/row["sheet"], (1672,380),8)
        png(BASE/row["check"], (1280,720),16)
        result = fresh[j-1]
        require(result["shot"] == name and int(result["frame"]) == mid, name)
        if decode:
            cinema(BASE/row["proxy"],end-start+1,640,360)
            a, b, worst, mean, changed = compare(BASE/(row["sequence"] % mid), BASE/row["check"])
            require((a,b) == (result["master_rgb48_sha256"],result["check_rgb48_sha256"]), name + " comparison")
            require(int(result["max_abs_16"]) == worst and abs(float(result["mean_abs_16"])-mean) < 1e-6
                    and int(result["changed_samples"]) == changed, name + " difference")
            require(a == b and worst == 0 and mean == 0 and changed == 0,
                    f"{name} F{mid} bundled rerender does not match the source pixels")
            print(f"{name} F{mid} max delta {worst}, mean {mean:.6f}, changed channels {changed}", flush=True)
    if decode:
        cinema(BASE/"07_output/Peal.mp4",288,1280,720,True)
    print("PASS PEAL 288 PNG | 5 shots | " + ("6 MP4 | 5 RGB48 checks" if decode else "file checks only"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Verify the PEAL delivery against its manifest")
    p.add_argument("--files-only",action="store_true",help="skip FFmpeg and ffprobe")
    args = p.parse_args()
    if not args.files_only and not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        p.error("FFmpeg and ffprobe are required unless --files-only is given")
    validate(not args.files_only)
