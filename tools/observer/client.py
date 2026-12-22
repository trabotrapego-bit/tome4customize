"""A small, data-only client for the local game observer."""
from http.client import HTTPConnection, HTTPException
import json
import re
from telemetry import public_hud, clean

HOST, PORT = "127.0.0.1", 17640


def delta(previous, current):
    """First attachment is a baseline. Never replay older messages as fresh input."""
    cursor = current["cursor"]
    generation = cursor.partition("-")[0]
    reset = previous is None or previous["cursor"].partition("-")[0] != generation
    events = []
    reason = "baseline" if previous is None else "reconnect" if reset else ""
    if not reset:
        expected = previous["seq"] + 1
        for seq, key, text in current["events"]:
            if seq < expected:
                continue
            if seq != expected or key not in ("zone", "msg", "clock") or clean(text) != text:
                reason = "gap"
                break
            events.append([seq, key, text])
            expected += 1
        if expected != current["seq"] + 1:
            reason = "gap"
    hud = public_hud(current.get("hud"))
    hold = current["hold"] or not hud or current["status"] != "ok" or bool(reason)
    return dict(cursor=cursor, status=current["status"], visibility="public", hold=hold,
                review=reason, hud=hud, events=[] if reason else events)


class Observer:
    """Use next() between normal UI actions. No process or file access."""
    def __init__(self):
        self.previous = None

    def next(self):
        cursor = self.previous["cursor"] if self.previous else ""
        conn = HTTPConnection(HOST, PORT, timeout=3)
        try:
            conn.request("GET", "/api/live?after=" + cursor)
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError("Unavailable")
            state = json.loads(response.read(512_000))
            if state["visibility"] != "public" or not re.fullmatch(r"[a-f0-9]{10}-\d+", state["cursor"]):
                raise ValueError("Unknown response")
            if cursor == state["cursor"]:
                return None
            result = delta(self.previous, state)
            self.previous = state
            return result
        except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
            self.previous = None
            return dict(cursor="", visibility="public", hold=True, review="unavailable",
                        status="unavailable", hud=None, events=[])
        finally:
            conn.close()
