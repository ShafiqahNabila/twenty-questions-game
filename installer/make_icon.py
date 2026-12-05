import struct
import sys
import zlib
from pathlib import Path

SIZE = 256
GLYPH = ["01110", "10001", "00001", "00010", "00100", "00000", "00100"]


def pixel(x: int, y: int) -> tuple[int, int, int, int]:
    corner = 56
    dx, dy = max(corner - x, x - (SIZE - 1 - corner), 0), max(corner - y, y - (SIZE - 1 - corner), 0)
    if dx * dx + dy * dy > corner * corner:
        return (0, 0, 0, 0)
    mix = (x + y) / (2 * SIZE)
    base = (int(152 - 49 * mix), int(124 - 52 * mix), int(255 - 32 * mix), 255)
    cell, left, top = 22, (SIZE - 5 * 22) // 2, (SIZE - 7 * 22) // 2
    col, row = (x - left) // cell, (y - top) // cell
    if 0 <= col < 5 and 0 <= row < 7 and GLYPH[row][col] == "1" and x >= left and y >= top:
        return (255, 255, 255, 255)
    return base


def png() -> bytes:
    rows = b"".join(b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(SIZE)) for y in range(SIZE))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def ico(data: bytes) -> bytes:
    return struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(data), 22) + data


def main() -> None:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "out")
    folder.mkdir(parents=True, exist_ok=True)
    data = png()
    (folder / "twenty-questions.png").write_bytes(data)
    (folder / "twenty-questions.ico").write_bytes(ico(data))
    print(f"Icons written to {folder}")


if __name__ == "__main__":
    main()
