"""Optional fresh renders from Peal.blend. Uses the scene's saved settings."""
from pathlib import Path
import sys
import argparse
import bpy

def main():
    parser = argparse.ArgumentParser(description="Render the PEAL shot sequence to a new folder.")
    parser.add_argument("output", type=Path, help="new destination, outside this delivery")
    parser.add_argument("--frames", type=int, nargs="+", help="e.g. 26 75 110 149 232")
    parser.add_argument("--span", type=int, nargs=2, metavar=("FIRST", "LAST"), help="inclusive range")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if args.span and args.frames:
        parser.error("Choose either --span or --frames")
    frames = args.frames or (list(range(args.span[0], args.span[1]+1)) if args.span else list(range(1,289)))
    if not frames or len(frames) != len(set(frames)) or min(frames)<1 or max(frames)>288:
        parser.error("Supply distinct frames in 1 through 288")
    root = Path(__file__).resolve().parents[1]
    if Path(bpy.data.filepath).resolve() != root / "01_project" / "Peal.blend":
        parser.error("Open 01_project/Peal.blend in this package")
    destination = args.output.resolve()
    if destination.is_relative_to(root) or destination.exists():
        parser.error("Choose a new destination outside the delivery folder")
    scene = bpy.context.scene
    cuts = sorted(scene.timeline_markers, key=lambda m:m.frame)
    if [m.frame for m in cuts] != [1,52,99,123,177] or not all(m.camera for m in cuts):
        parser.error("The five camera markers are required")
    destination.mkdir(parents=True)
    initial_frame, initial_path = scene.frame_current, scene.render.filepath
    try:
        scene.frame_set(1)
        for index in sorted(frames):
            scene.frame_set(index)
            bpy.context.view_layer.update()
            key = sum(m.frame <= index for m in cuts)
            if scene.camera != cuts[key-1].camera:
                raise RuntimeError("Camera mismatch at frame %d" % index)
            target = destination / ("SH%02d" % key) / ("Peal_%04d.png" % index)
            target.parent.mkdir(exist_ok=True)
            scene.render.filepath = str(target)
            bpy.ops.render.render(write_still=True)
            if not target.is_file():
                raise RuntimeError("Missing rendered image " + target.name)
            print("Rendered", target.parent.name, target.name, flush=True)
    finally:
        scene.render.filepath = initial_path
        scene.frame_set(initial_frame)

if __name__ == "__main__":
    main()
