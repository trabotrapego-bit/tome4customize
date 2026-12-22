locale "ja_JP"
------------------------------------------------
section "tome-possessors/data/achievements/possessors.lua"

t("Bill Kill!", "ビル・キル！", "achievement name")
t("Kill your own Doomed Shade in the body of Bill.", "　ビルのボディで自身のカゲを倒した。", "_t")
t("Unneshasshhary Kryl'ty", "しょんなことしにゃくたって", "achievement name")
t("Kill Kryl'Feijan with the body of Shasshhiy'Kaish, or vice-versa.", "　クリル・フェイヤンのボディでシャッシィ・カイシュを倒した。もしくはその逆。", "_t")
t("Unneshasshhary Kryl'ty (Redux)", "しょんなことしにゃくたって－再び", "achievement name")
t("Kill High Paladin Aeryn with the body of Sun Paladin John.", "　太陽の騎士ジョンのボディでエアリンを倒した。", "_t")

------------------------------------------------
section "tome-possessors/data/birth/psionic.lua"

t("Possessor", "憑依術師", "birth descriptor name")
t("#CRIMSON#BEWARE: This class is very #{italic}#strange#{normal}# and may be confusing to play for beginners.#LAST#", "#CRIMSON#　注意：このクラスはとても#{italic}#特殊な#{normal}#クラスです。初心者には難しいかもしれません。#LAST#", "_t")
t("Possessors are a rare breed of psionics. Some call them body snatchers. Some call them nightmarish.", "　憑依術師は変わり種の超能力者です。ある者は肉体泥棒と呼び、またある者は悪夢の化身と呼んでいます。", "_t")
t("They are adept at stealing their foes corpses for their own use. Discarding their own bodies for a while to use other's.", "　彼らは敵の死体を盗み取る名人で、それを己が目的のために用います。一時的に自らの肉体を離れ、他者の体を使用するのです。", "_t")
t("Their most important stats are: Willpower and Cunning", "　意志と賢さが重要です。", "_t")
t("#GOLD#Stat modifiers:", "#GOLD#能力修正:", "_t")
t("#LIGHT_BLUE# * +2 Strength, +2 Dexterity, +0 Constitution", "#LIGHT_BLUE# *腕力＋２　機敏＋２", "_t")
t("#LIGHT_BLUE# * +0 Magic, +3 Willpower, +2 Cunning", "#LIGHT_BLUE# *意志＋３　賢さ＋２", "_t")
t("#GOLD#Life per level:#LIGHT_BLUE# -4", "#GOLD#レベル毎ＨＰ上昇:#LIGHT_BLUE# -4", "_t")

------------------------------------------------
section "tome-possessors/data/talents/psionic/battle-psionics.lua"

t("You are disarmed.", "今は武器が使えない。", "logPlayer")
t("You require a mainhand weapon and an offhand mindstar to use this talent.", "武器とマインドスター（逆手）を二刀流していないと使えない。", "logPlayer")
t("Psionic Disruption", "ディスラプション", "talent name")
t([[You imbue your offhand mindstar with wild psionic forces.
		While active you gain %d%% more of your mindstar's mindpower and mind critical chance.
		Each time you make a melee attack you also add a stack of Psionic Disruption to your target.
		Each stack lasts for %d turns and deals %0.2f mind damage over the duration (max %d stacks).
		If you do not have a one handed weapon and a mindstar equiped, but have them in your off set, you instantly automatically switch. The wild psionic powers are incompatible with the focused nature of psiblades.]], [[逆手に装備したマインドスターに荒れ狂う超能力を込めます。
		　起動中はマインドスターの精神パワーと精神クリティカル率は %d%% 増加します。
		　また、近接攻撃を行う毎に対象へ理力錯乱を付与します。
		　これは %d ターン持続し、スタック数１あたり精神属性の %0.2f ダメージを合計で与えます（最大スタック %d ）
		　主武器に片手武器、逆手にマインドスターを装備していない場合、副セットに該当する装備が準備されているなら
		　自動で即座に切り替わります。この狂暴な超能力は理力を集中するサイブレードと併用できません。]], "tformat")
t("Shockstar", "ショックスター", "talent name")
t([[You make a first attack with your mainhand for %d%% weapon damage.
		If the attack hits the target is distracted and you use that to violently slam your mindstar into it, dealing %d%% damage.
		The shock is so powerful the target is stunned for %d turns and all creatures around in radius %d are dazed for the same time.
		The stun and daze duration is dependant on the number of psionic disruption charges on the target, the given number is for 4 charges.
		If you do not have a one handed weapon and a mindstar equiped, but have them in your off set, you instantly automatically switch. The wild psionic powers are incompatible with the focused nature of psiblades.]], [[まず主武器で倍率 %d%% の攻撃を行います。
		　命中すると敵は怯むため、その機を逃さずマインドスターを思い切り叩きつけます。これは倍率 %d%% です。
		　この衝撃はとてつもないもので、対象は %d ターンスタンします。また、対象の半径 %d マス以内の全員が同じ時間だけ朦朧状態になります。
		　スタンと朦朧の持続時間は対象にスタックしている理力錯乱に依存します。
		　このタレント説明欄で表示されている持続時間はスタック数が４の場合です。
		　主武器に片手武器、逆手にマインドスターを装備していない場合、副セットに該当する装備が準備されているなら
		　自動で即座に切り替わります。この狂暴な超能力は理力を集中するサイブレードと併用できません。]], "tformat")
t("Dazzling Lights", "ブラインドライト", "talent name")
t([[Raising your mindstar in the air you channel a bright flash of light through it. Any creatures in radius %d is blinded for %d turns.
		If any foe in melee range is blinded by the effect you quickly use that to your advantage by striking them with a blow of your main hand weapon doing %d%% damage.
		If you do not have a one handed weapon and a mindstar equiped, but have them in your off set, you instantly automatically switch. The wild psionic powers are incompatible with the focused nature of psiblades.]], [[マインドスターを宙に掲げ、内部から閃光を放ちます。半径 %d マスの全員が %d ターン盲目状態になります。
		　隣接する敵がこの効果を受けた場合、その機を逃さず主武器で倍率 %d%% の攻撃を行います。
		　主武器に片手武器、逆手にマインドスターを装備していない場合、副セットに該当する装備が準備されているなら自動で即座に切り替わります。この狂暴な超能力は理力を集中するサイブレードと併用できません。]], "tformat")
t("Psionic Block", "サイコブロック", "talent name")
t([[You concentrate to create a psionic block field all around you for 5 turns.
		While the effect holds all damage against you have a %d%% chance to be fully ignored.
		When damage is cancelled you instinctively make a retaliation mind strike against the source, dealing %0.2f mind damage. (The retaliation may only happen 2 times per turn.)
		]], [[意識を集中し超能力の阻害シールドを自身の周囲に巡らせます。持続時間は５ターンです。
		　効果中はあらゆるダメージを %d%% の確率で無効化します。
		　無効化が発生した場合、反射的に攻撃者へ理力による反撃を行います。これは精神属性の %0.2f ダメージです。
		　反撃はターン毎に２回までしか発生しません。
		]], "tformat")

------------------------------------------------
section "tome-possessors/data/talents/psionic/body-snatcher.lua"

t("Bodies Reserve", "リザーブ", "talent name")
t([[Your mind is so powerful it can bend reality, providing you with an extra-natural #{italic}#storage#{normal}# for bodies you snatch.
		You can store up to %d bodies.]], [[強烈な精神力で現実を歪曲します。
		　盗み取った体の#{italic}#貯蔵上限#{normal}#が増加します。
		　現在肉体を %d 体まで保持しておけます。]], "tformat")
t("Psionic Minion", "サイコマリオネット", "talent name")
t("Not enough space to invoke your minion!", "召喚スペースがない！", "logPlayer")
t("%s (Psionic Minion)", "%s（マリオネット）", "tformat")
t([[You imbue a part of your own mind into a body without actually taking its form.
		The body will work as your minion for %d turns.
		Psionic minions can not heal in any way.
		When the effect ends the body is permanently lost.]], [[保持している体に精神の一部を送り込みます。その形態に変化はしません。
		　対象となった肉体は手下となって %d ターンの間活動します。
		　この手下のＨＰは何をしても回復しません。
		　効果が終了すると対象の肉体は消滅します。]], "tformat")
t("Psionic Duplication", "サイココピー", "talent name")
t([[When you store a body you also store %d more identical copies of it that you can use later.
		When you store a rare/unique/boss or higher rank creature you only get a third of the uses (but never less than one).]], [[肉体を入手した際に %d 体の同一コピーを作成して後のために保存しておきます。
		　レア・ユニーク・ボス以上のランクの肉体はこの１／３しかコピーできません（最低１体は保証されます）]], "tformat")
t("Cannibalize", "カニバル", "talent name")
t("You require need to assume a form first.", "形態変化していないと使えない。", "logPlayer")
t("Rank of body too low.", "死体のランクが低すぎる。", "logPlayer")
t([[When you assume a form you may cannibalize a body in your reserve to replenish your current body.
		You can only use bodies that are of same or higher rank for the effect to work and each time you heal a body the effect will be reduced by 33%% for that body.
		Your current body will heal for %d%% of the max life of the cannibalized one and you will also regenerate 50%% of this value as psi.
		The healing effect is more psionic in nature than a real heal. As such may things that prevent healing will not prevent cannibalize from working.
		Cannibalize is the only possible way to heal a body.
		]], [[肉体に乗り移っている時に、保管している体を貪って現在の肉体を回復できます。
		　この用途に用いる死体は、現在使っている肉体以上のランクでなくてはいけません。同じ肉体に対して、このタレントを使用する毎に回復量は３３％減少します。
		　現在使用中の肉体は、消費した体の最大ＨＰの %d%% 分ＨＰが回復します。
		　また、Ｐｓｉがこの値の５０％分徐々に回復していきます。
		　この回復効果は肉体的なものというよりも精神的な性質のものです。そのため、回復を禁止するような効果を無視して効力を発揮します。
		　他者の体のＨＰを回復するにはこの方法しかありません。
		]], "tformat")

------------------------------------------------
section "tome-possessors/data/talents/psionic/deep-horror.lua"

t("Mind Steal", "マインドスティール", "talent name")
t("%s resists the mind steal!", "%sはタレント奪取に抵抗した！", "logSeen")
t("%s has no stealable talents.", "%sから盗めるタレントがない。", "logPlayer")
t("Mind Steal", "マインドスティール", "_t")
t("Choose a talent to steal:", "奪うタレントを選択してください", "_t")
t([[Your mere presence is a blight in your foes minds. Using this link you are able to reach out and steal a talent from a target.
		For %d turns you will be able to use a random active (not passive, not sustained) talent from your target, and they will loose it.
		You may not steal a talent which you already know.
		The stolen talent will not use any resources to activate.
		At level 5 you are able to choose which talent to steal.
		The talent stolen will be limited to at most level %d.]], [[あなたの姿を目にするだけで敵の精神は異常をきたします。この性質を用いて対象の精神を侵食し、タレントを盗み取れます。
		　対象が有するランダムなアクティブ系タレント（パッシブやオンオフは駄目です）を %d ターン使用可能になります。対象は効果中、取られたタレントを忘れてしまいます。
		　自身が既に習得しているタレントは盗めません。
		　また、盗んだタレントはリソースを消費しません。
		　タレントレベル５からはどのタレントを盗むか選択できます。
		　盗んだタレントのレベルには制限が掛かり、最大でも %d レベルでしか使用できません。]], "tformat")
t("Spectral Dash", "ゴーストダッシュ", "talent name")
t([[For a brief moment your whole body becomes etheral and you dash into a nearby creature and all those in straight line behind it (in range %d).
		You reappear on the other side, with %d more psi and having dealt %0.2f mind damage to your targets.
		]], [[少しの間非実体化し、近場の相手に突進します。
		　経路上の敵は通り抜けます。射程は %d マスです。反対側に出現してＰｓｉが %d 回復し、対象へ精神属性の %0.2f ダメージを与えます。
		]], "tformat")
t("Writhing Psionic Mass", "サイキックボディ", "talent name")
t([[Your physical form is but a mere extension of your mind, you can bend it at will for %d turns.
		While under the effect you gain %d%% all resistances and have %d%% chance to ignore all critical hits.
		On activation you also remove up to %d physical or mental effects.
		]], [[あなたの肉体は精神の延長にすぎません。
		　好きなように変化させられます。持続時間は %d ターンです。
		　効果中は全ての耐性が %d%% 増加し %d%% の確率であらゆるクリティカルを無効化します。
		　使用時に物理・精神系の効果を %d 種類除去します。
		]], "tformat")
t("Ominous Form", "ミラーフォーム", "talent name")
t("You are already assuming a form.", "既に形態変化している。", "logPlayer")
t("%s resists your attack!", "%sは抵抗した！", "logPlayer")
t([[Your psionic powers have no limits. You are now able to assault a target and clone its body without killing it.
		The form is only temporary, lasting %d turns and subject to the same restrictions as your normal powers.
		While using a stolen form your health is bound to your target. (Your life%% will always be identical to your target's life%%)
		]], [[あなたの超能力は天井知らずです。
		　対象へ襲い掛かり、生かしたままその肉体を複製できます。
		　複製した体は一時的なもので %d ターン経過すると消滅します。
		　この複製は通常の肉体操作と同じ制限を受けます。
		　複製を使用している間、自身のＨＰは複製元に依存します（最大ＨＰに対する現在ＨＰの割合が、対象のものと常に等しくなります）
		]], "tformat")

------------------------------------------------
section "tome-possessors/data/talents/psionic/possession.lua"

t("Possession Talent %d", "憑依体タレント %d", "tformat")
t("You must assume a form to use that form's talents.", "憑依していなければ使用できない。", "logPlayer")
t([[When you assume a form, this talent will be replaced with one of the body's talents.
			The only use for this talent is to pre-organize your hotkeys bar.]], [[肉体を操作している間は、このタレントがその肉体のタレントに置き換わります。
			このタレント自体はショートカットキーの割り当てにしか使用しません。]], "tformat")
t("none", "なし", "_t")
t("\
%s%s%d)%s#LAST# (#LIGHT_BLUE#lv %d#LAST#, #LIGHT_RED#HP:%d/%d#LAST#)", "\
%s%s%d)%s#LAST# (#LIGHT_BLUE#レベル %d#LAST#　#LIGHT_RED#ＨＰ：%d/%d#LAST#)", "tformat")
t("Destroy Body", "肉体破棄", "talent name")
t("You have no stored bodies to delete.", "破棄する肉体がない。", "logPlayer")
t([[Discard a body from your psionic reserve.
		Bodies possessed:
		%s]], [[超能力で保存してある肉体を破棄します。
		
		・保管中の肉体
		%s]], "tformat")
t("Assume Form", "フォームチェンジ", "talent name")
t("You have no stored bodies to use.", "乗り移れる体がない。", "logPlayer")
t("#CRIMSON#A strange feeling comes over you as two words imprint themselves on your mind: '#{italic}#Not yet.#{normal}#'", "#CRIMSON#奇妙な感覚を覚えると共に、脳裏に言葉が焼き付いた「#{italic}#まだその時ではない#{normal}#」", "logPlayer")
t([[You call upon one of your reserve bodies, assuming its form.
		A body used this way may not be healed in any way.
		You can choose to exit the body at any moment by using this talent again, returning it to your reserve as it is.
		When you reach 0 life you are forced out of it and the shock deals %d%% of the maximum life of your normal body to you while reducing your movement speed by 50%% and your damage by 60%% for 6 turns.
		The cooldown only starts when you resume your normal form.
		While in another body all experience you gain still goes to you but will not be applied until you revert back.
		While in another body your currently equiped objects are #{italic}#merged#{normal}# in you, you can not take them of or wear new ones.
		Bodies possessed:
		%s]], [[保管してある肉体を呼び出してその体に変化します。
		　この用途に用いる肉体はどんな方法でもＨＰが回復しません。
		　このタレントを再度使用すればいつでも自身の体に戻れます。
		　使っていた体は解除時の状態で再び保存されます。
		　他者の肉体を使っている際にＨＰが０以下になると、元の体に戻ってしまいます。
		　このショックで自身の最大ＨＰの %d%% 分のダメージを受けます。
		　また、６ターンの間移動速度が５０％、与ダメージが６０％低下します。
		　このタレントのクールダウンは自身の体に戻った時に発生します。
		　他者の体を使っていても経験値は通常通りに入りますが、レベルアップの処理は自分の体に戻った際に行われます。
		　体を使っている時は装備品は自身と「融合」しており、装備の着脱はできません。
		
		・保管中の肉体
		%s]], "tformat")
t("Possess", "ポゼッション", "talent name")
t("You do not have enough room in your bodies storage.", "肉体保管に空きがない。", "logPlayer")
t("This creature is immune to possession.", "この相手には憑依できない。", "logPlayer")
t("You may not possess a creature which you summoned.", "自分で召喚した相手には憑依できない。", "logPlayer")
t("You may not possess a creature which has an expiration time or a master.", "存在時間が決まっていたり、主がいる相手には憑依できない。", "logPlayer")
t("You may not possess a creature of this rank (%s%s#LAST#).", "このランクの相手には憑依できない（%s%s#LAST#）", "logPlayer")
t("Possess", "ポゼッション", "_t")
t("Permanently learn to possess creatures of type #LIGHT_BLUE#%s#LAST# (you may only do that a few times, based on talent level) ?", "このタイプを憑依可能タイプに追加しますか？　#LIGHT_BLUE#%s#LAST#（回数制限があり、タレントレベルに依存）", "tformat")
t("No", "やめておく", "_t")
t("Yes", "実行する", "_t")
t("You may not possess this kind of creature.", "この手の相手には憑依できない。", "logPlayer")
t("You have no more room available to store a new body.", "これ以上肉体を保管できない。", "logPlayer")
t("Your target is dead!", "相手が死亡した！", "logPlayer")
t([[You cast a psionic web at a target that lasts for %d turns. Each turn it deals %0.2f mind damage.
		If the target dies with the web in place you will capture its body and store it in a hidden psionic reserve.
		At any further time you can use the Assume Form talent to temporarily shed your own body and assume your new form, strengths and weaknesses both.
		You may only use this power if you have room for a new body in your storage.

		You may only steal the body of creatures of the following rank %s%s#LAST# or lower.
		At level 3 up to rank %s%s#LAST#.
		At level 5 up to rank %s%s#LAST#.
		At level 7 up to rank %s%s#LAST#.

		You may only steal the body of creatures of the following types: #LIGHT_BLUE#%s#LAST#
		When you try to possess a creature of a different type you may learn this type permanently, you can do that %d more times.]], [[超能力ネットを対象へ投げます。これは %d ターン持続します。
		　毎ターン精神属性の %0.2f ダメージを与えます。これに捕らわれた相手が死亡すると、その死体を超能力で秘匿します。
		　フォームチェンジのタレントを使えば自分の肉体を一時離れて新たな体に変化し、その肉体の長所と短所両方を得ます。
		　肉体の保管に空きがなければ死体は入手できません。

		　ランクが %s%s#LAST# 以下の相手に対して肉体を入手できます。
		　タレントレベル３からはランク %s%s#LAST# まで。
		　タレントレベル５からはランク %s%s#LAST# まで。
		　タレントレベル７からはランク %s%s#LAST# まで。

		　また、肉体を奪取できるのは以下の種族タイプに限られます。
		#LIGHT_BLUE#%s#LAST#
		
		　上記に含まれない種族タイプの肉体を奪取しようと試みた場合、奪取可能な種族タイプに追加されます。
		　これは %d 回まで実行可能です。]], "tformat")
t("Self Persistence", "自我保持", "talent name")
t("When you assume the form of an other body you can still keep %d%% of the values (defences, crits, powers, save, ...) of your own body.", "他者の肉体を使っている時でも自身の能力値（回避、クリティカル率、パワー、セーブなど）の %d%% を保持しておけます。", "tformat")
t("Improved Form", "強化憑依", "talent name")
t([[When you assume the form of another body you gain %d%% of the values (defences, crits, powers, save, ...) of the body.
		In addition talents gained from bodies are limited to level %0.1f.]], [[他者の肉体に憑依している時に、その肉体の能力値（回避、クリティカル率、パワー、セーブなど）の %d%% を得ます。
		また、その肉体で使用するタレントのレベル上限が %0.1f になります。]], "tformat")
t("Full Control", "フルコントロール", "talent name")
t([[When you assume the form of an other body you gain more control over the body:
		- at level 1 you gain one more talent slot
		- at level 2 you gain one more talent slot
		- at level 3 you gain resistances and flat resistances
		- at level 4 you gain one more talent slot
		- at level 5 you gain all speeds (only if they are superior to yours)
		- at level 6+ you gain one more talent slot
		]], [[他者の肉体を使う際に、肉体への支配力が増します。
		
		　タレントレベル１でタレントスロットが増加します。
		　タレントレベル２でさらにスロットが増加します。
		　タレントレベル３でその肉体の耐性と固定ダメージ減少を得ます。
		　タレントレベル４でさらにスロットが増加します。
		　タレントレベル５でその肉体の速度を得ます（自身よりも速度が上の場合に限ります）
		　タレントレベル６以上でさらにスロットが増加します。
		]], "tformat")

------------------------------------------------
section "tome-possessors/data/talents/psionic/psionic-menace.lua"

t("You are disarmed.", "今は武器が使えない。", "logPlayer")
t("You require two mindstars to use this talent.", "マインドスターを二刀流していない。", "logPlayer")
t("Mind Whip", "マインドウィップ", "talent name")
t([[You lash out your psionic fury at a distant creature, doing %0.2f mind damage.
		The whip can cleave to one nearby foe.
		If you do not have two mindstars equiped, but have them in your off set, you instantly automatically switch. The wild psionic powers are incompatible with the focused nature of psiblades.]], [[感情のままに超能力を離れた相手に叩きつけて %0.2f の精神属性ダメージを与えます。
		　この攻撃は近場にいる敵１体を巻き込みます。
		　マインドスターを二刀流していない場合、副セットに該当する装備が準備されているなら自動で即座に切り替わります。
		　この狂暴な超能力は理力を集中するサイブレードと併用できません。]], "tformat")
t("Psychic Wipe", "Ｐｓｉワイプ", "talent name")
t([[You project ethereal fingers inside the target's brain.
		Over %d turns it will take %0.2f total mind damage and have its mental save reduced by %d.
		This powerful effect uses 130%% of your Mindpower to try to overcome your target's initial mental save.
		If you do not have two mindstars equiped, but have them in your off set, you instantly automatically switch. The wild psionic powers are incompatible with the focused nature of psiblades.]], [[不可視の指を対象の脳に差し込みます。
		　これにより %d ターンの間、合計で精神属性の %0.2f ダメージを受け、精神セーブが %d 低下します。
		　この強力な効果は付与時に対象の精神セーブに対して、自身の精神パワーの１３０％で判定を行います。
		　マインドスターを二刀流していない場合、副セットに該当する装備が準備されているなら自動で即座に切り替わります。
		　この狂暴な超能力は理力を集中するサイブレードと併用できません。]], "tformat")
t("Ghastly Wail", "ヘブンズロア", "talent name")
t([[You let your mental forces go unchecked for an instant. All foes in a radius %d are knocked 3 grids away from you.
		Creatures that fail a mental save are also dazed for %d turns and take %0.2f mind damage.
		If you do not have two mindstars equiped, but have them in your off set, you instantly automatically switch. The wild psionic powers are incompatible with the focused nature of psiblades.]], [[瞬時に精神力を開放します。
		　半径 %d マス以内の敵全員が３マスノックバックします。
		　精神セーブに失敗した相手はさらに %d ターン朦朧状態となり、精神属性の %0.2f ダメージを受けます。
		　マインドスターを二刀流していない場合、副セットに該当する装備が準備されているなら自動で即座に切り替わります。
		　この狂暴な超能力は理力を集中するサイブレードと併用できません。]], "tformat")
t("Finger of Death", "死の指先", "talent name")
t("#PURPLE##Source# shatters #Target#'s mind, utterly destroying it.", "#PURPLE##Source#は#Target#の精神を破壊し、息の根を止めた。", "logCombat")
t("#PURPLE##Source# shatters #Target#'s mind, utterly destroying it but has no room to store the body.", "#PURPLE##Source#は#Target#の精神を破壊し、息の根を止めた。だが肉体保管の空きがない。", "logCombat")
t("#CRIMSON#Target is not affected by ghastly wail!", "#CRIMSON#対象はヘブンズロアを受けていない！", "logPlayer")
t([[You point your ghastly finger at a foe affected by Ghastly Wail and send a psionic impulse to tell it to simply die.
		The target will take %d%% of the life it already lost as mind damage.
		On targets of rank boss or higher the damage is limited to %d.
		If the target dies from the Finger and is of a type you can already absorb it is directly absorbed into your bodies reserve.
		If you do not have two mindstars equiped, but have them in your off set, you instantly automatically switch. The wild psionic powers are incompatible with the focused nature of psiblades.]], [[ヘブンズロアを受けている相手に対して恐るべき指先を向け、テレパシーで死の命令を下します。
		　対象は既に受けているダメージの %d%% 分のダメージを精神属性として受けます。
		　ボス以上のランクの相手に対しては %d ダメージが上限となります。
		　この攻撃で対象が死亡した場合、相手が肉体の取得可能な種族タイプなら、そのまま体を保管します。
		　マインドスターを二刀流していない場合、副セットに該当する装備が準備されているなら自動で即座に切り替わります。
		　この狂暴な超能力は理力を集中するサイブレードと併用できません。]], "tformat")

------------------------------------------------
section "tome-possessors/data/talents/psionic/psionic.lua"

t("psionic", "超能力", "talent category")
t("possession", "ポゼッション", "talent type")
t("Learn to possess the bodies of your foes!", "　敵の体を乗っ取れるようになります！", "_t")
t("body snatcher", "ボディスナッチ", "talent type")
t("Manipulate your dead foes bodies for power and success!", "　敵の死体を操作して強大な力を手にします！", "_t")
t("psionic menace", "イビルサイキック", "talent type")
t("Laught terrible mind attacks to wear down your foes from afar with your double mindstars!", "　マインドスターを二刀流して精神攻撃を行い、敵をボロボロにします！", "_t")
t("psychic blows", "サイキックブロー", "talent type")
t("Wield a two handed weapon to channel your psionics into your foes' faces!", "　両手武器を用いて敵の顔面に理力を流し込みます！", "_t")
t("battle psionics", "バトルサイキック", "talent type")
t("Dual wield a one handed weapon and a mindstar to assail your enemies's minds and bodies!", "　片手武器とマインドスターを二刀流して、敵の心身を攻撃します。", "_t")
t("deep horror", "スパインチル", "talent type")
t("Through your psionic powers you become a nightmare for your foes.", "　超能力を用いて敵を脅かす存在となります。", "_t")
t("ravenous mind", "ハングリィ", "talent type")
t("Your mind hungers for pain and suffering! Feed it!", "　痛みと苦しみが我が魂の源！　食らってやる！", "_t")
-- old translated text
t("possession", "憑依", "_t")
t("body snatcher", "ボディスナッチ", "_t")
t("psionic menace", "イビルサイキック", "_t")
t("psychic blows", "サイキックブロー", "_t")
t("battle psionics", "バトルサイキック", "_t")
t("deep horror", "スパインチル", "_t")
t("ravenous mind", "ハングリィ", "_t")

------------------------------------------------
section "tome-possessors/data/talents/psionic/psychic-blows.lua"

t("You are disarmed.", "今は武器が使えない。", "logPlayer")
t("You require a two handed weapon to use this talent.", "このタレントには両手武器が必要だ", "logPlayer")
t("Psychic Crush", "サイコクラッシュ", "talent name")
t("%s's Psychic Image", "%sの理力残像", "tformat")
t("A temporary psionic imprint.", "　理力によって一時的に引きはがされた残像だ。", "_t")
t("#ROYAL_BLUE#%s's psychic imprint appears!", "#ROYAL_BLUE#%sの理力残像が出現した！", "logSeen")
t("%s resists the psychic blow!", "%sは抵抗した！", "logSeen")
t([[Using both your mind and your arms you propel your two handed weapon to deal a huge strike doing %d%% weapon mind damage.
		If the blow connects and the target fails a mental save there is %d%% chance that the blow was so powerful it ripped a psychic imprint off the target.
		It will appear nearby and serve you for %d turns.
		If you do not have a two handed weapon equiped, but have it in your off set, you instantly automatically switch.]], [[精神力と両の腕を用いて両手武器を叩きつけます。倍率 %d%% の強烈な攻撃で、精神属性です。
		　この攻撃が命中すると、対象は精神セーブの判定を行います。判定に失敗すると凄まじい衝撃により %d%% の確率で理力の残像を剥ぎ取ります。
		　この残像は %d ターンの間味方として戦ってくれます。
		　両手武器を装備していない場合、副セットに該当する装備が準備されているなら自動で即座に切り替わります。]], "tformat")
t("Force Shield", "フォースシールド", "talent name")
t([[You create a psionic shield from your weapon that prevents you from ever taking blows that deal more than %d%% of your maximum life and gives you %d%% evasion.
		In addition, each time you take a melee hit the attacker automatically takes revenge strike that deals %d%% weapon damage as mind damage. (This effect can only happen once per turn)
		If you do not have a two handed weapon equiped, but have it in your off set, you instantly automatically switch.]], [[武器から超能力シールドを展開します。これは最大ＨＰの %d%% を超えるダメージを防ぎ、さらに %d%% の身躱しを得ます。
		　さらに近接攻撃を受ける毎に攻撃者へ反撃を行います。これは倍率 %d%% で精神属性です。
		　反撃は１ターンにつき１回しか発生しません。
		　両手武器を装備していない場合、副セットに該当する装備が準備されているなら自動で即座に切り替わります。]], "tformat")
t("Unleashed Mind", "マインドウェーブ", "talent name")
t([[You concentrate your powerful psionic powers on your weapon and briefly unleash your fury.
		All foes in radius %d will take a melee attack dealing %d%% weapon damage as mind damage.
		Any psionic clones in the radius will have its remaining time extended by %d turns.
		If you do not have a two handed weapon equiped, but have it in your off set, you instantly automatically switch.]], [[超能力を武器に集め、瞬時に怒りを解き放ちます。
		　半径 %d マス以内の敵全員に倍率 %d%% の攻撃を精神属性として行います。
		　範囲内にいる理力の残像は存在時間が %d ターン延長します。
		　両手武器を装備していない場合、副セットに該当する装備が準備されているなら自動で即座に切り替わります。]], "tformat")
t("Seismic Mind", "マインドクエイク", "talent name")
t([[You shatter your weapon in the ground, projecting a psionic shockwave in a cone of radius %d.
		Any foes in the area will take %d%% weapon damage as mind damage.
		Any psionic clones hit will instantly shatter, exploding for %0.2f physical damage in radius 1.
		If you do not have a two handed weapon equiped, but have it in your off set, you instantly automatically switch.]], [[武器を地面に叩きつけ、精神波を放ちます。範囲は扇状の半径 %d マスです。
		　範囲内の敵全員に倍率 %d%% の攻撃を精神属性として行います。
		　理力の残像は範囲内にいる場合、爆発して半径１マスに物理属性の %0.2f ダメージを与えます。
		　両手武器を装備していない場合、副セットに該当する装備が準備されているなら自動で即座に切り替わります。]], "tformat")

------------------------------------------------
section "tome-possessors/data/talents/psionic/ravenous-mind.lua"

t("Sadist", "サディスト", "talent name")
t([[You feed on the pain of all foes in sight. For each one of them with life under 80%% you gain a stack of Sadist effect that increases your raw mindpower by %d.
		]], [[視界内の敵の苦しみを糧とします。
		　ＨＰが最大値の８０％未満である敵１体につき、サディストの効果を得ます。
		　スタック数１につき精神パワーが %d 増加します。
		]], "tformat")
t("Channel Pain", "ペインチャネル", "talent name")
t("#ORANGE#%s channels pain to %s!", "#ORANGE#%sは%sに痛みを伝播した！", "logSeen")
t("#ORANGE#%s channels pain!", "#ORANGE#%sは痛みを伝播した！", "logSeen")
t([[As long as you have at least a stack of Sadist whenever you take damage you use %d psi to harness your stacks of Sadist to divide the damage by your stacks + 1.
		Each time this happens a random foe in sight with 80%% or less life left will take a backlash of %d%% of the absorbed damage as mind damage.
		This effect can only happen once per turn and only triggers for hits over 10%% of your max life.]], [[このタレントの効果はサディストのスタック数が最低１はないと発動しません。ダメージを受けた際にＰｓｉを %d 消費してサディストのスタックを活用し、ダメージを軽減します。これによりそのダメージが１／（スタック数＋１）になります。
		　同時に、視界内の敵でＨＰが８０％以下の相手がランダムに１体選択され、無効化したダメージ分の %d%% を精神属性として与えます。
		　この効果は１ターンにつき１回しか発生しません。また、最大ＨＰの１０％を超えるダメージに対して発動します。]], "tformat")
t("Radiate Agony", "ペインウェイブ", "talent name")
t("You need a Sadist stack to use this talent.", "サディストのスタックが１以上ないと使えない。", "logPlayer")
t([[As long as you have at least a stack of Sadist you can radiate agony to all those you see in radius %d with 80%% or lower life left.
		For 5 turns their mind will be so focused on their own pain that they will deal %d%% less damage to you.]], [[このタレントの効果はサディストのスタック数が最低１はないと発動しません。
		　視界内の半径 %d マスに存在する、ＨＰが８０％以下のキャラクター全員に苦痛を振り撒きます。
		　５ターンの間、対象は痛みで気が散り、こちらへの与ダメージが %d%% 減少します。]], "tformat")
t("Torture Mind", "フィアーイメージ", "talent name")
t([[As long as you have at least a stack of Sadist you can mentally lash out at a target, sending horrible images to its mind.
		The target will reel from the effect for %d turns, rendering %d random talents unusable for the duration.]], [[このタレントの効果はサディストのスタック数が最低１はないと発動しません。対象の精神を攻撃し、脳裏におぞましい幻影を送り込みます。
		　相手は %d ターンの間フラフラになり、効果中はランダムなタレント %d 種を使用できなくなります。]], "tformat")

------------------------------------------------
section "tome-possessors/data/timed_effects.lua"

t("psionic", "超能力", "effect subtype")
t("possession", "憑依", "effect subtype")
t("Ominous Form", "ミラーフォーム", "_t")
t("You stole your current form and share damage and healing with it.", "現在の肉体は写し取ったもので、ダメージと回復を転写元と共有します。", "_t")
t("Assume Form", "フォームチェンジ", "_t")
t("You use the body of one of your fallen victims. You can not heal in this form.", "殺した相手の体に憑依しています。この形態ではＨＰが回復しません。", "_t")
t("#CRIMSON#While you assume a form you may not levelup. All exp gains are delayed and will be granted when you reintegrate your own body.", "#CRIMSON#憑依中はレベルアップしません。本来の体に戻った時にレベルアップ処理が行われます。", "_t")
t("#CRIMSON#Your body died! You quickly return to your normal one but the shock is terrible!", "#CRIMSON#肉体が破壊された！　すぐさま本来の体に戻ったがショックが大きい。", "say")
t("was killed by possession aftershock", "憑依体破壊時のショックで死亡した。", "_t")
t("Kryl-Feijan", "クリル・フェイヤン", "_t")
t("Your possessed body's eyelids briefly flutter, and a tear rolls down its cheek. You didn't tell it to do that.", "憑依体の目頭が熱くなり、頬を涙が伝った。そんな操作をした覚えはないのだが。", "_t")
t("Shasshhiy'Kaish", "シャッシィ・カイッシュ", "_t")
t("The flames surrounding Shasshhiy'Kaish slowly die as she falls to her knees.  \"Fiend...  and I thought #{italic}#I#{normal}# could cause suffering.  It's the one thing Eyalites always did best,\" she spits.  \"I heard what had happened to him, and my followers have given more than enough of their life to restore me after this.  All you've accomplished here - [cough] - is giving us a worthwhile new goal...  and target.  All will be repaid tenfold, Eyalite.\"  Her coughing grows weaker, until she abruptly bursts into flame; her ashes scatter into the wind.", "シャッシィ・カイシュを取り巻く炎が静かに消えていき、彼女は膝から崩れ落ちた。「汚らわしい化物め・・・『この手』でお前たちを痛めつけてやろうと思っていたのに。そういうのはイヤル人の専売特許だったわね」と吐き捨てる。「あの人に何があったのかは知ってるわ。信徒共から命は集まってる。ここからでも私が復活するのには十分すぎるくらいに。お前がここで－（咳き込む）－やらかしたおかげで新しい目標ができたわ。新しい宿敵もね。十倍にして返してあげる、イヤル人」咳き込む息が弱くなっていき、突如シャッシィ・カイシュは炎となって爆ぜた。灰が風に乗って散っていく。", "_t")
t("High Sun Paladin Aeryn", "太陽の高位騎士エアリン", "_t")
t("Aeryn's bewildered and terrified cries grow quiet, but...  your ears don't ring or hurt as screams of horror and rage surround you, louder than should be deafening.  When they shift to accusations, an unfamiliar guilt dominates your thoughts; you are forced to abandon your body before it can compel you to punish yourself.", "「信じられない」といったエアリンの悲鳴が消えていく。だが・・・恐ろしい怒号が周囲を取り巻く。鼓膜が裂けてもおかしくないのに、耳は痛まない。怒りの声が糾弾に変わると、謂れのない罪悪感が胸を占めた。この肉体は捨てるしかあるまい。さもなくば自ら命を絶ってしまう。", "_t")
t("stun", "スタン", "effect subtype")
t("Possession Aftershock", "憑依ショック", "_t")
t("The target is reeling from the aftershock of a destroyed possessed body, reducing damage by 60%%, reducing movement speed by 50%%.", "　憑依体を破壊されてショックを受けています。与ダメージが６０％低下し、移動速度が５０％減少しています。", "tformat")
t("#Target# is stunned!", "#Target#はスタンした！", "_t")
t("+Stunned", "+スタン", "_t")
t("#Target# is not stunned anymore.", "#Target#は意識がはっきりした。", "_t")
t("-Stunned", "-スタン", "_t")
t("possess", "憑依", "effect subtype")
t("mind", "精神", "effect subtype")
t("Possess", "ポゼッション", "_t")
t("The victim is snared in a psionic web that is destroying its mind and preparing its body for possession.  It takes %0.2f Mind damage per turn.", "　対象はサイキックウェブに絡めとられています。これは対象の精神を破壊し、憑依用の体として捕えようとします。ターン毎に精神属性の %0.2f ダメージを受けます。", "tformat")
t("#Target#'s mind is convulsing.", "#Target#の精神が不安定になった。", "_t")
t("#Target#'s mind is not convulsing anymore.", "#Target#の精神が安定した。", "_t")
t("#PURPLE##Source# shatters #Target#'s mind and takes possession of its body.", "#PURPLE##Source#は#Target#の精神を破壊し、肉体を乗っ取った。", "logCombat")
t("#PURPLE##Source# shatters #Target#'s mind, utterly destroying it.", "#PURPLE##Source#は#Target#の精神を破壊し、息の根を止めた。", "logCombat")
t("Psychic Wipe", "Ｐｓｉワイプ", "_t")
t("Ethereal fingers destroy the brain dealing %0.2f mind damage per turn and reducing mental save by %d.", "　不可視の指先で対象の脳を破壊しています。ターン毎に精神属性の %0.2f ダメージを受け、精神セーブが %d 低下しています。", "tformat")
t("#Target# suddently feels strange in the brain.", "#Target#は頭の中に奇妙な感じを覚えた。", "_t")
t("#Target# feels less strange.", "#Target#の奇妙な感じが消え去った。", "_t")
t("Ghastly Wail", "ヘブンズロア", "_t")
t("The target is dazed, rendering it unable to move, halving all damage done, defense, saves, accuracy, spell, mind and physical power. Any damage will remove the daze.", "　対象は朦朧状態で移動できません。与ダメージ、回避、各種セーブ、命中、物理・魔法・精神パワーが半減しています。ダメージを受けると復帰します。", "_t")
t("#Target# is dazed!", "#Target#は朦朧とした！", "_t")
t("+Dazed", "+朦朧", "_t")
t("#Target# is not dazed anymore.", "#Target#の意識ははっきりした。", "_t")
t("-Dazed", "-朦朧", "_t")
t("Mind Steal", "マインドスティール", "_t")
t("Stolen talent: %s", "%sのタレントを奪われています。", "tformat")
t("#Target# stole a talent!", "#Target#はタレントを奪った！", "_t")
t("#Target# forgot a talent.", "#Target#は奪ったタレントを忘れた。", "_t")
t("%s can not use %s because it was stolen!", "%sは%sを使えない！　奪われてしまっている！", "_t")
t("Writhing Psionic Mass", "サイキックボディ", "_t")
t("All resists increased by %d%%, chance to be crit reduced by %d%%.", "　全ての耐性が %d%% 増加。被クリティカル率 %d%% 低下。", "tformat")
t("#Target#'s body writhe in psionic energies!", "#Target#の体が理力を纏い、蠢く！", "_t")
t("#Target#'s body looks more at rest.", "#Target#の動きが落ち着いたようだ。", "_t")
t("damage", "ダメージ", "effect subtype")
t("Psionic Disruption", "ディスラプション", "_t")
t("%d stacks. Each stack deals %0.2f mind damage per turn.", "　スタック数は %d です。１スタック毎に精神属性の %0.2f ダメージを毎ターン受けます。", "tformat")
t("#Target# is disprupted by psionic energies!", "#Target#は理力の阻害を受けた！", "_t")
t("#Target# no longer tormented by psionic energies.", "#Target#は理力の阻害から解放された。", "_t")
t("Psionic Block", "サイコブロック", "_t")
t("%d%% chances to ignore damage and to retaliate with %0.2f mind damage.", "　確率 %d%% で被ダメージを無効化し、精神属性の %0.2f ダメージで近接反撃します。", "tformat")
t("#Target# is protected by a psionic block!", "#Target#はサイコブロックで身を守った！", "_t")
t("#Target# no longer protected by the psionic block.", "#Target#のサイコブロックが焼失した。", "_t")
t("#ROYAL_BLUE#The attack against %s is cancelled by a psionic block!", "#ROYAL_BLUE#%s への攻撃はサイコブロックで遮られた！", "logSeen")
t("Sadist", "サディスト", "_t")
t("Mindpower (raw) increased by %d.", "精神パワー（単純値）が %d 上昇しています。", "tformat")
t("#Target# is empowered by the suffering of others!", "#Target#は他者の苦しみを力に変えた！", "_t")
t("#Target# is no longer empowered.", "#Target#の力が消えた。", "_t")
t("Radiate Agony", "ペインウェイブ", "_t")
t("All damage reduced by %d%%.", "与ダメージが %d%% 減少。", "tformat")
t("#Target# focuses on pain!", "#Target#は痛みで集中できない！", "_t")
t("#Target# is no longer focusing on pain.", "#Target#の痛みが静まった。", "_t")
t("lock", "ロック", "effect subtype")
t("Tortured Mind", "フィアーイメージ", "_t")
t("%d talents unusable.", "　%d 種のタレントが使用不可です。", "tformat")
t("#Target# is tormented!", "#Target#の脳裏が恐怖に満ちる！", "_t")
t("#Target# is less tormented.", "#Target#は恐怖から解放された。", "_t")
t("%s can not use %s because of Tortured Mind!", "　%sはフィアーイメージの効果で「%s」が使えない！", "_t")

------------------------------------------------
section "tome-possessors/init.lua"

t("Possessor Bonus Class", "ボーナスクラス・憑依術師", "init.lua long_name")
t("Possessor class.", "憑依術師", "init.lua description")

------------------------------------------------
section "tome-possessors/overload/mod/dialogs/AssumeForm.lua"

t("Assume Form", "フォームチェンジ", "_t")
t("Possess Body", "憑依", "_t")
t("#SLATE##{italic}#Choose which body to assume. Bodies can never be healed and once they reach 0 life they are permanently destroyed.", "#SLATE##{italic}#憑依先を選んでください。憑依体のＨＰは回復せず、ＨＰが０になると破壊されます。", "_t")
t("Create Minion", "マリオネット生成", "_t")
t("Summon", "召喚生物", "_t")
t("#SLATE##{italic}#Choose which body to summon. Once the effect ends the body will be lost.", "#SLATE##{italic}#マリオネットにする体を選んでください。効果時間が切れると選択した体は破壊されます。", "_t")
t("Cannibalize Body", "肉体消費", "_t")
t("Cannibalize", "カニバル", "_t")
t("#SLATE##{italic}#Choose which body to cannibalize. The whole stack of clones will be destroyed.", "#SLATE##{italic}#消費する肉体を選んでください。選んだ体のストックは全て消滅します。", "_t")
t("Destroy Body", "体の破棄", "_t")
t("#SLATE##{italic}#Choose which body to destroy.", "#SLATE##{italic}#破棄する肉体を選んでください。", "_t")
t("You have no bodies to use.", "肉体を持っていません。", "logPlayer")
t("Discard Body", "憑依先の肉体破棄", "_t")
t("Destroy: %s", "%s を破棄", "tformat")
t("Destroy the most damage copy or all?", "一番ダメージを受けているものを破棄しますか？　それとも全て破棄しますか？", "_t")
t("Most damaged", "被ダメージ最大のもの", "_t")
t("All", "全", "_t")
t("Cancel", "キャンセル", "_t")
t("Destroy it?", "破棄しますか？", "_t")
t("Destroy", "破棄", "_t")
t("#AQUAMARINE#You cannot destroy a body you are currently possessing.", "#AQUAMARINE#憑依中の体は破棄できません。", "log")
t("#AQUAMARINE#You are already using that body!", "#AQUAMARINE#その体は使用中です！", "log")
t("%s%s (level %d) [Uses: %s]", "%s%s (レベル %d) [使用: %s]", "tformat")
t(" **ACTIVE**", " **アクティブ**", "_t")
t("Life: ", "ＨＰ: ", "_t")
t("#FFD700#Accuracy#FFFFFF#: ", "#FFD700#命中　　　#FFFFFF#：", "_t")
t("#0080FF#Defense#FFFFFF#:  ", "#0080FF#回避　　　#FFFFFF#：", "_t")
t("#FFD700#P. power#FFFFFF#: ", "#FFD700#物理パワー#FFFFFF#：", "_t")
t("#0080FF#P. save#FFFFFF#:  ", "#0080FF#物理セーブ#FFFFFF#：", "_t")
t("#FFD700#S. power#FFFFFF#: ", "#0080FF#魔法パワー#FFFFFF#：", "_t")
t("#0080FF#S. save#FFFFFF#:  ", "#0080FF#魔法セーブ#FFFFFF#：", "_t")
t("#FFD700#M. power#FFFFFF#: ", "#0080FF#精神パワー#FFFFFF#：", "_t")
t("#0080FF#M. save#FFFFFF#:  ", "#0080FF#精神セーブ#FFFFFF#：", "_t")
t("#00FF80#Str/Dex/Con#FFFFFF#:  ", "#00FF80#腕力／機敏／耐久#FFFFFF#:  ", "_t")
t("#00FF80#Mag/Wil/Cun#FFFFFF#:  ", "#00FF80#魔力／意志／賢さ#FFFFFF#:  ", "_t")
t("Cannibalize penalty: %d%%", "カニバルのペナルティ: %d%%", "tformat")
t("Resists: ", "耐性: ", "_t")
t("Hardiness/Armour: ", "重装度/アーマー：", "_t")
t("Size: ", "サイズ：", "_t")
t("Critical Mult: ", "クリティカル倍率: ", "_t")
t("Melee Retaliation: ", "近接反撃: ", "_t")
t("Passive Talents: ", "パッシブタレント: ", "_t")
t("Active Talents: ", "アクティブタレント: ", "_t")

------------------------------------------------
section "tome-possessors/overload/mod/dialogs/AssumeFormSelectTalents.lua"

t("Assume Form: Select Talents (max talent level %0.1f)", "フォームチェンジ: タレント選択(最大レベル %0.1f)", "tformat")
t("Possess Body", "憑依", "_t")
t("Cancel", "キャンセル", "_t")
t("#SLATE##{italic}#Your level of #LIGHT_BLUE#Full Control talent#LAST# is not high enough to use all the talents of this body. Select which to keep, your choice will be permanent for this body and its clones.", "#SLATE##{italic}#　#LIGHT_BLUE#フルコントロール#LAST#のタレントレベルが不十分で、この憑依体のタレントを全ては使えません。使用するタレントを選んでください。ここで決定すると変更は効かず、同じ憑依体のストックもこの選択に倣います。", "_t")

