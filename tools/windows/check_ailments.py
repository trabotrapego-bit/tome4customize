"""Catch legacy rule drift before starting the real engine tests."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "overhaul/game/modules/tome"


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def read(relative):
    return (MODULE / relative).read_text(encoding="utf8")


def main():
    rule = "poe2-v2"
    check(f'combat_rules = "{rule}"' in read("init.lua"), "Wrong save metadata")
    check(f'version = "{rule}"' in read("class/combat/CombatScaling.lua"), "Wrong runtime version")
    launcher = (ROOT / "tools/windows/run.py").read_text(encoding="utf8")
    check(f'WORK / "play-{rule}"' in launcher, "Wrong Windows play directory")

    system = read("class/combat/AilmentSystem.lua")
    projectors = read("data/damage_types.lua")
    families = set(re.findall(r"^\s*(\w+)=\{base=", system, re.M))
    declared = set(re.findall(r'ailments=\{[^}]*\},[^\n]+\n\s*name[^\n]+type\s*=\s*"(\w+)"', projectors))
    check({"FIREBURN", "ICE", "PHYSICAL_STUN", "POISON", "WEAPON_STUN"} <= families,
          "A marked hit was disconnected")
    check(not (families | declared).intersection("PHYSICAL COLD FIRE NATURE LIGHTNING MIND".split()),
          "An unmarked base type has acquired ailments")
    for name in families:
        check(f'"{name}"' in projectors, f"Missing projector registration for {name}")
    # A second check against a save would reintroduce an application roll.
    files = [MODULE / "data/damage_types.lua"]
    for directory in ("data/talents", "data/timed_effects", "data/general", "class"):
        files.extend((MODULE / directory).rglob("*.lua"))
    gate = re.compile(r":crossTierEffect\(|:checkHit\([^\n]*:combat(?:Physical|Mental|Spell)Resist\(")
    for path in files:
        for match in gate.finditer(path.read_text(encoding="utf8")):
            raise SystemExit(f"Obsolete status gate in {path.relative_to(MODULE)}: {match.group()}")
    print(f"{rule}: {len(families)} marked hits, {len(declared)} compound projectors, {len(files)} files checked")


if __name__ == "__main__":
    main()
