#!/usr/bin/env python3
"""Write .claude-plugin/icon.png, the plugin's listing icon, from assets/mascot/pup.js.

Usage:
  python3 scripts/mascot_icon.py [--out .claude-plugin/icon.png]

Claude Code's plugin directory wants a square PNG, 512 to 2048 pixels a side, under 2 MB
(`claude plugin validate`, ICON_MISSING). The mascot grid is 64x48, so the icon is one key
frame at eight times its size, 512x384, centred on a 512x512 square of the frame's own
background colour. The frame is the first of the `found` phase: the dog beside the bone it dug up.

Runs `node assets/mascot/pup.js --frames` like mascot_gif.py (node is a dev-only tool; the PNG
is committed). The PNG is written with the standard library: no filter, one zlib stream at a
fixed level, no timestamp, so the same frames always give the same bytes. Exit 0 on success,
1 when node is missing or the frame dump is malformed.
"""
import argparse
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mascot_gif  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SIDE = 512
PHASE = "found"


def chunk(kind, payload):
    return (struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))


def icon_png(data):
    """The PNG bytes for the first frame of PHASE, scaled and centred on a SIDE square."""
    frame = next((f for f in data["frames"] if f.get("phase") == PHASE), None)
    if frame is None:
        raise RuntimeError(f"frame dump has no {PHASE!r} phase")
    scale = SIDE // data["w"]
    if scale < 1 or data["w"] * scale != SIDE or data["h"] * scale > SIDE:
        raise RuntimeError("mascot grid does not scale onto the icon square")
    rgb = [bytes.fromhex(c.lstrip("#")) for c in data["palette"]]
    blank = rgb[0] * SIDE
    lines = []
    for row in frame["rows"]:
        line = b"".join(rgb[int(v)] * scale for v in row.split(","))
        lines += [line] * scale
    top = (SIDE - len(lines)) // 2
    lines = [blank] * top + lines + [blank] * (SIDE - len(lines) - top)
    raw = b"".join(b"\x00" + line for line in lines)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", SIDE, SIDE, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main(argv):
    p = argparse.ArgumentParser(prog="mascot_icon.py")
    p.add_argument("--out", default=str(ROOT / ".claude-plugin" / "icon.png"))
    args = p.parse_args(argv[1:])
    try:
        png = icon_png(mascot_gif.frames_from_node())
        Path(args.out).write_bytes(png)
    except (RuntimeError, subprocess.CalledProcessError, json.JSONDecodeError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 1
    print(f"{args.out}: {SIDE}x{SIDE}, {len(png)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
