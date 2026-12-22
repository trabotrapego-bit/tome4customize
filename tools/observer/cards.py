"""Optional recognition of on-screen target cards saved by vanilla_turn.observe()."""
from collections import defaultdict
import re
import numpy as np
from PIL import Image
from recordings import ARCHIVES, table


def _glyphs(path):
    with Image.open(path) as im:
        if im.height != 119 or im.width < 264 or im.width > 335:
            raise ValueError("Unrecognized tooltip geometry")
        a = np.asarray(im.convert("RGB"))[:, :264]
    r, g, b = a.transpose(2, 0, 1)
    cyan = (r < 62) & (g > 150) & (b > 150)
    red = (r > 150) & (g < 70) & (b < 70)
    x = int(np.where(cyan[65:75, :24].sum(0) > 3)[0][0])
    level = cyan[63:74, x+55:x+79].reshape(11, -1, 8).transpose(1, 0, 2)
    hp = red[81:92, x+32:x+136].reshape(11, -1, 8).transpose(1, 0, 2)
    return level, hp, r[43:58, x+47:x+135] > 118, r[6:24, x+14:x+246] > 125


class Reader:
    """Template bank learned from labelled public screenshots, never from actor data."""
    def __init__(self, folders=ARCHIVES):
        labels = defaultdict(list)
        for folder in folders:
            for row in table(folder / "enemy-observations.csv"):
                im = folder / row["面板截图"]
                if not im.stem.isdigit():
                    continue
                try:
                    level, hp, rank, name = _glyphs(im)
                except (OSError, ValueError, IndexError):
                    continue
                for char, glyph in zip(row["敌人等级"], level):
                    labels["digit", char].append(glyph)
                text = row["面板当前生命"] + " (" + row["面板百分比"] + "%)"
                for char, glyph in zip(text, hp):
                    labels["digit", char].append(glyph)
                labels["rank", row["位阶"]].append(rank)
                labels["name", row["单位"]].append(name)
        self.refs = {}
        for category in ("digit", "rank", "name"):
            samples = {key: np.median(v, axis=0) > .5 for (t, key), v in labels.items() if t == category}
            self.refs[category] = list(samples), np.stack(list(samples.values()))

    def match(self, category, glyph):
        keys, refs = self.refs[category]
        errors = np.sum(refs != glyph, axis=(1, 2))
        i = int(np.argmin(errors))
        return keys[i], int(errors[i]), bool((errors == errors[i]).sum() > 1)

    def digits(self, glyphs):
        chars = [self.match("digit", x) for x in glyphs]
        return "".join(t[0] for t in chars), [99 if t[2] else t[1] for t in chars]

    def read(self, path):
        try:
            level, hp, rg, ng = _glyphs(path)
            lv, le = self.digits(level)
            lv = lv.split(" ")[0]
            raw, he = self.digits(hp)
            m = re.match(r"(\d+) \((\d+)%\)", raw)
            rank, re_, rt = self.match("rank", rg)
            name, ne, nt = self.match("name", ng)
            if not (m and lv.isnumeric()) or rt or nt or re_ >= 19 or ne >= 33:
                return None
            if max(le[:len(lv)+1] + he[:m.end()]) >= 5 or rank in ("boss", "rare", "unique", "elite_boss"):
                return None
            return [int(lv), rank, name, int(m[1]), int(m[2])]
        except (ValueError, OSError, IndexError):
            return None
