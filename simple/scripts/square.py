"""Draw a seven-second lesson in one FFmpeg process. Use trusted labels only."""
import subprocess
import sys
from pathlib import Path


def scene():
    # Coordinates are in pixels. Timing uses frame numbers at 18 fps.
    font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    face = f"fontfile={font}" if font.is_file() else "font=DejaVu Sans"

    def label(text, x, y, when="1", size=42):
        return (f"drawtext={face}:text='{text}':fontsize={size}:"
                f"fontcolor=white:x={x}:y={y}:enable='{when}'")

    yield label("Double the side. How much area?", 48, 38, size=46)
    yield label("1 × 1 = 1", 492, 172)
    yield label("2 × 2 = 4", 492, 254, "gte(n,78)")
    yield label("Four times the area", 492, 335, "gte(n,78)")
    tiles = [(120, 300, 0), (270, 300, 56), (120, 150, 67), (270, 150, 78)]
    for x, y, start in tiles:
        color = "0x86bafc" if start else "0x62dfc9"
        yield f"drawbox={x+4}:{y+4}:142:142:{color}:fill:enable='gte(n,{start})'"

    # Hold both endpoints. Only the outline moves between them.
    for step in range(31):
        t = step / 30
        side = round(150 * (1 + t*t*(3 - 2*t)))
        when = f"eq(n,{18+step})"
        if step == 0:
            when = "lte(n,18)"
        elif step == 30:
            when = "gte(n,48)"
        yield f"drawbox=120:{450-side}:{side}:{side}:white:3:enable='{when}'"
    for length, side, when in [("1", 150, "lte(n,18)"), ("2", 300, "gte(n,48)")]:
        yield label(length, 108 + side//2, 463, when)
        yield label(length, 72, 434 - side//2, when)


    yield "trim=end_frame=79,tpad=stop_mode=clone:stop=47"

def main(output):
    if Path(output).exists() or Path(output).is_symlink():
        sys.exit("Choose a new output path. This file already exists.")
    subprocess.run([
        "ffmpeg", "-loglevel", "error", "-nostdin", "-n",
        "-f", "lavfi", "-i", "color=c=0x0d1b2a:s=960x540:r=18:d=7",
        "-vf", ",".join(scene()), "-c:v", "libx264", "-preset", "superfast",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(Path(output).resolve())
    ], check=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 square.py OUTPUT.mp4")
    main(sys.argv[1])
