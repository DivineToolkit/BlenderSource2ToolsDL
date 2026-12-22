"""Which bones of a hero skeleton hold its weapons (pure python).

Heroes hold a weapon on ``weapon`` (moved by the animations) or on a bone in the hand (``weapon_hand_R``,
``weapon_bone_R``, ``gun_base`` ...), one per hand for heroes with two.
"""
from __future__ import annotations

import re
from typing import Dict, List, Mapping, Sequence, Set

__all__ = ["subtree", "weapon_bones"]

_WEAPON = re.compile(r"weapon|gun", re.I)
_HELPER = re.compile(r"ik|target|hier|pivot|tip|end$|aim|holster|attach", re.I)
_LIMB = re.compile(r"(?:^|_)(?:hand|arm_lower)_([LR])$", re.I)
_MIN_SHARE = 0.1        # of the most used weapon bone's weight


def _children(parents: Sequence[int]) -> Dict[int, List[int]]:
    out: Dict[int, List[int]] = {}
    for i, p in enumerate(parents):
        out.setdefault(p, []).append(i)
    return out


def subtree(names: Sequence[str], parents: Sequence[int], bone: str) -> Set[str]:
    """``bone`` and everything under it."""
    kids, todo, out = _children(parents), [list(names).index(bone)], set()
    while todo:
        i = todo.pop()
        out.add(names[i])
        todo += kids.get(i, [])
    return out


def _side(names, parents, i) -> str:
    """The hand (or forearm) a weapon bone hangs from: "L", "R" or ""."""
    m = _LIMB.search(names[parents[i]]) if parents[i] >= 0 else None
    return m.group(1).upper() if m else ""


def weapon_bones(names: Sequence[str], parents: Sequence[int], weights: Mapping[str, float]) -> Dict[str, str]:
    """``{"L" / "R": bone}``.  ``weights``: summed skin weight per bone of the hero's meshes; it picks the bones the
    hero's own weapons use, most used first.  A single ``weapon`` bone counts as the right hand's."""
    found = []
    for i, n in enumerate(names):
        exact = n.lower() == "weapon"
        side = "R" if exact else _side(names, parents, i)
        if not side or not _WEAPON.search(n) or _HELPER.search(n):
            continue
        found.append((sum(weights.get(b, 0.0) for b in subtree(names, parents, n)), exact, side, n))
    if not found:
        return {}
    most = max(f[0] for f in found)
    if most <= 0:
        found = [f for f in found if f[1]] or found
    out: Dict[str, str] = {}
    for w, _exact, side, n in sorted(found, key=lambda f: (-f[0], not f[1], f[2] != "R")):
        if w >= most * _MIN_SHARE:
            out.setdefault(side, n)
    return out
