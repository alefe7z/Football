"""Seat textures: coloured seats with some spectators, and lettering painted on seats.

The game's crowd texture (media/textures/stadium/crowd01.png, 256x64 RGBA, ten
spectators per tile, dark green seats behind them) covers every seat. Here the
seats take the stadium's real colours and only part of the seats are occupied,
so the colours, and any lettering spelled out with seats, can be seen.
Only the Python standard library.
"""

import random
import struct
import zlib

# 5x7 capitals, digits and a few signs; accents are drawn above (2 rows) and the
# cedilla below (2 rows), so every glyph is 5 wide and 11 tall.
_FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 10001 11001 10101 10011 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 10101 01010",
    "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "Z": "11111 00001 00010 00100 01000 10000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111",
    "3": "11111 00010 00100 00010 00001 10001 01110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00010 01100",
    " ": "00000 00000 00000 00000 00000 00000 00000",
    "-": "00000 00000 00000 11111 00000 00000 00000",
    ".": "00000 00000 00000 00000 00000 00000 00100",
    "'": "00100 00100 00000 00000 00000 00000 00000",
    "!": "00100 00100 00100 00100 00100 00000 00100",
}
_ACCENTS = {"acute": "00010 00100", "grave": "01000 00100", "circ": "00100 01010",
            "tilde": "01101 10110", "uml": "01010 00000"}
_ACCENTED = {}
for _base, _marks in (("A", "ÁÀÂÃÄ"), ("E", "ÉÈÊ Ë"), ("I", "ÍÌÎ Ï"), ("O", "ÓÒÔÕÖ"),
                      ("U", "ÚÙÛ Ü")):
    for _mark, _ch in zip(("acute", "grave", "circ", "tilde", "uml"), _marks):
        if _ch != " ":
            _ACCENTED[_ch] = (_base, _mark)
_ACCENTED["Ñ"] = ("N", "tilde")
GLYPH_W, GLYPH_H = 5, 11
SUPPORTED = set(_FONT) | set(_ACCENTED) | {"Ç"}


def glyph(ch):
    """11 rows of 5 booleans for one character (KeyError if unsupported)."""
    rows = [[False] * GLYPH_W for _ in range(GLYPH_H)]

    def put(bits, top):
        for r, line in enumerate(bits.split()):
            for c, bit in enumerate(line):
                rows[top + r][c] = rows[top + r][c] or bit == "1"

    if ch == "Ç":
        put(_FONT["C"], 2)
        put("00100 01000", 9)
    elif ch in _ACCENTED:
        base, mark = _ACCENTED[ch]
        put(_FONT[base], 2)
        put(_ACCENTS[mark], 0)
    else:
        put(_FONT[ch], 2)
    return rows


def text_mask(text, bold=False):
    """Bitmap of a text line: rows of booleans, two empty columns between letters.
    Bold letters are one column wider (each stroke doubled to the right)."""
    text = text.upper()
    bad = sorted(set(text) - SUPPORTED)
    if bad:
        raise ValueError(f"lettering: unsupported characters {''.join(bad)!r}")
    gw = GLYPH_W + (1 if bold else 0)
    space = 2  # empty columns between letters
    width = len(text) * (gw + space) - space
    mask = [[False] * width for _ in range(GLYPH_H)]
    for i, ch in enumerate(text):
        g = glyph(ch)
        for r in range(GLYPH_H):
            for c in range(GLYPH_W):
                if g[r][c]:
                    mask[r][i * (gw + space) + c] = True
                    if bold:
                        mask[r][i * (gw + space) + c + 1] = True
    return mask


# ---------------------------------------------------------------------------
# PNG (8-bit RGB / RGBA, not interlaced: what the game's textures use)


def read_png(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    pos, idat, header = 8, b"", None
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + length
    w, h, depth, ctype, _, _, interlace = header
    if depth != 8 or ctype not in (2, 6) or interlace or w * h > 4096 * 4096:
        raise ValueError(f"{path}: only 8-bit RGB/RGBA PNGs are supported")
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * bpp
    rows, prev = [], bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([tuple(line[x * bpp:x * bpp + bpp]) + ((255,) if bpp == 3 else ())
                     for x in range(w)])
        prev = line
    return rows


def write_png_rgba(path, rows):
    h, w = len(rows), len(rows[0])
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in rows)

    def chunk(kind, body):
        return (struct.pack(">I", len(body)) + kind + body +
                struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# textures

SLOTS = 10  # spectators per crowd tile


def _is_seat(px):
    r, g, b, a = px
    return a > 200 and g < 90 and r < 40 and b < 40 and g > r  # the dark green behind people


def _shade(rgb, k):
    return tuple(max(0, min(255, int(c * k))) for c in rgb)


def seat_tile(crowd, color, occupancy, rng, fg=None, mask_at=None):
    """A crowd tile with seats in `color` (or `fg` where mask_at(x, y) is true) and
    about `occupancy` of the spectators kept."""
    h, w = len(crowd), len(crowd[0])
    slot_w = w / SLOTS
    keep = [rng.random() < occupancy for _ in range(SLOTS)]
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            px = crowd[y][x]
            seat = fg if (fg and mask_at and mask_at(x, y)) else color
            slot = min(SLOTS - 1, int(x / slot_w))
            if keep[slot] and not _is_seat(px) and px[3] >= 128:
                row.append(px[:3] + (255,))
                continue
            if px[3] < 128:
                # the original tile is transparent here (sky and fog showed through and
                # washed the colours out): show the backs of the row behind instead
                gap = (x - slot * slot_w) % slot_w >= slot_w * 0.86
                row.append(_shade(seat, 0.5 if gap else 0.72) + (255,))
                continue
            # seat: back (upper half) a bit lighter than the seat pan, thin gap between seats
            gap = (x - slot * slot_w) % slot_w >= slot_w * 0.86
            k = 0.55 if gap else (1.0 if y < h * 0.62 else 0.8)
            row.append(_shade(seat, k) + (255,))
        out.append(row)
    return out


def downscale(rows, f):
    h, w = len(rows) // f, len(rows[0]) // f
    out = []
    for y in range(h):
        line = []
        for x in range(w):
            block = [rows[y * f + j][x * f + i] for j in range(f) for i in range(f)]
            a = sum(p[3] for p in block)
            if a == 0:
                line.append((0, 0, 0, 0))
                continue
            line.append(tuple(sum(p[k] * p[3] for p in block) // a for k in range(3)) +
                        (a // len(block),))
        out.append(line)
    return out


def banner(crowd, text, bg, fg, tiles_u, rows, occupancy, seed, margin=0.04):
    """Lettering spelled with seats over a block `tiles_u` crowd tiles wide and `rows`
    rows tall. Row 0 is the top row of the block (image top)."""
    small = downscale(crowd, 4)  # 64 x 16 per tile and row
    th, tw = len(small), len(small[0])
    mask = text_mask(text)
    mh, mw = len(mask), len(mask[0])
    W, H = tiles_u * tw, rows * th
    # the text fills the block, leaving a margin
    x0, x1 = W * margin, W * (1 - margin)
    y0, y1 = H * 0.06, H * 0.94
    cell_w, cell_h = (x1 - x0) / mw, (y1 - y0) / mh

    def lettered(gx, gy):
        cx, cy = int((gx - x0) // cell_w), int((gy - y0) // cell_h)
        return 0 <= cx < mw and 0 <= cy < mh and mask[cy][cx]

    rng = random.Random(seed)
    image = [[None] * W for _ in range(H)]
    for r in range(rows):
        for t in range(tiles_u):
            tile = seat_tile(small, bg, occupancy, rng, fg=fg,
                             mask_at=lambda x, y, t=t, r=r: lettered(t * tw + x, r * th + y))
            for y in range(th):
                image[r * th + y][t * tw:(t + 1) * tw] = tile[y]
    return image
