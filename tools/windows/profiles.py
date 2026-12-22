"""Compile simple, deterministic talent damage curves for use in map previews.

This only reads literal parameters. Never execute talent actions in a tooltip.
After changing a talent, rerun and inspect the generated table. Special cases live
next to the runtime evaluator or on the talent as combat_profile.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2] / "overhaul/game/modules/tome"
OUT = ROOT / "class/combat/TalentCurves.lua"
TYPES = "PHYSICAL FIRE COLD LIGHTNING ACID NATURE BLIGHT MIND LIGHT DARKNESS TEMPORAL ARCANE THAUM".split()
CURVE = re.compile(r'combatTalent(Spell|Mind|Physical|Weapon)Damage\(\s*t\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*\)')
# The projector is the authority. A mention of an EFF_ constant can be a
# prerequisite, a removal or a self buff and cannot grant an on-hit status.
MARKED = set(re.findall(r'^\s*(\w+)=\{base=', (ROOT / "class/combat/AilmentSystem.lua").read_text(encoding="utf8"), re.M))
MARKED.update(re.findall(r'ailments=\{[^}]+\},[^\n]+\n\s*name[^\n]+type\s*=\s*"(\w+)"',
                         (ROOT / "data/damage_types.lua").read_text(encoding="utf8")))


def profiles_header(raw):
    action = re.split(r'(?m)^\s*info\s*=', raw)[0]
    kinds = re.findall(r'\bDamageType\.(\w+)', action)
    return next((k for k in kinds if k in MARKED), None)


def profiles():
    for path in sorted((ROOT / "data/talents").rglob("*.lua")):
        for raw in re.split(r'(?m)^\s*newTalent\s*\{', path.read_text(encoding="utf8"))[1:]:
            header = re.split(r'(?m)^\s*(?:action|passives|activate)\s*=', raw)[0]
            name = re.search(r'\bshort_name\s*=\s*"([^"]+)"',header) or re.search(r'\bname\s*=\s*"([^"]+)"',header)
            if not name or re.search(r'\bmode\s*=\s*"(?:sustained|passive)"',header):
                continue
            tid = "T_" + re.sub("[ ']", "_", name[1].upper())
            curve = CURVE.search(header[header.index('getDamage'):]) if 'getDamage' in header else None
            if not curve:
                curve = CURVE.search(raw)
            if not curve or any('..' in v for v in curve.groups()):
                continue
            category, base, high = curve.groups()
            if category == 'Weapon':
                if not re.search(r'attackTarget|archeryShoot|attackWith|dualStrike',raw):
                    continue
                dtype = "weapon"
            else:
                kinds = re.findall(r'damDesc\(\s*self\s*,\s*DamageType\.(\w+)',raw)
                kinds += re.findall(r'DamageType\.(\w+)', raw)
                dtype = next((k for k in kinds if k in TYPES),None)
                if not dtype:
                    continue
            extra = []
            if 'archeryShoot' in raw:
                extra.append("ranged=true")
            if 'addEffect(' in raw:
                extra.append("ground=true")
            origin = profiles_header(raw)
            if origin:
                extra.append(f'origin="{origin}"')
            if 'do_wet=true' in raw:
                extra.append("do_wet=true")
            if not re.search(r'getDam(?:age)?\s*=\s*function\s*\(self,\s*t\)\s*return\s*self:combatTalent\w+Damage\([^)]+\)\s*end',header):
                extra.append("conditional=true")
            fields = [f'kind="{dtype}"',f'category="{category}"',f'low={base}',f'high={high}',*extra]
            yield tid, ", ".join(fields)


def main():
    items = dict(profiles())
    rows = ['-- Generated from the ToME talent definitions by tools/windows/profiles.py.', 'return {']
    for tid, spec in sorted(items.items()):
        rows.append(f'\t["{tid}"]={{{spec}}},')
    rendered = "\n".join(rows+['}', ''])
    if '--check' in sys.argv:
        if OUT.read_text(encoding="utf8") != rendered:
            raise SystemExit('Refresh TalentCurves.lua using tools/windows/profiles.py')
    else:
        OUT.write_text(rendered, encoding="utf8", newline="\n")
    print(len(items), 'static talent curves')


if __name__ == '__main__':
    main()
