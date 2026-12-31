"""Build the bilingual catalogue from Workshop text files, without audio."""
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "music-pack"
CATALOG = ROOT / "docs/MUSIC_TRACKS.md"


def titles(language):
    entries = {}
    for path in sorted((PACK / "localization" / language).rglob("*.yml")):
        entries.update(re.findall(r'(?m)^[ \t]*([^\s:]+):\d*\s*"(.*)"',
                                  path.read_text(encoding="utf-8-sig")))
    return entries


def parse_tracks(text):
    """Extract top-level track blocks even when weight blocks contain nested braces."""
    blocks = []
    pos = 0
    for match in re.finditer(r"(?m)^(\w+)\s*=\s*\{", text):
        if match.start() < pos:
            continue
        key = match.group(1)
        depth = 1
        end = match.end()
        for token in re.finditer(r'"(?:\\.|[^"\\])*"|#.*|[{}]', text[match.end():]):
            value = token.group()
            if value == "{":
                depth += 1
            elif value == "}":
                depth -= 1
                if depth == 0:
                    end = match.end() + token.start()
                    pos = match.end() + token.end()
                    break
        blocks.append((key, text[match.end():end]))
    return blocks


def render():
    zh, en = titles("simp_chinese"), titles("english")
    manifest = (ROOT / "workshop/soundtrack.sha256").read_text(encoding="utf-8")
    hashes = {path: sha for sha, path in (line.split("  ", 1) for line in manifest.splitlines())}
    counts = Counter(hashes.values())
    music = PACK / "music"
    tracks = {}
    for path in sorted(music.glob("*.txt")):
        text = path.read_text(encoding="utf-8-sig")
        for key, block in parse_tracks(text):
            name = re.search(r'\bname\s*=\s*"([^"]+)"', block)[1]
            audio = re.search(r'\bmusic\s*=\s*"file:/([^"]+)"', block)[1]
            tracks[key] = name, audio

    text = (music / "music_player_categories/joi_categories.txt").read_text(encoding="utf-8-sig")
    groups = re.findall(r'name\s*=\s*"([^"]+)"\s*tracks\s*=\s*\{([^}]+)\}', text)
    listed = set()
    rows = []
    for category, body in groups:
        keys = re.findall(r'"(\w+)"', body)
        listed.update(keys)
        rows.extend([f"## {zh[category]} · {len(keys)} 首", "", en[category], "",
                     "| 序号 | 中文 | English | 曲目 ID | 文件名 | 清单状态 |",
                     "| ---: | --- | --- | --- | --- | --- |"])
        for i, key in enumerate(keys, 1):
            name, audio = tracks[key]
            status = "已登记"
            if audio not in hashes:
                status = "**缺文件**"
            elif counts[hashes[audio]] > 1:
                status = "**同内容异名**"
            rows.append(f"| {i} | {zh[name]} | {en[name]} | `{key}` | "
                        f"`{Path(audio).name}` | {status} |")
        rows.append("")

    rows.extend(["## 未列入播放器的曲目定义", ""])
    for key in sorted(tracks.keys() - listed):
        name, audio = tracks[key]
        rows.append(f"- {zh[name]} · {en[name]} · `{key}` · `{audio}`")
    rows.extend(["", "## 没有曲目定义的文件", ""])
    for audio in sorted(hashes.keys() - {audio for _, audio in tracks.values()}):
        rows.append(f"- `{audio}`")

    return "\n".join(["# 维多利亚世纪音乐包 · 曲目表", "",
                      f"{len(groups)} 个合集 · {len(listed)} 首列入播放器 · "
                      f"{len(tracks)} 条曲目定义 · {len(hashes)} 个音频文件", "",
                      "按游戏播放器顺序排列。状态依据 [SHA-256 清单](../workshop/soundtrack.sha256)，"
                      "同内容异名表示多个文件的校验值相同。[维护说明](MUSIC.md)", "", *rows, ""])


if __name__ == "__main__":
    CATALOG.write_text(render(), encoding="utf-8", newline="\n")
