"""Export one Exploration attempt from the public journal, including manual card review."""
import argparse
from functools import partial
from pathlib import Path
import csv
from collections import defaultdict
import json
import re
import shutil
from statistics import mean, median, quantiles
from runner import CardTimeline, Journal, JOURNAL, RUN
from recordings import EXPLORATION, reviewed
from telemetry import AMOUNT, SINGLE, Attempt, STATUS, damage, rates

ELEMENTS = {
    "physical": "物理", "acid": "酸性", "fire": "火焰", "nature": "自然",
    "lightning": "闪电", "blight": "枯萎", "mind": "精神", "cold": "冰冷",
    "light": "光明", "darkness": "黑暗", "arcane": "奥术", "temporal": "时空",
}

def save_csv(folder, name, headings, lines):
    with (folder / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as dst:
        writer = csv.writer(dst)
        writer.writerow(headings.split())
        writer.writerows(lines)


def zone_output(timing):
    totals = defaultdict(lambda: [0, 0, 0])
    for zone, level, _, _, duration, amount, _ in timing:
        row = totals[level, zone]
        row[0] += 1
        row[1] += duration
        row[2] += amount
    for (level, zone), (windows, seconds, total) in totals.items():
        result = rates(level, seconds, total)
        yield [level, zone, windows, seconds, total, result["turn"], result["dps"]]


def rank_distribution(enemies):
    """Weight individual observations, not unit names or medians."""
    groups = defaultdict(list)
    for level, rank, _, *stats in enemies:
        groups[level, rank].extend(stats[-1])
    for (level, rank), values in sorted(groups.items()):
        q1, q2, q3 = quantiles(values, method="inclusive") if len(values) > 1 else values * 3
        yield [level, rank, len(values), min(values), q1, q2, q3, max(values)]


def sorcerer_hit(text, player="Linden"):
    """Keep all credited boss hits, including the last one before the victory save."""
    hit = re.fullmatch(r"(.+?) hits (Argoniel|Elandar) for (.+)\.", text)
    if not hit:
        return
    total = damage(text, player)
    if total is None:
        return
    absorbed = defaultdict(int)
    for amount, where in re.findall(r"\((\d+) (absorbed|to bones|to ice)\)", hit[3]):
        absorbed[where] += int(amount)
    return [hit[2], hit[1], total, absorbed["absorbed"], absorbed["to bones"], absorbed["to ice"]]


def zone_detail(timing, player="Linden"):
    """Compare incoming damage and uncertain targets over the same timed windows."""
    rows = defaultdict(lambda: [0, [], 0, 0])
    for zone, level, _, _, duration, _, messages in timing:
        row = rows[level, zone]
        row[0] += duration
        for text in messages.split(" / "):
            _, incoming, value = text.partition(f" hits {player} for ")
            if incoming:
                match = AMOUNT.search(value) or SINGLE.match(value)
                if match:
                    row[1].append(int(match[1]))
            elif " hits Something for " in text:
                row[2] += damage(text, player) or 0
            if text.startswith(f"{player}'s Volley hits "):
                row[3] += damage(text, player) or 0
    for (level, zone), (seconds, received, unknown, volley) in rows.items():
        yield [level, zone, seconds, len(received), sum(received), max(received, default=0),
               round(sum(received)*100/seconds, 2), unknown, volley]


def pending_level(previous, kind, info, player="Linden"):
    """Level before a killing blow whose damage line follows the level-up notice."""
    if kind in ("clock", "zone", "session"):
        return None
    if kind == "msg":
        welcome = STATUS.match(info)
        if welcome and welcome[2] == player:
            # Prox granted two consecutive levels in one action.
            return previous or max(1, int(welcome[1]) - 1)
        if info.startswith((f"{player} shoots!", f"{player} uses ", f"{player} casts ",
                            f"{player} wears ", "Resting starts", "Ran for ")):
            return None
    return previous


def shot_equipment(info, bow, quiver, player="Linden"):
    """Use the visible capacity and damage tooltip for named arrow stacks."""
    if info.startswith(f"{player} wears"):
        item = info.partition(": ")[2].removesuffix(".")
        if "longbow" in item or item == "Surefire":
            bow = item
        elif "quiver of " in item or re.search(r"\(\d+/\d+, \d+-\d+ power, \d+ apr\)$", item):
            quiver = item
    return bow, quiver


def export(player="Linden"):
    number, out = next((n, p) for (n, name), p in EXPLORATION.items() if name == player)
    save = partial(save_csv, out)
    (out / "panels").mkdir(parents=True, exist_ok=True)
    checked = reviewed(out / "verified.txt")
    run = Attempt(number, player, mode="Exploration")
    cards, history, timing, messages = [], [], [], []
    final_hits = []
    bow = "elm longbow"
    quiver = {"Linden": "quiver of elm arrows (19/19, 16-23 power, 5 apr)",
              "Alder": "quiver of elm arrows (18/18, 16-22 power, 5 apr)"}[player]
    shot_crit = re.compile(re.escape(player) + r"'s Shoot performs a ranged critical strike against (.+)!")
    shot_hit = re.compile(re.escape(player) + r"'s Shoot hits (.+?) for (.+)\.")
    shots, groups = [], defaultdict(list)
    deaths = []
    zones = defaultdict(lambda: [None, None, 0, 0, 0, 0])
    # One row per uninterrupted stay. Only HUD observations provide XP.
    visits, entries = [], defaultdict(int)
    critical = set()
    prior_level = None
    timeline = CardTimeline()
    active = False
    for batch in Journal(JOURNAL).replay_batches():
        for kind, info in batch["events"]:
            if kind == "msg" and info.startswith("Character control switched to "):
                if info == f"Character control switched to {player}.":
                    active = True
                elif any(info == f"Character control switched to {p}." for _, p in EXPLORATION):
                    active = False
            if not active:
                continue
            prior_level = pending_level(prior_level, kind, info, player)
            if kind == "hud" and info["name"] != player:
                active = False
                break
            if kind == "session":
                critical.clear()
                run.split()
            elif kind == "card":
                filename, modified, automatic = info
                if not filename.startswith(str(number-2)) or not Path(filename).stem.isdecimal():
                    continue
                reading = checked.get(filename, automatic)
                dest = out / "panels" / filename
                if not dest.exists() and (RUN / "cards" / filename).exists():
                    shutil.copyfile(RUN / "cards" / filename, dest)
                count, player_level = timeline.at(filename, run)
                run.record_card(reading, count, run.zone, run.recent)
                flag = "待核对" if not reading else "是" if run.samples[-1][-1] else "残血" if reading[4] != 100 else "重复"
                if reading:
                    lv, rank, name, hp, pct = reading
                    flag = run.non_enemy(name) or flag
                else:
                    lv = rank = name = hp = pct = ""
                cards.append([count, player_level, run.zone, lv, rank, name, hp, pct, flag,
                              "panels/" + filename, "人工" if filename in checked else "识别" if reading else ""])
            else:
                if kind in ("msg", "clock", "zone"):
                    history.append(json.dumps([kind, info], ensure_ascii=False))
                if kind == "clock":
                    start = run._start
                    prev = run.levels.get(start[1], {}) if start else {}
                    run.emit(kind, info)
                    if start:
                        now, lv, zone = start
                        row = run.levels.get(lv, {})
                        dt = row.get("seconds", 0) - prev.get("seconds", 0)
                        if dt:
                            timing.append([zone, lv, "%02d:%02d" % divmod(now, 60), info, dt,
                                           row["total"] - prev.get("total", 0), " / ".join(messages)])
                    messages = []
                else:
                    previous = run.deaths
                    before_kills = run.kills
                    run.emit(kind, info)
                    if run.zone:
                        area = zones[run.zone]
                        if not visits or visits[-1][0] != run.zone:
                            entries[run.zone] += 1
                            visits.append([run.zone, entries[run.zone], batch["at"], batch["at"],
                                           None, None, None, None, 0, 0, 0, 0])
                        visit = visits[-1]
                        visit[3] = batch["at"]
                        if kind == "hud" and info.get("xp") is not None and info["zone"] == run.zone:
                            if visit[4] is None:
                                visit[4:6] = info["level"], info["xp"]
                            visit[6:8] = info["level"], info["xp"]
                        if area[0] is None:
                            area[0] = run.level
                        area[1] = run.level
                        area[2] += run.kills - before_kills
                        area[3] += run.deaths - previous
                        visit[8] += run.kills - before_kills
                        visit[9] += run.deaths - previous
                        if kind == "msg":
                            area[4] += "stop reason: at exit" in info
                            area[5] += "There is nowhere left to explore" in info
                            visit[10] += "stop reason: at exit" in info
                            visit[11] += "There is nowhere left to explore" in info
                    if kind == "msg":
                        if run.deaths != previous:
                            tail = [s for _, s in run.recent if f" hits {player} for " in s][-4:]
                            deaths.append([run.deaths, batch["at"], run.level, run.zone, run.kills,
                                           info, " / ".join(tail)])
                        messages.append(info)
                        if run.zone == "High Peak: The Sanctum" and (hit := sorcerer_hit(info, player)):
                            final_hits.append([len(history), prior_level or run.level, *hit, info])
                        bow, quiver = shot_equipment(info, bow, quiver, player)
                        crit = shot_crit.fullmatch(info)
                        if crit:
                            critical.add(crit[1])
                        hit = shot_hit.fullmatch(info)
                        if hit:
                            is_crit = hit[1] in critical
                            critical.discard(hit[1])
                            total = damage(info, player)
                            physical = re.findall(r"\b(\d+) physical\b", hit[2])
                            if total is None or not physical or hit[1] == "Iceblock":
                                continue
                            def component(element):
                                return sum(map(int, re.findall(r"\b(\d+) " + element + r"\b", hit[2])))
                            key = (prior_level or run.level, bow, quiver, "暴击" if is_crit else "未见暴击提示")
                            values = (*map(component, ELEMENTS), total)
                            shots.append([*key, run.zone, hit[1], *values, info])
                            groups[key].append(values)
                        if info == f"{player} shoots!":
                            critical.clear()
        if active:
            timeline.mark(batch["offset"], run)
    if not active and not history:
        raise RuntimeError(f"{player} is not in the public journal")
    summary = run.summary()
    save("output-by-level", "玩家等级 战斗计时日历秒 计时总伤害 每标准回合总输出 每日历秒总输出",
         [[lv, *[run.levels.get(lv, {}).get(k, "") for k in ("seconds", "total", "turn", "dps")]]
          for lv in range(1,run.level + 1)])
    save("timed-combat", "区域 玩家等级 起始 结束 日历秒 总伤害 公开消息", timing)
    save("output-by-zone", "玩家等级 区域 有效计时段 战斗计时日历秒 计时总伤害 每标准回合总输出 每日历秒总输出",
         zone_output(timing))
    save("combat-by-zone", "玩家等级 区域 战斗计时日历秒 命中玩家行数 承伤总计 最大单行承伤 每标准回合承伤 未知目标输出 齐射输出",
         zone_detail(timing, player))
    save("deaths", "死亡序号 采集时间 玩家等级 区域 累计击杀 游戏死亡消息 最近四条受击消息", deaths)
    save("sanctum-hits", "公开事件行号 玩家等级 目标 来源 日志伤害 吸收 骨盾分担 冰块分担 公开消息", final_hits)
    save("zone-progress", "区域 首见等级 最近等级 可归属击杀 死亡 自动探索抵达出口次数 无处可探索提示次数",
         [[zone, *values] for zone, values in zones.items()])
    save("zone-visits", "区域 第几次停留 开始观测 最后观测 首见等级 首见经验百分比 末见等级 末见经验百分比 可归属击杀 死亡 自动探索抵达出口次数 无处可探索提示次数",
         visits)
    parts = " ".join(ELEMENTS.values())
    medians = " ".join(name + "中位数" for name in ELEMENTS.values())
    save("shoot-events", f"玩家等级 弓 箭矢 暴击 区域 目标 {parts} 合计 公开消息", shots)
    save("shoot-by-gear", f"玩家等级 弓 箭矢 暴击 命中数 {medians} 合计中位数 合计均值",
         [[*key, len(values), *map(median, zip(*values)), round(mean(v[-1] for v in values), 2)]
          for key, values in groups.items()])
    # A later 100% card can supersede an earlier reading for the same boss.
    for row, sample in zip((c for c in cards if c[8] != "待核对"), run.samples, strict=True):
        if row[8] == "是" and not sample[-1]:
            row[8] = "重复"
    save("enemy-observations", "消息邻近序号 玩家等级 区域 敌人等级 位阶 单位 面板当前生命 面板百分比 纳入满血统计 面板截图 来源", cards)
    save("enemy-hp", "敌人等级 位阶 单位 满血观测数 最小 中位数 均值 最大 所有观测值",
         [[*row[:6], round(mean(row[-1]),2), row[6], " ".join(map(str,row[7]))] for row in summary["enemies"]])
    save("enemy-hp-by-rank", "敌人等级 位阶 满血观测数 最小 P25 中位数 P75 最大",
         rank_distribution(summary["enemies"]))
    by_floor = defaultdict(list)
    for card in cards:
        if card[8] == "是":
            by_floor[tuple(card[2:6])].append(card[6])
    save("enemy-hp-by-zone", "区域 敌人等级 位阶 单位 满血观测数 最小 中位数 均值 最大 所有观测值",
         [[*key, len(points), min(points), median(points), round(mean(points), 2),
           max(points), " ".join(map(str, sorted(points)))]
          for key, points in by_floor.items()])
    (out/f"{number:02d}-public.jsonl").write_text("\n".join(history)+"\n",encoding="utf8")
    for shot in (RUN/"shots").glob(f"{number:02d}-*.png"):
        if not (out/shot.name).exists():
            shutil.copyfile(shot,out/shot.name)
    print(run.zone, "Lv",run.level, "kills",run.kills, "deaths",run.deaths,"cards",len(cards),"full",sum(r[3] for r in summary["enemies"]),"pending",run.review)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", choices=[name for _, name in EXPLORATION], default="Linden")
    export(parser.parse_args().player)
