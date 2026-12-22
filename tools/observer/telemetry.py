"""Pure data layer. No process access, input events, wall clock, or save files."""
from collections import deque
from dataclasses import dataclass, field
import hashlib
import re
from statistics import median

# A policy describes categories only. Blocked values never enter a snapshot.
POLICY = [
    ("public", "角色栏、当前区域", "仅绘制缓存，按界面取整"),
    ("public", "可见消息与游戏时钟", "移除颜色和内部标识，保留 Something"),
    ("analysis", "输出、击杀与满血样本", "仅供统计，截图来自已显示的目标卡片"),
    ("blocked", "隐藏单位、视野外状态、未探索地图", "不查询"),
    ("blocked", "随机数、未鉴定属性、内部 ID、精确小数", "不输出"),
    ("blocked", "存档、引擎调试行和未知字段", "不进入观察接口"),
]
CLOCK = re.compile(r"The time is ([01]\d|2[0-3]):([0-5]\d)\.")
TAGS = re.compile(r"#[\w ,.:()-]+#|#\{[^#]*\}#")
SKIP = re.compile(r"Ran for |Rested for [1-9]|Saving done|transmogrification|picks up |You pickup|"
                  r"There is a way|There is an item|stop reason: all resources")
QUIET = re.compile(r"Resting starts|Rested for 0 turns|Talent .* ready to use|There is nothing to pick up|"
                   r"Today is the |Rowan shoots!$|Showing small healthbars|Online profile disabled")
BIRTH = re.compile(r"Character control switched to (.+)\.")
REROLL = re.compile(r".+ the level \d+ .+ on level .+\.")
AMOUNT = re.compile(r"\((\d+) total damage\)")
SINGLE = re.compile(r"(\d+) .*damage")
STATUS = re.compile(r"Welcome to level (\d+) \[(.+)\]\.")
ZONE = "Updating zone name\t"


def clean(text):
    s = " ".join(TAGS.sub("", text).split())
    if (len(s) > 900 or "#" in s or "UID:" in s or "\ufffd" in s or not s.isprintable()
            or re.search(r"(?:[a-zA-Z]:\\|0x[0-9a-fA-F]{6,})", s)):
        return ""
    return s


def public_hud(raw):
    """A second boundary independent of the memory reader. Reject unknown keys."""
    if not isinstance(raw, dict) or raw.keys() - {"name", "zone", "level", "xp", "life", "stamina", "ammo", "shield"}:
        return None
    out = {}
    for k in ("name", "zone"):
        v = raw.get(k)
        if not isinstance(v, str) or not v or clean(v) != v or len(v) > 160:
            return None
        out[k] = v
    for k in ("level", "xp"):
        v = raw.get(k)
        if type(v) is not int or not (int(k == "level") <= v <= 100):
            return None
        out[k] = v
    for k in ("life", "stamina", "ammo", "shield"):
        if k not in raw and k != "life":
            continue
        v = raw.get(k)
        if not isinstance(v, list) or len(v) != 2 or any(type(n) is not int or abs(n) > 1_000_000 for n in v):
            return None
        if v[1] < 0 or (not v[1] and k != "ammo"):
            return None
        out[k] = list(v)
    return out


class LogFilter:
    def __init__(self):
        self.calendar = False

    def parse(self, data):
        """Accept only complete lines printed by LogDisplay and two known HUD messages."""
        out = []
        for line in data.splitlines():
            if not line:
                self.calendar = False
                continue
            follow = self.calendar
            self.calendar = False
            if line.startswith(b"[LOG]\t"):
                s = clean(line[6:].decode("utf-8", "replace"))
                if s:
                    self.calendar = s.startswith("Today is the ")
                    if not self.calendar:
                        out.append(("msg", s))
            elif line.startswith(b"Updating zone name\t"):
                s = clean(line[len(ZONE):].decode("utf-8", "replace"))
                if s and len(s) <= 160:
                    out.append(("zone", s))
            elif follow and line.startswith(b"The time is "):
                m = CLOCK.fullmatch(line.rstrip(b"\r").decode("ascii", "replace"))
                if m:
                    out.append(("clock", m[1] + ":" + m[2]))
            elif line.startswith(b"[LOG][remove]\t"):
                fields = line.split(b"\t", 2)
                if len(fields) == 3:
                    s = clean(fields[2].decode("utf-8", "replace"))
                    # Undo a transient entry without publishing any removal record.
                    for i in range(len(out) - 1, -1, -1):
                        if out[i] == ("msg", s):
                            out.pop(i)
                            break
                    else:
                        if s:
                            out.append(("remove", s))
        return out


def signature(fp, pos):
    """Short generation check, not used for game decisions."""
    fp.seek(max(0, pos - 256))
    return hashlib.sha256(fp.read(min(256, pos))).hexdigest()


class Tail:
    """Read new complete lines only. Engine startup truncates te4_log.txt in place."""
    def __init__(self, path, position=0, digest=""):
        self.path = path
        self.position, self.digest = position, digest
        self.parser = LogFilter()
        self.stamp = None

    def poll(self):
        st = self.path.stat()
        stamp = (st.st_ino, st.st_size, st.st_mtime_ns)
        if stamp == self.stamp:
            return False, []
        with self.path.open("rb") as fp:
            reset = self.position > st.st_size or bool(self.position and
                    (self.digest != signature(fp, self.position) or (self.stamp and self.stamp[0] != st.st_ino)))
            if reset:
                self.position = 0
                self.parser = LogFilter()
            fp.seek(self.position)
            data = fp.read(st.st_size - self.position)
            cut = data.rfind(b"\n") + 1
            self.position += cut
            self.digest = signature(fp, self.position)
        self.stamp = stamp
        return reset, self.parser.parse(data[:cut])


def damage(s, name):
    pattern = r"(?:(.+) from )?(?:" + re.escape(name) + r"|Melee retaliation)(?:'s (.+?))? (hits|misses) (.+?)(?: for (.+))?\."
    m = re.fullmatch(pattern, s)
    if not m or m[4] in (name, "Iceblock", "himself", "herself"):
        return None
    if m[3] == "misses":
        return 0
    amount = m[5] or ""
    n = AMOUNT.search(amount) or SINGLE.match(amount)
    return int(n[1]) if n else None


def rates(level, seconds, total):
    return {"level": level, "seconds": seconds, "total": total,
            "turn": round(total * 100 / seconds, 2) if seconds else None,
            "dps": round(total / seconds, 4) if seconds else None}


def tag(s, name):
    if STATUS.match(s):
        return "level"
    if re.fullmatch(r"(?:.+ from )?(?:" + re.escape(name) + r"|Melee retaliation)(?:'s .+?)? killed .+!", s):
        return "kill"
    if " hits " + name + " " in s or " killed " + name + "!" in s or REROLL.fullmatch(s):
        return "hurt"
    if damage(s, name) is not None:
        return "attack"
    if s.startswith(("Saving done", "Accepted quest", "Quest ", "Lore found")):
        return "note"
    return "log"


@dataclass
class Attempt:
    number: int
    name: str = "Rowan"
    level: int = 1
    zone: str = ""
    kills: int = 0
    dead: bool = False
    deaths: int = 0
    mode: str = "Roguelike"
    clock: str = ""
    hud: dict | None = None
    levels: dict = field(default_factory=dict)
    samples: list = field(default_factory=list)
    feed: deque = field(default_factory=lambda: deque(maxlen=100))
    recent: deque = field(default_factory=lambda: deque(maxlen=260))
    count: int = 0
    review: int = 0
    _start: tuple | None = None
    _valid: bool = True
    _dealt: int = 0

    def split(self):
        self._start = None
        self._dealt = 0
        self._valid = True

    def tick(self, text):
        h, m = map(int, text.split(":"))
        t = h * 60 + m
        # Keep defensive actions, waits, and shots still in flight in the denominator.
        if self._start and self._valid:
            then, level, zone = self._start
            delta = (t - then) % 1440
            if 0 < delta <= 12 and zone == self.zone and zone:
                prev = self.levels.get(level, {})
                self.levels[level] = rates(level, prev.get("seconds", 0) + 60 * delta,
                                           prev.get("total", 0) + self._dealt)
        self.clock = text
        self.split()
        self._start = t, self.level, self.zone

    def non_enemy(self, name, zone=None):
        if name == self.name:
            return "角色自身"
        if name.endswith(", the injured seer"):
            return "护送对象"
        # This run's Sanctum targeting panels show Sunwall (neutral) and
        # neutral mirror images. Other encounters may have hostile versions.
        if (self.number, self.name, self.zone if zone is None else zone) == (
                3, "Linden", "High Peak: The Sanctum"):
            if name == "High Sun Paladin Aeryn":
                return "友方援军"
            if name == "Mirror Image":
                return "中立镜像"

    def record_card(self, s, count, zone, recent):
        if not s:
            self.review += 1
            return
        lv, rank, name, hp, pct = s
        include = pct == 100 and hp > 0 and not self.non_enemy(name, zone)
        # The two named Sorcerers are unique throughout the fight, even
        # when targeting the other one for many turns or after a revival.
        sorcerer = (include and zone == "High Peak: The Sanctum" and
                    rank == "elite_boss" and name in ("Argoniel", "Elandar"))
        for old in reversed(self.samples):
            if sorcerer:
                if old[-1] and old[1:5] == [zone, lv, rank, name]:
                    if hp > old[5]:
                        old[-1] = False
                    else:
                        include = False
                    break
                continue
            if count - old[0] >= 220:
                break
            # The UI rounds to whole percentages. A regenerating boss may
            # display 100% on successive turns with slightly different HP.
            if (include and rank in ("boss", "elite_boss") and old[-1]
                    and old[1:5] == [zone, lv, rank, name]
                    and abs(hp - old[5]) * 200 <= max(hp, old[5])):
                if not any(old[0] < i <= count and ("killed " + name.lower() + "!") in msg.lower()
                           for i, msg in recent):
                    if hp > old[5]:
                        old[-1] = False
                    else:
                        include = False
                break
            if old[1:6] == [zone, lv, rank, name, hp] and old[6] == 100:
                if not any(old[0] < i <= count and ("killed " + name.lower() + "!") in msg.lower()
                           for i, msg in recent):
                    include = False
                break
        self.samples.append([count, zone, lv, rank, name, hp, pct, include])

    def emit(self, kind, s):
        if kind == "hud":
            v = public_hud(s)
            if v and v["name"] == self.name:
                self.hud = v
                self.level = v["level"]
                if self.zone != v["zone"]:
                    self.split()
                    self.zone = v["zone"]
            return
        if kind == "card":
            self.record_card(s, self.count, self.zone, self.recent)
            return
        if kind == "clock":
            self.count += 1
            self.tick(s)
            return
        if kind == "zone":
            if self.zone != s:
                self.split()
                self.zone = s
                self.feed.append(["zone", s])
            return
        if kind == "remove":
            for past in (self.feed, self.recent):
                for i in range(len(past) - 1, -1, -1):
                    if past[i][1] == s:
                        del past[i]
                        break
            self._valid = False
            return
        if kind != "msg":
            return
        self.count += 1
        self.recent.append([self.count, s])
        cat = tag(s, self.name)
        if not QUIET.match(s):
            self.feed.append([cat, s])
        if cat == "level":
            m = STATUS.match(s)
            if m[2] == self.name:
                self.level = int(m[1])
        if cat == "kill":
            self.kills += 1
        if REROLL.fullmatch(s) and s.startswith(self.name + " the level "):
            self.deaths += 1
            self.dead = self.mode != "Exploration"
            self.split()
            self.hud = None
        if SKIP.search(s):
            self._valid = False
        if cat == "attack":
            self._dealt += damage(s, self.name)

    def summary(self):
        groups = {}
        for _, _, lv, rank, name, hp, _, include in self.samples:
            if include:
                groups.setdefault((lv, rank, name), []).append(hp)
        rows = [[lv, rank, name, len(hp), min(hp), median(hp), max(hp), sorted(hp)]
                for (lv, rank, name), hp in sorted(groups.items())]
        return dict(number=self.number, name=self.name, level=self.level, zone=self.zone,
                    kills=self.kills, clock=self.clock, dead=self.dead, deaths=self.deaths,
                    mode=self.mode, hud=self.hud,
                    levels=[self.levels[k] for k in sorted(self.levels)], feed=list(self.feed),
                    enemies=rows, cards=len(self.samples), review=self.review)
