#!/usr/bin/env bash
# Convert an untrusted FBX / glTF / GLB / BVH file to BVH with Blender inside a
# sandbox: no network, empty environment, read-only system, the input file
# read-only, writes only to the output folder, and limits on time, memory,
# processes and file size.
#
# Usage: tools/animconvert/run_sandboxed.sh <input file> <output folder>
# Needs: blender, bwrap (bubblewrap), prlimit, timeout.
#
# The sandbox lowers the risk of a malicious file; it is not a hard security
# boundary (the kernel is shared). Prefer files from known sources.
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 <input file> <output folder>" >&2
  exit 2
fi
input="$(realpath -e -- "$1")"
outdir="$(realpath -m -- "$2")"
tooldir="$(dirname "$(realpath -e -- "${BASH_SOURCE[0]}")")"
name="$(basename -- "$input")"
case "${name,,}" in
  *.fbx|*.glb|*.gltf|*.bvh) ;;
  *) echo "unsupported file type: $name" >&2; exit 2 ;;
esac
if [[ ! "$name" =~ ^[A-Za-z0-9._-]{1,128}$ ]]; then
  echo "rename the file to letters, digits, '.', '_' or '-' first" >&2
  exit 2
fi
for tool in blender bwrap prlimit timeout; do
  command -v "$tool" >/dev/null || { echo "missing: $tool" >&2; exit 2; }
done
# Blender may write anything into the output folder if a file subverts it, so
# the folder must be new or empty: nothing of yours sits next to its output.
if [[ -e "$outdir" && -n "$(ls -A -- "$outdir")" ]]; then
  echo "the output folder must be new or empty: $outdir" >&2
  exit 2
fi
mkdir -p -- "$outdir"
out_name="${name%.*}.bvh"

# A .gltf may reference side files (.bin, textures) next to it: they are not
# mounted, so only self-contained .glb/.fbx/.bvh files import completely.
timeout --kill-after=10s 300s \
  prlimit --as=$((6 * 1024 * 1024 * 1024)) --fsize=$((512 * 1024 * 1024)) --nproc=256 -- \
  bwrap \
    --ro-bind /usr /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --symlink usr/bin /bin --symlink usr/sbin /sbin \
    --ro-bind-try /etc/fonts /etc/fonts --ro-bind-try /etc/alternatives /etc/alternatives \
    --ro-bind-try /etc/ld.so.cache /etc/ld.so.cache \
    --proc /proc --dev /dev --tmpfs /tmp \
    --ro-bind "$tooldir/blender_to_bvh.py" /tool/blender_to_bvh.py \
    --ro-bind "$input" "/in/$name" \
    --bind "$outdir" /out \
    --chdir /out \
    --unshare-all --die-with-parent --new-session \
    --clearenv --setenv PATH /usr/bin --setenv HOME /tmp --setenv TMPDIR /tmp \
    blender -b --factory-startup -noaudio --python-exit-code 1 \
      --python /tool/blender_to_bvh.py -- "/in/$name" "/out/$out_name"

echo "wrote $outdir/$out_name"
