"""DMX animation reader (``DmeChannelsClip`` with ``DmeVector3Log`` / ``DmeQuaternionLog`` channels targeting a
joint's ``DmeTransform`` position / orientation) -> ``NamedAnimation`` (Source space, local, inches).

The DMX skeleton is already in Source space, so no axis conversion is needed (unlike glTF).
"""
from __future__ import annotations

import math
import os
from typing import List, Mapping, Optional, Sequence, Set

from ..scene import AnimFrame, quat_normalize
from . import dmx
from .gltf import NamedAnimation, _slerp

HIDDEN_SCALE = 0.02          # a bone scaled below this shows nothing
MOVED_DISTANCE = 12.0         # inches; body bones stay well below this


def _joint_names(root):
    """Joint names (parent-first) and parent indices from the file's DmeModel skeleton."""
    sk = root.get("skeleton")
    names, parents = [], []
    if sk is None:
        return names, parents

    def walk(el, parent):
        for c in el.get("children") or []:
            if c.type != "DmeJoint":
                continue
            names.append(c.name)
            parents.append(parent)
            walk(c, len(names) - 1)
    walk(sk, -1)
    return names, parents


def _layer(log):
    layers = log.get("layers") or []
    return layers[0] if layers else None


def _interp(times, values, t, is_quat):
    n = len(times)
    if n == 0:
        return None
    if n == 1 or t <= times[0]:
        return values[0]
    if t >= times[-1]:
        return values[-1]
    lo, hi = 0, n - 1
    while hi - lo > 1:
        mid = (lo + hi) >> 1
        if times[mid] <= t:
            lo = mid
        else:
            hi = mid
    dt = times[lo + 1] - times[lo]
    u = (t - times[lo]) / dt if dt > 0 else 0.0
    a, b = values[lo], values[lo + 1]
    if is_quat:
        return _slerp(tuple(a), tuple(b), u)
    return tuple(a[i] + (b[i] - a[i]) * u for i in range(3))


def load_animations(path, names: Optional[List[str]] = None, fps: Optional[float] = None) -> List[NamedAnimation]:
    """Read every animation clip of a DMX AnimFile (usually one per file)."""
    root = dmx.load(path)
    jnames, parents = _joint_names(root)
    index = {n: i for i, n in enumerate(jnames)}
    alist = root.get("animationList")
    out = []
    if alist is None:
        return out
    for clip in alist.get("animations") or []:
        tf = clip.get("timeFrame")
        start = float(tf.get("start", 0.0)) if tf is not None else 0.0
        dur = float(tf.get("duration", 0.0)) if tf is not None else 0.0
        rate = fps or float(clip.get("frameRate", 30.0) or 30.0)
        tracks = {}
        for ch in clip.get("channels") or []:
            tgt = ch.get("toElement")
            attr = ch.get("toAttribute")
            log = ch.get("log")
            if tgt is None or log is None or attr not in ("position", "orientation"):
                continue
            lay = _layer(log)
            if lay is None:
                continue
            times = [float(x) for x in lay.get("times")]
            tracks.setdefault(tgt.name, {})[attr] = (times, list(lay.get("values")), attr == "orientation")
        if not tracks:
            continue
        tmax = dur
        for tr in tracks.values():
            for times, _v, _q in tr.values():
                if times:
                    tmax = max(tmax, times[-1] - start) if dur <= 0 else tmax
        bone_names = list(jnames)
        bparents = list(parents)
        for nm in tracks:
            if nm not in index:  # animated transform not in the skeleton (should not happen)
                index[nm] = len(bone_names)
                bone_names.append(nm)
                bparents.append(-1)
        cname = clip.name or "".join(p for p in [] ) or ""
        base = path.replace("\\", "/").rsplit("/", 1)[-1]
        if base.lower().endswith(".dmx"):
            base = base[:-4]
        anim = NamedAnimation(name=cname or base, fps=rate, bones=bone_names, parents=bparents, duration=tmax)
        if names is not None and anim.name not in names:
            continue
        nframes = max(1, int(round(tmax * rate)) + 1)
        for f in range(nframes):
            t = start + f / rate
            fr = AnimFrame()
            for nm, tr in tracks.items():
                if "position" not in tr or "orientation" not in tr:
                    continue
                p = _interp(*tr["position"][:2], t, False)
                q = _interp(*tr["orientation"][:2], t, True)
                fr.transforms[index[nm]] = (tuple(p), quat_normalize(tuple(q)))
            anim.frames.append(fr)
        out.append(anim)
    return out


def _is_additive(positions, rest) -> bool:
    """Additive clips hold offsets, so most of their bones sit near zero instead of at their rest position."""
    ratios = sorted(math.hypot(*v[0]) / math.hypot(*rest[b]) for b, v in positions.items()
                    if b in rest and math.hypot(*rest[b]) > 1.0)
    return bool(ratios) and ratios[len(ratios) // 2] < 0.5


def prop_bones(folder, rest: Mapping[str, Sequence[float]], skip=(), still=()) -> Set[str]:
    """Bones that some clip below ``folder`` scales to nothing (how heroes hide a prop that is part of their body
    mesh) or moves far from where they rest on their parent (a crossbow taken from the back into the hands).

    ``rest``: the hero's bones and their rest position on the parent.  ``skip``: files to leave out (the render
    meshes), relative to ``folder``.  ``still``: bones whose moves don't count (body, cloth)."""
    skip = {os.path.normcase(os.path.join(folder, *s.split("/"))) for s in skip}
    rest = {b.lower(): p for b, p in rest.items()}
    still = {b.lower() for b in still}
    out = set()
    for at, _dirs, files in os.walk(folder):
        for name in files:
            path = os.path.join(at, name)
            if not name.lower().endswith(".dmx") or os.path.normcase(path) in skip:
                continue
            try:
                alist = dmx.load(path).get("animationList")
            except (dmx.DmxError, OSError):
                continue
            for clip in alist.get("animations") or [] if alist is not None else []:
                positions = {}
                for ch in clip.get("channels") or []:
                    bone, log, attr = ch.get("toElement"), ch.get("log"), ch.get("toAttribute")
                    if attr not in ("scale", "position") or bone is None or log is None:
                        continue
                    lay = _layer(log)
                    values = lay.get("values") if lay is not None else None
                    if not values:
                        continue
                    if attr == "position":
                        positions[bone.name.lower()] = values
                    elif min(values) < HIDDEN_SCALE:
                        out.add(bone.name.lower())
                if _is_additive(positions, rest):
                    continue
                out.update(b for b, v in positions.items() if b in rest and b not in still and b not in out
                           and max(math.dist(p, rest[b]) for p in v) > MOVED_DISTANCE)
    return out
