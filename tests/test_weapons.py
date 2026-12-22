"""Which bones a hero holds weapons with."""
from source2_tools.core import weapons as W


def bones(*rows):
    names = [r[0] for r in rows]
    return names, [names.index(p) if p else -1 for _n, p in rows]


HANDS = (("root", None), ("hand_L", "root"), ("hand_R", "root"))


def test_one_weapon_bone():
    n, p = bones(*HANDS, ("weaponPivot", "root"), ("weapon", "weaponPivot"), ("weaponTip", "weapon"),
                 ("weapon_target_hand_R", "hand_R"))
    assert W.weapon_bones(n, p, {"weapon": 5.0, "weaponTip": 1.0, "hand_R": 9.0}) == {"R": "weapon"}


def test_a_gun_in_each_hand():
    n, p = bones(*HANDS, ("weapon_hand_L", "hand_L"), ("magazine_L", "weapon_hand_L"), ("weapon_hand_R", "hand_R"),
                 ("weaponHier_JNT", "root"))
    assert W.weapon_bones(n, p, {"weapon_hand_L": 8.0, "magazine_L": 1.0, "weapon_hand_R": 9.0}) == {
        "L": "weapon_hand_L", "R": "weapon_hand_R"}


def test_weights_decide_between_candidates():
    n, p = bones(*HANDS, ("weapon", "root"), ("weapon_hand_R", "hand_R"), ("weapon_hand_L", "hand_L"))
    assert W.weapon_bones(n, p, {"weapon_hand_R": 3.0}) == {"R": "weapon_hand_R"}
    assert W.weapon_bones(n, p, {"weapon": 3.0}) == {"R": "weapon"}


def test_without_weights_the_weapon_bone_wins():
    n, p = bones(*HANDS, ("weapon", "root"), ("weapon_hand_R", "hand_R"))
    assert W.weapon_bones(n, p, {}) == {"R": "weapon"}
    n, p = bones(*HANDS, ("weapon_bone", "hand_R"))
    assert W.weapon_bones(n, p, {}) == {"R": "weapon_bone"}


def test_no_weapon():
    n, p = bones(*HANDS, ("weaponHier_JNT", "root"), ("holster_gun_0", "root"))
    assert W.weapon_bones(n, p, {"holster_gun_0": 4.0}) == {}


def test_subtree():
    n, p = bones(*HANDS, ("weapon_hand_L", "hand_L"), ("magazine_L", "weapon_hand_L"))
    assert W.subtree(n, p, "weapon_hand_L") == {"weapon_hand_L", "magazine_L"}
