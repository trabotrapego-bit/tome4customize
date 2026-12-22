# 07　按天赋树反查职业

[系统导读](README.md) · [职业及出生天赋](06-classes.md) · [精通和学习规则](02-talents.md)

在此页搜索树 ID 或职业英文名。点击 ID 跳到原版 `newTalentType`，同文件通常还负责载入树的具体天赋。要找每个天赋的实现，继续搜索该树的字符串 ID，或从[职业速查](06-classes.md)点选出生天赋。

**范围**　26 个采用静态天赋树表的子职业共有 335 条配置，涉及 200 个不同树 ID。包含 4 条需要档案解锁的配置，标有 ＊ 号。排除教学、None、动态的 Adventurer 和 Wanderer。表中未计种族、任务、物品、NPC 分配、后续购买及额外模块提供的树。倍率仅按出生表第二项加 1 得出。

**读表举例**　`technique/combat-training` 有 17 个静态职业引用，另有动态职业也可取得。改这棵树的天赋算法时，先看跨职业影响。如果只调整 Berserker，入口在 [其子职业的 talents_types · L65](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/warrior.lua#L65)。

[technique](#technique) · [cunning](#cunning) · [spell](#spell) · [wild-gift](#wild-gift) · [celestial](#celestial) · [corruption](#corruption) · [cursed](#cursed) · [chronomancy](#chronomancy) · [psionic](#psionic)

## technique

| 天赋树 ID | 开放 1.3 | 锁定 1.3 | 开放 1.0 | 锁定 1.0 |
| --- | --- | --- | --- | --- |
| [technique/2hweapon-assault · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L21) | Berserker、Wyrmic |  | Sun Paladin | Arcane Blade |
| [technique/agility · L52](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L52) |  | Archer |  |  |
| [technique/archery-training · L32](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L32) | Archer |  |  |  |
| [technique/archery-utility · L33](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L33) | Archer |  |  |  |
| [technique/assassination · L46](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L46) |  | Rogue |  |  |
| [technique/battle-tactics · L36](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L36) |  | Bulwark、Marauder |  |  |
| [technique/bloodthirst · L38](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L38) |  | Berserker |  | Marauder |
| [technique/buckler-training · L64](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L64) | Skirmisher |  |  |  |
| [technique/combat-techniques-active · L40](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L40) | Berserker、Bulwark、Brawler、Marauder | Rogue、Wyrmic | Archer、Arcane Blade | Shadowblade、Summoner、Sun Paladin |
| [technique/combat-techniques-passive · L41](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L41) | Berserker、Bulwark | Shadowblade | Archer、Brawler、Marauder、Sun Paladin | Arcane Blade |
| [technique/combat-training · L42](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L42) | Berserker、Bulwark、Archer、Rogue、Marauder、Skirmisher、Wyrmic、Reaver、Cursed、Temporal Warden |  | Arcane Blade、Brawler、Shadowblade、Summoner、Stone Warden、Sun Paladin、Mindslayer |  |
| [technique/conditioning · L91](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L91) | Berserker、Bulwark、Brawler、Marauder |  |  | Archer |
| [technique/dualweapon-attack · L28](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L28) | Rogue、Marauder |  | Shadowblade | Arcane Blade |
| [technique/duelist · L48](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L48) | Rogue、Marauder |  | Shadowblade |  |
| [technique/finishing-moves · L87](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L87) | Brawler |  |  |  |
| [technique/grappling · L88](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L88) |  | Brawler |  |  |
| [technique/magical-combat · L43](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L43) | Arcane Blade |  |  |  |
| [technique/marksmanship · L49](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L49) | Archer |  |  |  |
| [technique/mobility · L44](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L44) | Brawler、Rogue、Shadowblade、Marauder、Skirmisher |  | Archer |  |
| [technique/pugilism · L86](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L86) | Brawler |  |  |  |
| [technique/reflexes · L50](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L50) | Archer |  |  |  |
| [technique/shield-defense · L26](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L26) | Bulwark |  |  |  |
| [technique/shield-offense · L25](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L25) | Bulwark、Wyrmic |  | Sun Paladin | Arcane Blade |
| [technique/skirmisher-slings · L71](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L71) | Skirmisher |  |  |  |
| [technique/sniper · L53](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L53) |  | Archer |  |  |
| [technique/strength-of-the-berserker · L22](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L22) | Berserker |  |  |  |
| [technique/superiority · L35](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L35) |  | Berserker、Bulwark、Arcane Blade |  |  |
| [technique/throwing-knives · L47](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L47) | Rogue |  | Marauder |  |
| [technique/thuggery · L45](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L45) | Marauder |  |  |  |
| [technique/tireless-combatant · L78](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L78) | Skirmisher |  |  |  |
| [technique/unarmed-discipline · L89](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L89) |  | Brawler |  |  |
| [technique/unarmed-training · L90](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L90) | Brawler |  |  |  |
| [technique/warcries · L37](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L37) |  | Berserker、Bulwark |  |  |

## cunning

| 天赋树 ID | 开放 1.3 | 锁定 1.3 | 开放 1.0 | 锁定 1.0 |
| --- | --- | --- | --- | --- |
| [cunning/ambush · L30](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L30) |  | Shadowblade |  |  |
| [cunning/artifice · L34](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L34) |  | Rogue |  |  |
| [cunning/called-shots · L38](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L38) | Skirmisher |  |  |  |
| [cunning/dirty · L27](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L27) | Arcane Blade、Rogue、Marauder |  | Shadowblade | Berserker、Bulwark、Brawler |
| [cunning/lethality · L28](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L28) | Rogue、Shadowblade |  |  |  |
| [cunning/poisons · L25](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L25) | Rogue＊ | Skirmisher＊ |  | Archer＊、Marauder＊ |
| [cunning/scoundrel · L33](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L33) | Skirmisher | Rogue |  |  |
| [cunning/shadow-magic · L29](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L29) | Shadowblade |  |  |  |
| [cunning/stealth · L22](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L22) | Rogue、Shadowblade |  |  |  |
| [cunning/survival · L31](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L31) | Rogue、Marauder、Skirmisher |  | Berserker、Bulwark、Archer、Arcane Blade、Brawler、Shadowblade、Necromancer、Summoner、Oozemancer、Stone Warden、Mindslayer、Solipsist | Alchemist、Archmage、Wyrmic、Sun Paladin、Anorithil、Reaver、Corruptor、Cursed、Doomed、Paradox Mage、Temporal Warden |
| [cunning/tactical · L32](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L32) | Brawler | Marauder |  |  |
| [cunning/trapping · L23](../../original/lua-1.7.6/game/modules/tome/data/talents/cunning/cunning.lua#L23) | Rogue | Archer |  | Skirmisher |

## spell

| 天赋树 ID | 开放 1.3 | 锁定 1.3 | 开放 1.0 | 锁定 1.0 |
| --- | --- | --- | --- | --- |
| [spell/acid-alchemy · L48](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L48) | Alchemist |  |  |  |
| [spell/advanced-golemancy · L45](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L45) |  | Alchemist |  |  |
| [spell/aegis · L38](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L38) | Archmage |  | Arcane Blade |  |
| [spell/aether · L22](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L22) |  | Archmage |  |  |
| [spell/age-of-dusk · L65](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L65) |  | Necromancer |  |  |
| [spell/air · L29](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L29) | Arcane Blade、Archmage |  |  |  |
| [spell/animus · L69](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L69) | Necromancer |  |  |  |
| [spell/arcane · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L21) | Archmage |  |  |  |
| [spell/conveyance · L36](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L36) | Archmage |  | Arcane Blade、Shadowblade |  |
| [spell/death · L70](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L70) | Necromancer |  |  |  |
| [spell/deeprock · L78](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L78) |  | Stone Warden |  |  |
| [spell/divination · L37](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L37) | Archmage |  |  | Shadowblade |
| [spell/dreadmaster · L64](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L64) | Necromancer |  |  |  |
| [spell/earth · L25](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L25) | Arcane Blade、Archmage、Stone Warden |  |  |  |
| [spell/eldritch-shield · L76](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L76) | Stone Warden |  |  |  |
| [spell/eldritch-stone · L77](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L77) |  | Stone Warden |  |  |
| [spell/energy-alchemy · L50](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L50) |  | Alchemist |  |  |
| [spell/enhancement · L34](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L34) | Arcane Blade |  |  |  |
| [spell/eradication · L71](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L71) |  | Necromancer |  |  |
| [spell/explosives · L41](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L41) | Alchemist |  |  |  |
| [spell/fire · L23](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L23) | Arcane Blade、Archmage |  |  |  |
| [spell/fire-alchemy · L47](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L47) | Alchemist |  |  |  |
| [spell/frost-alchemy · L49](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L49) | Alchemist |  |  |  |
| [spell/glacial-waste · L67](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L67) | Necromancer |  |  |  |
| [spell/golemancy · L44](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L44) | Alchemist |  |  |  |
| [spell/grave · L66](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L66) | Necromancer |  |  |  |
| [spell/ice · L28](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L28) |  | Archmage |  |  |
| [spell/master-necromancer · L62](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L62) |  | Necromancer |  |  |
| [spell/master-of-bones · L60](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L60) | Necromancer |  |  |  |
| [spell/master-of-flesh · L61](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L61) | Necromancer |  |  |  |
| [spell/meta · L31](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L31) |  | Archmage |  |  |
| [spell/necrosis · L72](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L72) | Necromancer |  |  |  |
| [spell/nightfall · L63](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L63) | Necromancer |  |  |  |
| [spell/phantasm · L33](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L33) | Archmage |  | Shadowblade |  |
| [spell/rime-wraith · L68](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L68) |  | Necromancer |  |  |
| [spell/spectre · L73](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L73) | Necromancer |  |  |  |
| [spell/staff-combat · L53](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L53) | Alchemist |  |  |  |
| [spell/stone · L26](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L26) |  | Arcane Blade、Archmage、Stone Warden |  |  |
| [spell/stone-alchemy · L52](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L52) | Alchemist | Stone Warden |  |  |
| [spell/storm · L30](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L30) |  | Archmage |  |  |
| [spell/temporal · L32](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L32) | Archmage |  |  | Shadowblade |
| [spell/water · L27](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L27) | Archmage |  |  |  |
| [spell/wildfire · L24](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L24) |  | Archmage |  |  |

## wild-gift

| 天赋树 ID | 开放 1.3 | 锁定 1.3 | 开放 1.0 | 锁定 1.0 |
| --- | --- | --- | --- | --- |
| [wild-gift/antimagic · L23](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L23) | Oozemancer |  |  |  |
| [wild-gift/call · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L21) | Summoner、Wyrmic、Oozemancer、Stone Warden |  |  |  |
| [wild-gift/cold-drake · L33](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L33) | Wyrmic |  |  |  |
| [wild-gift/corrosive-blades · L43](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L43) |  | Oozemancer |  |  |
| [wild-gift/dwarven-nature · L47](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L47) | Stone Warden |  |  |  |
| [wild-gift/earthen-power · L45](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L45) | Stone Warden |  |  |  |
| [wild-gift/earthen-vines · L46](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L46) | Stone Warden |  |  |  |
| [wild-gift/eyals-fury · L44](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L44) |  | Oozemancer |  |  |
| [wild-gift/fire-drake · L32](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L32) | Wyrmic |  |  |  |
| [wild-gift/fungus · L30](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L30) |  | Oozemancer | Wyrmic |  |
| [wild-gift/harmony · L22](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L22) |  | Summoner |  | Wyrmic |
| [wild-gift/higher-draconic · L36](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L36) |  | Wyrmic |  |  |
| [wild-gift/mindstar-mastery · L37](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L37) | Summoner、Oozemancer |  |  |  |
| [wild-gift/moss · L40](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L40) | Oozemancer |  |  |  |
| [wild-gift/mucus · L38](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L38) | Oozemancer |  |  |  |
| [wild-gift/ooze · L39](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L39) | Oozemancer |  |  |  |
| [wild-gift/oozing-blades · L42](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L42) |  | Oozemancer |  |  |
| [wild-gift/sand-drake · L31](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L31) | Wyrmic |  |  |  |
| [wild-gift/slime · L29](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L29) | Oozemancer |  |  |  |
| [wild-gift/storm-drake · L34](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L34) | Wyrmic |  |  |  |
| [wild-gift/summon-advanced · L28](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L28) |  | Summoner |  |  |
| [wild-gift/summon-augmentation · L27](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L27) |  | Summoner |  |  |
| [wild-gift/summon-distance · L25](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L25) | Summoner |  |  |  |
| [wild-gift/summon-melee · L24](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L24) | Summoner |  |  |  |
| [wild-gift/summon-utility · L26](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L26) | Summoner |  |  |  |
| [wild-gift/venom-drake · L35](../../original/lua-1.7.6/game/modules/tome/data/talents/gifts/gifts.lua#L35) | Wyrmic |  |  |  |

## celestial

| 天赋树 ID | 开放 1.3 | 锁定 1.3 | 开放 1.0 | 锁定 1.0 |
| --- | --- | --- | --- | --- |
| [celestial/chants · L22](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L22) | Sun Paladin、Anorithil |  |  |  |
| [celestial/circles · L35](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L35) |  | Anorithil |  |  |
| [celestial/combat · L25](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L25) | Sun Paladin |  |  |  |
| [celestial/crusader · L27](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L27) |  | Sun Paladin |  |  |
| [celestial/eclipse · L36](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L36) | Anorithil |  |  |  |
| [celestial/glyphs · L30](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L30) |  | Anorithil |  |  |
| [celestial/guardian · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L21) |  | Sun Paladin |  |  |
| [celestial/hymns · L33](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L33) | Anorithil |  |  |  |
| [celestial/light · L24](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L24) | Sun Paladin、Anorithil |  |  |  |
| [celestial/radiance · L26](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L26) |  | Sun Paladin |  |  |
| [celestial/star-fury · L32](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L32) | Anorithil |  |  |  |
| [celestial/sun · L29](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L29) | Sun Paladin |  |  |  |
| [celestial/sunlight · L28](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L28) | Anorithil |  |  |  |
| [celestial/twilight · L31](../../original/lua-1.7.6/game/modules/tome/data/talents/celestial/celestial.lua#L31) | Anorithil |  |  |  |

## corruption

| 天赋树 ID | 开放 1.3 | 锁定 1.3 | 开放 1.0 | 锁定 1.0 |
| --- | --- | --- | --- | --- |
| [corruption/blight · L32](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L32) | Corruptor |  |  |  |
| [corruption/blood · L31](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L31) | Corruptor |  |  |  |
| [corruption/bone · L24](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L24) | Reaver | Corruptor |  |  |
| [corruption/curses · L26](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L26) | Corruptor | Reaver |  |  |
| [corruption/hexes · L25](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L25) | Corruptor | Reaver |  |  |
| [corruption/plague · L28](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L28) | Reaver、Corruptor |  |  |  |
| [corruption/reaving-combat · L30](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L30) | Reaver |  |  |  |
| [corruption/rot · L34](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L34) |  | Reaver |  |  |
| [corruption/sanguisuge · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L21) | Corruptor |  | Reaver |  |
| [corruption/scourge · L29](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L29) | Reaver |  |  |  |
| [corruption/shadowflame · L33](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L33) |  | Corruptor |  |  |
| [corruption/torment · L22](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L22) | Reaver、Corruptor |  |  |  |
| [corruption/vile-life · L27](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L27) |  |  |  | Reaver |
| [corruption/vim · L23](../../original/lua-1.7.6/game/modules/tome/data/talents/corruptions/corruptions.lua#L23) | Corruptor |  | Reaver |  |

## cursed

| 天赋树 ID | 开放 1.3 | 锁定 1.3 | 开放 1.0 | 锁定 1.0 |
| --- | --- | --- | --- | --- |
| [cursed/advanced-shadowmancy · L35](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L35) |  | Doomed |  |  |
| [cursed/cursed-form · L39](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L39) |  |  | Cursed、Doomed |  |
| [cursed/dark-sustenance · L29](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L29) | Doomed |  |  |  |
| [cursed/darkness · L31](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L31) | Doomed |  |  |  |
| [cursed/endless-hunt · L22](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L22) | Cursed |  |  |  |
| [cursed/fears · L42](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L42) |  | Doomed |  | Cursed |
| [cursed/force-of-will · L30](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L30) | Doomed |  |  |  |
| [cursed/gestures · L38](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L38) | Doomed |  |  |  |
| [cursed/gloom · L24](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L24) | Cursed |  |  |  |
| [cursed/one-with-shadows · L34](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L34) |  | Doomed |  |  |
| [cursed/predator · L26](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L26) | Cursed |  |  |  |
| [cursed/punishments · L33](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L33) | Doomed |  |  |  |
| [cursed/rampage · L25](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L25) |  | Cursed |  |  |
| [cursed/shadows · L32](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L32) | Doomed |  |  |  |
| [cursed/slaughter · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L21) | Cursed |  |  |  |
| [cursed/strife · L23](../../original/lua-1.7.6/game/modules/tome/data/talents/cursed/cursed.lua#L23) | Cursed |  |  |  |

## chronomancy

| 天赋树 ID | 开放 1.3 | 锁定 1.3 | 开放 1.0 | 锁定 1.0 |
| --- | --- | --- | --- | --- |
| [chronomancy/blade-threading · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L21) | Temporal Warden |  |  |  |
| [chronomancy/bow-threading · L22](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L22) | Temporal Warden |  |  |  |
| [chronomancy/chronomancy · L39](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L39) | Paradox Mage、Temporal Warden |  |  |  |
| [chronomancy/energy · L40](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L40) |  | Paradox Mage |  |  |
| [chronomancy/fate-weaving · L41](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L41) | Paradox Mage |  |  | Temporal Warden |
| [chronomancy/flux · L28](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L28) |  | Paradox Mage |  |  |
| [chronomancy/gravity · L29](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L29) | Paradox Mage |  |  |  |
| [chronomancy/guardian · L24](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L24) | Temporal Warden |  |  |  |
| [chronomancy/matter · L30](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L30) | Paradox Mage |  |  |  |
| [chronomancy/spacetime-folding · L31](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L31) | Paradox Mage、Temporal Warden |  |  |  |
| [chronomancy/spacetime-weaving · L42](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L42) | Paradox Mage、Temporal Warden |  |  |  |
| [chronomancy/speed-control · L32](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L32) | Paradox Mage、Temporal Warden |  |  |  |
| [chronomancy/spellbinding · L36](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L36) |  | Paradox Mage |  |  |
| [chronomancy/stasis · L33](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L33) |  | Paradox Mage |  | Temporal Warden |
| [chronomancy/temporal-combat · L23](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L23) | Temporal Warden |  |  |  |
| [chronomancy/temporal-hounds · L26](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L26) |  | Temporal Warden |  |  |
| [chronomancy/threaded-combat · L25](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L25) |  | Temporal Warden |  |  |
| [chronomancy/timeline-threading · L34](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L34) |  | Paradox Mage |  |  |
| [chronomancy/timetravel · L35](../../original/lua-1.7.6/game/modules/tome/data/talents/chronomancy/chronomancer.lua#L35) | Paradox Mage |  |  |  |

## psionic

| 天赋树 ID | 开放 1.3 | 锁定 1.3 | 开放 1.0 | 锁定 1.0 |
| --- | --- | --- | --- | --- |
| [psionic/absorption · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L21) | Mindslayer |  |  |  |
| [psionic/augmented-mobility · L25](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L25) | Mindslayer |  |  |  |
| [psionic/augmented-striking · L26](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L26) | Mindslayer |  |  |  |
| [psionic/charged-mastery · L36](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L36) |  | Mindslayer |  |  |
| [psionic/discharge · L42](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L42) |  | Solipsist |  |  |
| [psionic/distortion · L43](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L43) | Solipsist |  |  |  |
| [psionic/dream-forge · L52](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L52) |  | Solipsist |  |  |
| [psionic/dream-smith · L44](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L44) | Solipsist |  |  |  |
| [psionic/dreaming · L53](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L53) | Solipsist |  |  |  |
| [psionic/feedback · L55](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L55) | Solipsist |  |  |  |
| [psionic/finer-energy-manipulations · L28](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L28) | Mindslayer |  |  |  |
| [psionic/focus · L24](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L24) | Mindslayer |  |  |  |
| [psionic/kinetic-mastery · L34](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L34) |  | Mindslayer |  |  |
| [psionic/mentalism · L54](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L54) | Solipsist |  |  |  |
| [psionic/nightmare · L45](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L45) |  | Solipsist |  |  |
| [psionic/projection · L22](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L22) | Mindslayer |  |  |  |
| [psionic/psi-fighting · L23](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L23) | Mindslayer |  |  |  |
| [psionic/psychic-assault · L46](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L46) | Solipsist |  |  |  |
| [psionic/slumber · L47](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L47) | Solipsist |  |  |  |
| [psionic/solipsism · L48](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L48) | Solipsist |  |  |  |
| [psionic/thermal-mastery · L35](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L35) |  | Mindslayer |  |  |
| [psionic/thought-forms · L49](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L49) | Solipsist |  |  |  |
| [psionic/voracity · L27](../../original/lua-1.7.6/game/modules/tome/data/talents/psionic/psionic.lua#L27) | Mindslayer |  |  |  |

＊ 这四项均为 `cunning/poisons`，需要档案键 `rogue_poisons`。[建角处理 · L259](../../original/lua-1.7.6/game/modules/tome/dialogs/Birther.lua#L259) 会按每个职业的定义分别设置开放状态和精通。

[返回职业速查](06-classes.md)
