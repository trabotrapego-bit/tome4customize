"""Apply only to an isolated, already instrumented AI runtime under .win/ai."""
from pathlib import Path
import sys, hashlib, json
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
profile = (ROOT / ".win/ai" / sys.argv[1]).resolve()
assert profile.parent == (ROOT / ".win/ai").resolve() and (profile / "source-check.json").is_file()
module = profile / "runtime/game/modules/tome"
assert module.resolve().is_relative_to(profile) and not (profile / "runs.json").exists()
files = {}
trial = 'require("mod.class.combat.ArchmageTrial")'


def edit(rel, *pairs):
    path = module / rel
    assert path.resolve().is_relative_to(profile)
    src = path.read_text("utf8")
    for a, b in pairs:
        assert src.count(a)==1, (rel, a, src.count(a))
        src = src.replace(a,b)
    files[rel] = src


files["class/combat/ArchmageTrial.lua"] = (HERE/"ArchmageTrial.lua").read_text("utf8")
edit("class/interface/Combat.lua",
     ("function _M:combatTalentSpellDamage(t, base, max, explicit)\n\treturn Scaling.talent(self:getTalentLevel(t),base,max)",
      "function _M:combatTalentSpellDamage(t, base, max, explicit)\n\tlocal lv=self:getTalentLevel(t)\n\treturn "+trial+".damage(self,t,lv) or Scaling.talent(lv,base,max)"))
edit("class/combat/CombatPreview.lua",
     ("hi=S.talent(lv,profile.low,profile.high)", "hi=("+trial+".damage(a,t,lv) or S.talent(lv,profile.low,profile.high))"))
edit("class/combat/DamageCalculator.lua",
     ("function D.increase(c,k)", "function D.increase(c,k)\n\tc.trialInc="+trial+".inc(c)"),
     ("inc=inc+stat(s.damage_increased,k)", "inc=inc+c.trialInc+stat(s.damage_increased,k)"),
     ("local result=dispatch(k,parts[k])","local result=dispatch(k,parts[k],d)"))
edit("data/damage_types.lua", ("return Calc.resolve(c,function(k,amount)",
     """return Calc.resolve(c,function(k,amount,detail)
        if src==game.player then
            localstate.trial={bonus=c.trialInc or 0, base=detail.base, inc=detail.inc,
                more=detail.more, crit=detail.crit, raw=amount, id=t and t.id}
        end"""))
edit("class/ai/View.lua", ("r.bonuses=M.fields(o.wielder)",
     'r.bonuses=M.fields(o.wielder)\n        r.spellINC='+trial+'.item(o)'),
     ("r.rules=game.combat_rules",
      "r.rules=game.combat_rules\n        local trial="+trial+"""
        trial.verify(p)
        r.trial=trial.version
        r.trialChecked=trial.checked
        r.spellINC=trial.total(p)
        if detail and p.T_LIGHTNING and p:knowTalent(p.T_LIGHTNING) then
            local bolt=p:getTalentFromId(p.T_LIGHTNING)
            r.boltHigh=bolt.getDamage(p,bolt)
            r.boltLevel=p:getTalentLevel(bolt)
        end"""))
edit("class/ai/Trace.lua",("r.rules=game.combat_rules",
     "r.rules=game.combat_rules\n                r.trial=note.damstate and note.damstate.trial"))
for rel, src in files.items():
    (module/rel).write_text(src,"utf8",newline="\n")
checks = {rel:hashlib.sha256((module/rel).read_bytes()).hexdigest() for rel in files}
(profile/"trial-check.json").write_text(json.dumps(checks,indent=2),"utf8")
print("Isolated trial installed:", list(checks))
