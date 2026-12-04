"""Strict, bounded reader and writer for BVH motion capture files.

BVH files downloaded from the internet are untrusted input. This reader:
- caps the file size, joint count, nesting depth, frame count and values;
- accepts only a fixed grammar (no includes, no expressions, no code);
- rejects non-finite or absurd numbers instead of propagating them;
- parses iteratively (no recursion), so deep nesting cannot exhaust the stack.
Errors raise BvhError with a line number and never echo large file content.
Only the Python standard library is used.
"""

import math
import re

MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_JOINTS = 512
MAX_DEPTH = 64
MAX_FRAMES = 200_000
MAX_VALUES = 20_000_000
MAX_ABS_VALUE = 1.0e6
MIN_FRAME_TIME = 0.0005  # 2000 fps
MAX_FRAME_TIME = 1.0

_NAME_RE = re.compile(r"^[A-Za-z0-9_:.\-]{1,64}$")
_CHANNELS = {
    "Xposition", "Yposition", "Zposition",
    "Xrotation", "Yrotation", "Zrotation",
}


class BvhError(ValueError):
    pass


class Joint:
    __slots__ = ("name", "parent", "offset", "channels", "end_site", "children")

    def __init__(self, name, parent):
        self.name = name
        self.parent = parent  # index into Bvh.joints, or -1 for the root
        self.offset = (0.0, 0.0, 0.0)
        self.channels = []
        self.end_site = None  # offset of the End Site, if any
        self.children = []


class Bvh:
    def __init__(self):
        self.joints = []
        self.frame_time = 0.0
        self.frames = []  # list of lists of floats, one per frame

    def index(self, name):
        for i, j in enumerate(self.joints):
            if j.name == name:
                return i
        return -1

    def channel_count(self):
        return sum(len(j.channels) for j in self.joints)


def _number(token, line):
    # float() also accepts 'nan', 'inf' and '1_0'; reject those explicitly.
    if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", token):
        raise BvhError(f"line {line}: expected a number")
    value = float(token)
    if not math.isfinite(value) or abs(value) > MAX_ABS_VALUE:
        raise BvhError(f"line {line}: number out of range")
    return value


def parse(text):
    """Parse BVH text. Returns a Bvh or raises BvhError."""
    if len(text) > MAX_FILE_BYTES:
        raise BvhError("file too large")
    lines = text.splitlines()
    tokens = []  # (token, line number) for the hierarchy part
    motion_line = None
    for n, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if stripped.upper() == "MOTION":
            motion_line = n
            break
        for tok in stripped.split():
            tokens.append((tok, n))
    if motion_line is None:
        raise BvhError("no MOTION section")

    bvh = Bvh()
    pos = 0

    def take(expected=None):
        nonlocal pos
        if pos >= len(tokens):
            raise BvhError("unexpected end of hierarchy")
        tok, line = tokens[pos]
        pos += 1
        if expected is not None and tok != expected:
            raise BvhError(f"line {line}: expected {expected}")
        return tok, line

    take("HIERARCHY")
    tok, line = take()
    if tok != "ROOT":
        raise BvhError(f"line {line}: expected ROOT")

    stack = []  # joint indices; -2 marks an End Site block
    pending = ("ROOT", line)
    names = set()
    while True:
        kind, line = pending
        if kind in ("ROOT", "JOINT"):
            name, nline = take()
            if not _NAME_RE.match(name):
                raise BvhError(f"line {nline}: invalid joint name")
            if name in names:
                raise BvhError(f"line {nline}: duplicate joint name")
            if len(bvh.joints) >= MAX_JOINTS:
                raise BvhError("too many joints")
            if len(stack) >= MAX_DEPTH:
                raise BvhError("hierarchy too deep")
            names.add(name)
            parent = stack[-1] if stack else -1
            if parent == -2:
                raise BvhError(f"line {nline}: joint inside End Site")
            joint = Joint(name, parent)
            bvh.joints.append(joint)
            idx = len(bvh.joints) - 1
            if parent >= 0:
                bvh.joints[parent].children.append(idx)
            take("{")
            take("OFFSET")
            joint.offset = tuple(_number(take()[0], nline) for _ in range(3))
            take("CHANNELS")
            ctok, cline = take()
            if not ctok.isdigit() or not (0 <= int(ctok) <= 6):
                raise BvhError(f"line {cline}: invalid channel count")
            chans = [take()[0] for _ in range(int(ctok))]
            if any(c not in _CHANNELS for c in chans) or len(set(chans)) != len(chans):
                raise BvhError(f"line {cline}: invalid channels")
            joint.channels = chans
            stack.append(idx)
        elif kind == "End":
            take("Site")
            take("{")
            take("OFFSET")
            end = tuple(_number(take()[0], line) for _ in range(3))
            if not stack or stack[-1] < 0:
                raise BvhError(f"line {line}: End Site without joint")
            bvh.joints[stack[-1]].end_site = end
            take("}")
        # what follows: JOINT, End, or closing braces
        while True:
            if pos >= len(tokens):
                if stack:
                    raise BvhError("unclosed joint")
                break
            tok, tline = tokens[pos]
            if tok == "}":
                pos += 1
                if not stack:
                    raise BvhError(f"line {tline}: unbalanced brace")
                stack.pop()
                continue
            break
        if not stack:
            if pos != len(tokens):
                raise BvhError("only one ROOT is supported")
            break
        tok, tline = take()
        if tok not in ("JOINT", "End"):
            raise BvhError(f"line {tline}: unexpected token")
        pending = (tok, tline)

    # MOTION
    rest = lines[motion_line:]
    if len(rest) < 2:
        raise BvhError("truncated MOTION section")
    m = re.fullmatch(r"\s*Frames:\s*(\d{1,7})\s*", rest[0])
    if not m:
        raise BvhError(f"line {motion_line + 1}: expected 'Frames: N'")
    count = int(m.group(1))
    if not 1 <= count <= MAX_FRAMES:
        raise BvhError("frame count out of range")
    m = re.fullmatch(r"\s*Frame Time:\s*(\S+)\s*", rest[1])
    if not m:
        raise BvhError(f"line {motion_line + 2}: expected 'Frame Time: T'")
    bvh.frame_time = _number(m.group(1), motion_line + 2)
    if not MIN_FRAME_TIME <= bvh.frame_time <= MAX_FRAME_TIME:
        raise BvhError("frame time out of range")
    channels = bvh.channel_count()
    if channels == 0 or count * channels > MAX_VALUES:
        raise BvhError("too much motion data")
    data_lines = [l for l in rest[2:] if l.strip()]
    if len(data_lines) < count:
        raise BvhError("fewer frames than declared")
    for i in range(count):
        values = data_lines[i].split()
        if len(values) != channels:
            raise BvhError(f"frame {i}: expected {channels} values")
        bvh.frames.append([_number(v, motion_line + 3 + i) for v in values])
    return bvh


def load(path):
    with open(path, "rb") as f:
        data = f.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise BvhError("file too large")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise BvhError("file is not UTF-8 text") from None
    return parse(text)


def write(bvh, path):
    out = ["HIERARCHY"]

    def emit(idx, depth):
        j = bvh.joints[idx]
        pad = "\t" * depth
        out.append(f"{pad}{'ROOT' if j.parent == -1 else 'JOINT'} {j.name}")
        out.append(f"{pad}{{")
        out.append(f"{pad}\tOFFSET {j.offset[0]:.6f} {j.offset[1]:.6f} {j.offset[2]:.6f}")
        out.append(f"{pad}\tCHANNELS {len(j.channels)} {' '.join(j.channels)}")
        for c in j.children:
            emit(c, depth + 1)
        if j.end_site is not None:
            e = j.end_site
            out.append(f"{pad}\tEnd Site")
            out.append(f"{pad}\t{{")
            out.append(f"{pad}\t\tOFFSET {e[0]:.6f} {e[1]:.6f} {e[2]:.6f}")
            out.append(f"{pad}\t}}")
        out.append(f"{pad}}}")

    emit(0, 0)
    out.append("MOTION")
    out.append(f"Frames: {len(bvh.frames)}")
    out.append(f"Frame Time: {bvh.frame_time:.6f}")
    for frame in bvh.frames:
        out.append(" ".join(f"{v:.6f}" for v in frame))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
