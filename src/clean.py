"""Clean raw TikTok comment JSON into a normalized Parquet table.

Reads data/raw/comments/<aweme_id>/page-NNN.json, dedups by cid, and writes
data/clean/comments.parquet with the schema declared in docs/SPEC.md.

Emoji and text emoticons are preserved on purpose: docs/emoji-signal.md shows
they carry signal, and 37.7% of toxic comments carry neither.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "comments"
CLEAN = ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)

VIDEO_LABEL = {
    "7504139810169212178": "THL1",
    "7471118771936070920": "THL2",
    "7476705483290692882": "THL3",
    "7684719587337719058": "TG1",
    "7699417221424073985": "TG2",
    "7693042070973353217": "TG3",
    "7700099988080119047": "TG4",
    "7688593413242932498": "TG5",
    "7355706755701165330": "DM1",
    "7546193806241189138": "DM2",
    "7454922651987954952": "DM3",
    "7546292051952930056": "DM4",
    "7546280617172880658": "DM5",
}

TEENCODE = {
    "ko": "không", "k": "không", "kh": "không", "hok": "không", "kg": "không",
    "dc": "được", "đc": "được", "vs": "với", "j": "gì", "z": "vậy",
    "cx": "cũng", "cg": "cũng", "m": "mày", "t": "tôi", "b": "bạn",
    "mn": "mọi người", "ngta": "người ta", "ns": "nói", "nch": "nói chuyện",
    "tl": "trả lời", "tr": "trời", "cx": "cũng", "vcl": "vãi",
}

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")
EMOTICON_RE = re.compile(r"(=+\)+|:+\)+|:v\b|=+\)|:\()+|:>>|=\)\)")
VN_CHARS = re.compile(r"[àáảãạâầẩẫậăằẳẵặèéẻẽẹêềểễệìíỉĩịòóỏõọôồổỗộơờởỡợùúủũụưừửữựỳýỷỹỵđ]", re.I)


def normalize(text: str) -> str:
    """NFC + lowercase + teencode. Emoji and emoticons are kept."""
    t = unicodedata.normalize("NFC", text).lower().strip()
    t = re.sub(r"\s+", " ", t)
    out = []
    for tok in t.split(" "):
        out.append(TEENCODE.get(tok, tok))
    return " ".join(out)


def main() -> None:
    rows = []
    seen = set()
    stats = {}
    for video_dir in sorted(RAW.glob("*")):
        aweme = video_dir.name
        label = VIDEO_LABEL.get(aweme, aweme)
        got = 0
        total = None
        for page in sorted(video_dir.glob("page-*.json")):
            payload = json.loads(page.read_text(encoding="utf-8"))
            for pg in payload.get("pages", []):
                if total is None and pg.get("total") is not None:
                    total = pg["total"]
                for c in pg.get("comments", []):
                    cid = str(c.get("cid", ""))
                    if not cid or cid in seen:
                        continue
                    seen.add(cid)
                    raw = (c.get("text") or "").strip()
                    emojis = EMOJI_RE.findall(raw)
                    emoticons = EMOTICON_RE.findall(raw)
                    rows.append(
                        {
                            "cid": int(cid),
                            "aweme_id": int(aweme),
                            "user_id": int(c["uid"]) if c.get("uid") else None,
                            "unique_id": c.get("unique_id"),
                            "text_raw": raw,
                            "text_model": normalize(raw),
                            "emoji_count": len(emojis),
                            "emoticon_count": len(emoticons),
                            "laugh_marker": int(bool(re.search(r"\){3,}", raw)) or bool(emojis and any(e in "😂🤣" for e in emojis))),
                            "like_count": int(c.get("digg") or 0),
                            "reply_total": int(c.get("reply_total") or 0),
                            "created_at": int(c["create_time"]) if c.get("create_time") else None,
                            "lang": "vi" if VN_CHARS.search(raw) else "unknown",
                            "video_label": label,
                            "parent_cid": None,
                            "is_reply": 0,
                        }
                    )
                    got += 1
        stats[label] = {"aweme_id": aweme, "total_reported": total, "fetched": got}

    df = pd.DataFrame(rows)
    df = df[df["text_raw"].str.len() > 0].copy()
    df["label"] = pd.array([None] * len(df), dtype="Int8")
    df["label_source"] = None
    df.to_parquet(CLEAN / "comments.parquet", index=False)

    report = {
        "videos": stats,
        "rows": int(len(df)),
        "unique_users": int(df["user_id"].nunique()),
        "with_emoji": int((df["emoji_count"] > 0).sum()),
        "with_emoticon": int((df["emoticon_count"] > 0).sum()),
        "empty_text_dropped": len(rows) - len(df),
    }
    (CLEAN / "clean-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
