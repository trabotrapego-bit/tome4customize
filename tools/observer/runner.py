"""Headless observation runner. Uses no keyboard, mouse or game control API."""
import argparse
from collections import deque
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import sys
import time
from urllib.request import urlopen
from urllib.error import URLError

from client import delta
from hud import HUD, ROOT, RUN
from recordings import CARD_CUTOFF, DIGEST, OFFSET, archive, replay, reviewed, EXPLORATION
from telemetry import Attempt, BIRTH, POLICY, Tail, public_hud

WORK = ROOT / ".win/observer"
JOURNAL = WORK / "public.jsonl"
URL = "http://127.0.0.1:17640"
TZ = timezone(timedelta(hours=8))


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def stamp():
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


class Journal:
    """Append-only batches. Crash recovery discards an incomplete final batch."""
    def __init__(self, path):
        self.path = path

    def batches(self):
        if self.path.is_file():
            with self.path.open("rb") as f:
                while line := f.readline():
                    if not line.endswith(b"\n"):
                        break
                    yield json.loads(line)

    def replay_batches(self):
        """Keep only the last card backed by each file, leaving the journal intact."""
        # Older captures could reuse an offset while changing aim on the same turn.
        # A manual transcription of the remaining PNG applies only to its last capture.
        rows = list(self.batches())
        seen = set()
        for batch in reversed(rows):
            events = batch["events"]
            for i in range(len(events) - 1, -1, -1):
                kind, value = events[i]
                if kind != "card":
                    continue
                if value[0] in seen:
                    del events[i]
                else:
                    seen.add(value[0])
        yield from rows

    def write(self, batch):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a+b") as f:
            end = f.tell()
            if end:
                f.seek(end - 1)
                if f.read(1) != b"\n":
                    while end:
                        first = max(0, end - 8192)
                        f.seek(first)
                        block = f.read(end - first)
                        if b"\n" in block:
                            f.truncate(first + block.rfind(b"\n") + 1)
                            break
                        end = first
                    if not end:
                        f.truncate(0)
            f.write((dump(batch) + "\n").encode())


class CardTimeline:
    """Match a delayed target card to the last public batch before aiming."""
    def __init__(self):
        self.positions = deque(maxlen=120)

    def mark(self, offset, run):
        if self.positions and offset < self.positions[-1][0]:
            self.positions.clear()
        self.positions.append((offset, run.count, run.zone, run.level))

    def at(self, filename, run):
        stem = Path(filename).stem
        if stem.isdecimal() and stem.startswith(("1", "2")) and len(stem) in (10, 14):
            # Extra targets at the same public log offset have a four-digit suffix.
            marker = int(stem[1:10])
            for end, count, zone, level in reversed(self.positions):
                if end <= marker:
                    if zone == run.zone:
                        return count, level
                    break
        return run.count, run.level


class Monitor:
    """Only fresh, public observations are exposed to a consumer making game decisions."""
    def __init__(self, memory=True, journal=JOURNAL, log=RUN / "te4_log.txt", source=None, cards=RUN / "cards"):
        self.source = source or HUD(memory)
        self.cards = cards
        self.reader = None
        self.last_cards = None
        self.checked = {}
        self.card_history = []
        self.card_timeline = CardTimeline()
        self.review_path = None
        self.review_stamp = None
        self.reviewed = {}
        self.tail = Tail(log, OFFSET, DIGEST)
        self.journal = Journal(journal) if journal else None
        self.runs = [archive(1), archive(2)]
        self.changed = "2026-12-18 00:07:02"
        self.newest = 0
        self.live_events = deque(maxlen=100)
        self.status = "offline"
        self.current = None
        self.connected = None
        self.rev = 0
        self.epoch = os.urandom(5).hex()
        self.issue = ""
        self.last_probe = 0
        self.session_started = False
        self.before_load = None
        if self.journal:
            for entry in self.journal.replay_batches():
                self._restore(entry)
        self.runs[-1].split()
        self.refresh_reviews()

    def refresh_reviews(self):
        """Only rebuild panel sample counts. This never replays actions or live events."""
        if self.review_path is None:
            return False
        try:
            stamp = self.review_path.stat().st_mtime_ns if self.review_path.exists() else 0
            if self.review_stamp == stamp:
                return False
            updates = reviewed(self.review_path)
        except (OSError, ValueError):
            return False
        self.review_stamp = stamp
        self.reviewed = updates
        rebuilt = Attempt(self.run.number, self.run.name, mode=self.run.mode)
        for filename, reading, count, zone, kills in self.card_history:
            rebuilt.count, rebuilt.zone, rebuilt.recent = count, zone, kills
            rebuilt.emit("card", updates.get(filename, reading))
        self.run.samples, self.run.review = rebuilt.samples, rebuilt.review
        return True

    def _restore(self, entry):
        self.changed = entry["at"]
        self.tail.position, self.tail.digest = entry["offset"], entry["digest"]
        self.tail.parser.calendar = entry.get("calendar", False)
        for event in entry["events"]:
            self.accept(*event, broadcast=False)
        self.card_timeline.mark(entry["offset"], self.run)

    @property
    def run(self):
        return self.runs[-1]

    def _boundary(self):
        self.epoch = os.urandom(5).hex()
        self.newest = 0
        self.live_events.clear()
        self.current = None

    def _new_character(self, name):
        # A zone heading can arrive before the name on load. Do not let that
        # heading (or other startup messages) overwrite the prior character.
        if self.before_load is not None and not self.run.dead:
            self.runs[-1] = self.before_load
        # Recorded from the visible birth screen, never inferred from a save.
        number = self.run.number + 1
        self.refresh_reviews()
        folder = EXPLORATION.get((number, name))
        self.card_history.clear()
        self.card_timeline = CardTimeline()
        self.review_path = folder / "verified.txt" if folder else None
        self.review_stamp = None
        self.reviewed = {}
        mode = "Exploration" if folder else "Roguelike"
        self.runs.append(Attempt(number, name, mode=mode))
        self._boundary()

    def accept(self, kind, value, broadcast=True):
        if kind == "session":
            self.run.split()
            self._boundary()
            self.session_started = True
            self.before_load = deepcopy(self.run)
            return
        if kind == "card":
            filename, modified, reading = value
            self.checked[filename] = modified
            if self.review_path is not None:
                kills = tuple(pair for pair in self.run.recent if "killed " in pair[1].lower())
                count, _ = self.card_timeline.at(filename, self.run)
                self.card_history.append((filename, reading, count, self.run.zone, kills))
                reading = self.reviewed.get(filename, reading)
                self.run.record_card(reading, count, self.run.zone, kills)
            else:
                self.run.emit("card", reading)
            return
        if kind == "msg" and (new := BIRTH.fullmatch(value)):
            name = new[1]
            if self.run.dead or (self.session_started and name != self.run.name):
                self._new_character(name)
            self.session_started = False
            self.before_load = None
        if kind == "hud":
            # Loading an existing character can omit "Character control switched".
            # Only the first stable HUD of a session can establish a new identity.
            if self.session_started and value["name"] != self.run.name:
                self._new_character(value["name"])
            self.session_started = False
            self.before_load = None
            if self.run.dead:
                return
        self.run.emit(kind, value)
        if broadcast:
            if kind == "remove":
                for i in range(len(self.live_events) - 1, -1, -1):
                    if self.live_events[i][1:] == ["msg", value]:
                        del self.live_events[i]
                        break
            elif kind in ("zone", "msg", "clock"):
                self.newest += 1
                self.live_events.append([self.newest, kind, value])

    def _cards(self):
        if not self.cards or not self.cards.is_dir():
            return []
        # Read only new public screenshots. Archived filenames are byte offsets and
        # can be reused after an engine restart, so track their mtime as well.
        marker = self.cards.stat().st_mtime_ns
        now = time.monotonic()
        if self.last_cards and self.last_cards[0] == marker and now - self.last_cards[1] < 2:
            return []
        self.last_cards = marker, now
        found = []
        for path in self.cards.glob("*.png"):
            if not path.stem.isdecimal():
                continue
            t = path.stat().st_mtime_ns
            if t <= max(CARD_CUTOFF, self.checked.get(path.name, 0)):
                continue
            if time.time_ns() - t < 200_000_000:
                self.last_cards = None
                continue
            found.append((t, path))
        if found and self.reader is None:
            try:
                from cards import Reader
                self.reader = Reader()
            except (ImportError, ValueError, OSError):
                self.reader = False
        return [("card", [path.name, t, self.reader.read(path) if self.reader else None])
                for t, path in sorted(found)]

    def step(self):
        now = time.monotonic()
        if not self.connected and self.source.pid is None and now - self.last_probe < .8:
            return False
        self.last_probe = now
        prior = self.connected, self.status, self.current, self.issue
        raw = public_hud(self.source.poll())
        pid = self.source.pid
        self.status = self.source.status
        if self.status == "ok" and not raw:
            self.status = "waiting"
        if self.status != "ok":
            raw = None
        opening = pid != self.connected
        self.issue = ""
        events = []
        # The closing poll is allowed to drain Saving done, never to emit new live decisions.
        if pid or self.connected:
            try:
                reset, lines = self.tail.poll()
                if reset or opening:
                    events.append(("session", None))
                # A rollback can straddle reads. Discard unmatched removal diagnostics.
                events.extend((k,v) for k,v in lines if k != "remove" or
                              any(msg == v for _,msg in self.run.recent))
                if raw and (raw != self.current or reset):
                    events.append(("hud", raw))
                events.extend(self._cards())
            except OSError:
                self.issue = "读取中断，等待下一次采集"
                raw = None
        for kind, value in events:
            # Backfill the panel on initial attach without sending earlier messages
            # to the live consumer as if they had just happened.
            self.accept(kind, value, broadcast=not opening)
        self.connected = pid
        self.current = raw if (pid and raw and raw["name"] == self.run.name
                               and not self.run.dead and self.status == "ok") else None
        if not pid:
            self.live_events.clear()
        if events:
            self.card_timeline.mark(self.tail.position, self.run)
            self.changed = stamp()
            if self.journal:
                self.journal.write(dict(at=self.changed, offset=self.tail.position, digest=self.tail.digest,
                                        calendar=self.tail.parser.calendar, events=events))
        if self.refresh_reviews() or events or prior != (pid, self.status, self.current, self.issue):
            self.rev += 1
            return True
        return False

    @property
    def cursor(self):
        return self.epoch + "-" + str(self.rev)

    def observe(self):
        # No archive, hidden categories, inferred threats, analysis or old HUD here.
        fresh = bool(self.connected and self.current and self.status == "ok" and not self.issue)
        return dict(cursor=self.cursor, seq=self.newest, status=self.status, visibility="public", hold=not fresh,
                    hud=self.current if fresh else None,
                    events=list(self.live_events) if self.connected and not self.issue else [])

    def panel(self):
        rows = [run.summary() for run in self.runs]
        if self.connected:
            rows[-1]["hud"] = self.current
        return dict(cursor=self.cursor, status=self.status, connected=bool(self.connected),
                    changed=self.changed, runs=rows, policy=POLICY, issue=self.issue)

    def close(self):
        self.source.close()


def frames(path, speed):
    a = Attempt(2)
    index = 0
    for index, (kind, text) in enumerate(replay(path), 1):
        a.emit(kind, text)
        if speed:
            print(dump(dict(mode="replay", index=index, event=[kind, text],
                            zone=a.zone, level=a.level, kills=a.kills)), flush=True)
            time.sleep(1 / speed)
    print(dump(dict(mode="replay", events=index, zone=a.zone, kills=a.kills,
                    levels=list(a.levels.values()))))


def main():
    from recordings import PAUSED
    p = argparse.ArgumentParser(description=__doc__)
    opt = p.add_mutually_exclusive_group()
    opt.add_argument("--replay", nargs="?", type=Path, const=PAUSED, help="offline public JSONL, default Rowan #2")
    opt.add_argument("--follow", action="store_true", help="live NDJSON, changes only")
    opt.add_argument("--once", action="store_true", help="one public snapshot")
    opt.add_argument("--serve", action="store_true", help="serve the read-only local viewer")
    opt.add_argument("--open", action="store_true", help="open the viewer, starting it if needed")
    opt.add_argument("--stop", action="store_true", help="ask only this observer to stop")
    p.add_argument("--speed", type=float, default=0, help="replay events per second, 0 for summary")
    p.add_argument("--no-memory", action="store_true", help="disable the HUD adapter on startup")
    args = p.parse_args()
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    if args.replay:
        if args.speed < 0:
            p.error("speed must be non-negative")
        return frames(args.replay, args.speed)
    if args.stop:
        WORK.mkdir(parents=True, exist_ok=True)
        (WORK / "stop").touch()
        return
    if args.serve or args.open:
        from viewer import serve
        return serve(args.open, not args.no_memory)
    # Use the resident sampler when available. A standalone client never writes the journal.
    monitor = None
    previous = ""
    last_state = None
    try:
        while True:
            try:
                if args.no_memory:
                    raise URLError("standalone")
                with urlopen(URL + "/api/live?after=" + previous, timeout=4) as f:
                    obs = json.load(f)
            except (URLError, OSError):
                if monitor is None:
                    monitor = Monitor(not args.no_memory, journal=None, cards=None)
                    for entry in Journal(JOURNAL).replay_batches():
                        monitor._restore(entry)
                monitor.step()
                obs = monitor.observe()
                if args.follow:
                    time.sleep(.1)
            if obs["cursor"] != previous:
                print(dump(delta(last_state, obs) if args.follow else obs), flush=True)
                last_state = obs
                previous = obs["cursor"]
            if not args.follow:
                break
    except KeyboardInterrupt:
        pass
    finally:
        if monitor:
            monitor.close()


if __name__ == "__main__":
    main()
