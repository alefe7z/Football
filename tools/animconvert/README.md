# animconvert — motion capture to game animations

Converts BVH motion capture (and, through Blender, FBX / glTF such as Mixamo
exports) into the game's `.anim` format, and exports game animations to BVH so
they can be viewed or edited in Blender.

Only the Python standard library is used by the converter itself. Blender is
needed only for FBX / glTF input.

## Quick start

```bash
# 1. look at a clip: joints, frame rate, and which joints drive the game skeleton
python3 tools/animconvert/animconvert.py info clip.bvh

# 2. convert it (here: a celebration for the goal scorer)
python3 tools/animconvert/animconvert.py bvh2anim clip.bvh \
    data/media/animations/celebration/happy_extreme/002_my_celebration.anim \
    --type special --var specialvar1=1 --var specialvar2=2

# 3. FBX / glTF / GLB (Mixamo and others): to BVH first, inside the sandbox
tools/animconvert/run_sandboxed.sh clip.fbx converted/

# export a game animation to BVH (open it in Blender: File > Import > BVH)
python3 tools/animconvert/animconvert.py anim2bvh \
    data/media/animations/celebration/happy_normal/000.anim celebration.bvh
```

`bvh2anim` options: `--start/--end` (source frames), `--step` (game frames
between keys, default 4 = 40 ms), `--up auto|Y|Z`, `--no-root-motion`,
`--keep-heading`, `--map role=joint` for unusual joint names (`info` lists the
roles), `--force` to overwrite.

## Where animations go and how the game picks them

The game loads every `.anim` under `data/media/animations/` at match start and
creates a mirrored copy of each. Selection uses the variables at the end of the
file and the movement of the `player` track:

| Kind | Folder | Variables |
| --- | --- | --- |
| Scorer's celebration | `celebration/happy_extreme/` | `type=special`, `specialvar1=1`, `specialvar2=2` |
| Teammates' celebration | `celebration/happy_normal/` | `type=special`, `specialvar1=1`, `specialvar2=1` |
| Conceding team | `celebration/sad_normal/` | `type=special`, `specialvar1=2`, `specialvar2=1` |

The incoming speed must match too: it is the root movement between the first
two keys (under 1.8 m/s is standing, 6 m/s or more is a sprint). The scorer
usually arrives sprinting, so a scorer celebration should start with a run.
When several animations fit, the game picks one at random.

Other kinds (saves, shots, passes) also need ball-touch data and more
variables; copy them from an existing animation of the same kind.

## How it works

1. `bvh.py` parses the file as untrusted input (limits below).
2. `retarget.py` computes the source joint positions frame by frame and builds
   each game bone's orientation from the matching source bone's direction plus
   a reference axis (knee and elbow bend, hip and shoulder lines). This does not
   depend on the source rest pose (T-pose or A-pose), bone lengths, units, axis
   convention or joint names (CMU, Mixamo, Blender and the game's own names are
   recognised; `--map` covers others). The body height is set from the feet so
   they touch the ground whatever the source proportions.
3. `gameanim.py` resamples to the game's 100 frames per second and writes the
   `.anim` file.

Accuracy, measured by the test suite: every game animation exported to BVH and
converted back matches the original within 0.1 mm per joint; through Blender
(BVH or FBX) within 0.4 cm.

## Safety

Files downloaded from the internet are untrusted.

- `bvh.py` caps file size (64 MB), joints (512), nesting (64), frames
  (200 000) and values (20 million); accepts only the BVH grammar; rejects
  non-finite and out-of-range numbers; never recurses; never executes anything
  from the file. Errors are reported without echoing file content. The test
  suite includes hostile files and a mutation fuzz test.
- FBX and glTF are complex binary formats read by Blender's native code, so
  `run_sandboxed.sh` runs Blender with bubblewrap: no network, empty
  environment, read-only system and input, writes only to the output folder,
  and limits on time, memory, processes and file size. Blender starts with
  `--factory-startup`; scripts embedded in files do not run. The BVH it writes
  is then read by the strict parser above. The sandbox lowers the risk; it is
  not a hard boundary (the kernel is shared), so prefer known sources.
- Only Blender, bubblewrap and python3-numpy (needed by Blender's FBX and glTF
  importers) come from outside the project, all from the distribution's
  official repository.

## Licences of motion data

Check the licence of every clip before adding it to the project:

- CMU Graphics Lab Motion Capture Database: described by CMU as free to use;
  confirm on its site.
- Mixamo (Adobe): needs an Adobe account; its terms allow use inside games but
  not redistributing the raw files. Read the current terms first.
- Recording yourself: no licence issue.
- Never use footage of broadcast matches.

## Tests

```bash
python3 -m unittest discover -s tools/animconvert/tests
```

They also run in CTest (`AnimConvert.PythonSuite`).
`examples/make_test_celebration.py` builds a synthetic clip with a skeleton
unlike the game's (T-pose, extra joints, centimetres, Y up) to exercise the
whole path; `celebration/happy_extreme/001_jump_arms_up.anim` was made from it.
