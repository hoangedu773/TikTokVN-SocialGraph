"""Build the TikTokVN-SocialGraph dataset in SNAP ego-Facebook shape.

Input:  data/clean/comments.parquet, data/raw/replies/chunk-*.json
Output: data/processed/{nodes,node_features,edges,circles,pairs}.parquet + stats.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import community as community_louvain
import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
RAW_REPLIES = ROOT / "data" / "raw" / "replies"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

RNG = np.random.default_rng(42)
FEATURE_NAMES = [
    "log_comment_count", "log_distinct_videos", "log_total_likes", "log_max_likes",
    "mean_likes_per_comment", "reply_rate", "log_reply_received", "mean_text_len",
    "emoji_rate", "laugh_rate", "log_active_days", "reply_ratio",
]


def load_replies() -> pd.DataFrame:
    rows = []
    parent_meta = {}
    for f in sorted(RAW_REPLIES.glob("chunk-*.json")):
        try:
            arr = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        for block in arr:
            parent = str(block.get("cid", ""))
            for c in block.get("comments", []) or []:
                rows.append(
                    {
                        "cid": int(c["cid"]),
                        "parent_cid": int(parent),
                        "aweme_id": int(block["aweme"]),
                        "user_id": int(c["uid"]) if c.get("uid") else None,
                        "unique_id": c.get("unique_id"),
                        "text_raw": (c.get("text") or "").strip(),
                        "like_count": int(c.get("digg") or 0),
                        "created_at": int(c["create_time"]) if c.get("create_time") else None,
                    }
                )
    return pd.DataFrame(rows)


def build_nodes(comments: pd.DataFrame) -> pd.DataFrame:
    g = comments.groupby("user_id")
    nodes = pd.DataFrame(
        {
            "comment_count": g.size(),
            "distinct_videos": g["aweme_id"].nunique(),
            "total_likes": g["like_count"].sum(),
            "max_likes": g["like_count"].max(),
            "reply_received": g["reply_total"].sum(),
            "mean_text_len": g["text_raw"].apply(lambda s: float(np.mean([len(x) for x in s]))),
            "emoji_rate": g["emoji_count"].apply(lambda s: float((s > 0).mean())),
            "laugh_rate": g["laugh_marker"].mean(),
            "active_days": g["created_at"].apply(
                lambda s: int(pd.to_datetime(s.dropna(), unit="s").dt.date.nunique())
            ),
        }
    ).reset_index()
    nodes["mean_likes_per_comment"] = nodes["total_likes"] / nodes["comment_count"]
    nodes["reply_rate"] = nodes["reply_received"] / (nodes["comment_count"] + nodes["reply_received"])
    nodes = nodes.sort_values("comment_count", ascending=False).reset_index(drop=True)
    nodes["node_id"] = np.arange(len(nodes), dtype=np.int64)
    return nodes


def feature_matrix(nodes: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=nodes.index)
    f["log_comment_count"] = np.log1p(nodes["comment_count"])
    f["log_distinct_videos"] = np.log1p(nodes["distinct_videos"])
    f["log_total_likes"] = np.log1p(nodes["total_likes"])
    f["log_max_likes"] = np.log1p(nodes["max_likes"])
    f["mean_likes_per_comment"] = nodes["mean_likes_per_comment"]
    f["reply_rate"] = nodes["reply_rate"]
    f["log_reply_received"] = np.log1p(nodes["reply_received"])
    f["mean_text_len"] = nodes["mean_text_len"]
    f["emoji_rate"] = nodes["emoji_rate"]
    f["laugh_rate"] = nodes["laugh_rate"]
    f["log_active_days"] = np.log1p(nodes["active_days"])
    f["reply_ratio"] = nodes["reply_received"] / (nodes["reply_received"] + nodes["total_likes"] + 1)
    f = f[FEATURE_NAMES].astype("float32")
    stats = {"mean": f.mean().to_dict(), "std": f.std().to_dict()}
    z = (f - f.mean()) / f.std(ddof=0).replace(0, 1)
    return f.join(z.add_prefix("z_")).reset_index(drop=True), stats


def build_edges(nodes: pd.DataFrame, comments: pd.DataFrame, replies: pd.DataFrame) -> pd.DataFrame:
    id_of = dict(zip(nodes["user_id"], nodes["node_id"]))
    edges = {}

    if not replies.empty:
        pmap = comments.set_index("cid")["user_id"].to_dict()
        amap = comments.set_index("cid")["aweme_id"].to_dict()
        for _, r in replies.iterrows():
            parent_user = pmap.get(r["parent_cid"])
            if parent_user is None or r["user_id"] is None:
                continue
            a, b = id_of.get(r["user_id"]), id_of.get(parent_user)
            if a is None or b is None or a == b:
                continue
            key = (min(a, b), max(a, b))
            e = edges.setdefault(key, {"weight": 0.0, "kinds": set()})
            e["weight"] += 1.0
            e["kinds"].add(0)

    top = (
        comments.sort_values("like_count", ascending=False)
        .groupby("aweme_id")
        .head(40)[["aweme_id", "user_id"]]
        .drop_duplicates()
    )
    for aweme, grp in top.groupby("aweme_id"):
        ids = [id_of[u] for u in grp["user_id"] if u in id_of]
        ids = sorted(set(ids))[:40]
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                key = (ids[i], ids[j])
                e = edges.setdefault(key, {"weight": 0.0, "kinds": set()})
                e["weight"] += 1.0
                e["kinds"].add(1)

    rows = [
        {
            "src": int(k[0]),
            "dst": int(k[1]),
            "weight": float(v["weight"]),
            "kind": int(min(v["kinds"])),
        }
        for k, v in edges.items()
    ]
    return pd.DataFrame(rows).sort_values(["src", "dst"]).reset_index(drop=True)


def build_circles(edges: pd.DataFrame) -> pd.DataFrame:
    G = nx.Graph()
    for _, e in edges.iterrows():
        G.add_edge(int(e["src"]), int(e["dst"]), weight=float(e["weight"]))
    part = community_louvain.best_partition(G, weight="weight", random_state=42)
    df = pd.DataFrame({"node_id": list(part.keys()), "community_id": list(part.values())})
    sizes = df.groupby("community_id").size()
    keep = sizes[sizes >= 3].index
    df = df[df["community_id"].isin(keep)].copy()
    remap = {c: i for i, c in enumerate(sorted(df["community_id"].unique()))}
    df["community_id"] = df["community_id"].map(remap)
    return df.sort_values(["community_id", "node_id"]).reset_index(drop=True)


def build_pairs(edges: pd.DataFrame, features: pd.DataFrame, circles: pd.DataFrame) -> pd.DataFrame:
    G = nx.Graph()
    G.add_edges_from((int(e["src"]), int(e["dst"])) for _, e in edges.iterrows())
    nodes_arr = features.index.to_numpy()
    comm = dict(zip(circles["node_id"], circles["community_id"]))
    deg = dict(G.degree())

    def feats(u: int, v: int) -> dict:
        nu = set(G.neighbors(u)) if u in G else set()
        nv = set(G.neighbors(v)) if v in G else set()
        inter = len(nu & nv)
        union = len(nu | nv)
        aa = 0.0
        for w in nu & nv:
            d = deg.get(w, 0)
            if d > 1:
                aa += 1.0 / math.log(d)
        ra = sum(1.0 / deg.get(w, 1) for w in nu & nv) if (nu & nv) else 0.0
        try:
            spl = nx.shortest_path_length(G, u, v)
        except Exception:
            spl = 4
        fu = features.iloc[u][FEATURE_NAMES].to_numpy(dtype="float64")
        fv = features.iloc[v][FEATURE_NAMES].to_numpy(dtype="float64")
        denom = (np.linalg.norm(fu) * np.linalg.norm(fv)) or 1.0
        return {
            "common_neighbors": inter,
            "jaccard": inter / union if union else 0.0,
            "adamic_adar": aa,
            "resource_allocation": ra,
            "preferential_attachment": len(nu) * len(nv),
            "shortest_path_len": min(spl, 4),
            "triadic_closure": inter,
            "cosine_node_feature": float(np.dot(fu, fv) / denom),
            "same_community": int(comm.get(u, -1) == comm.get(v, -1) and u in comm),
            "degree_delta": abs(len(nu) - len(nv)),
        }

    pos = [(int(e["src"]), int(e["dst"])) for _, e in edges.iterrows()]
    linked = sorted(G.nodes())
    neg = []
    tries = 0
    target = len(pos) * 3
    while len(neg) < target and tries < target * 200:
        tries += 1
        u = int(RNG.choice(linked))
        nbrs = list(G.neighbors(u))
        if not nbrs:
            continue
        x = int(RNG.choice(nbrs))
        nbrs2 = list(G.neighbors(x))
        if not nbrs2:
            continue
        v = int(RNG.choice(nbrs2))
        if v == u or G.has_edge(u, v):
            continue
        neg.append((min(u, v), max(u, v)))
    neg = sorted(set(neg))[:target]

    rows = []
    for u, v in pos:
        rows.append({"src": u, "dst": v, "label": 1, **feats(u, v)})
    for u, v in neg:
        rows.append({"src": u, "dst": v, "label": 0, **feats(u, v)})
    df = pd.DataFrame(rows)
    df = df.sample(frac=1.0, random_state=42).reset_index(drop=True)
    comm_of = df["src"].map(lambda x: comm.get(x, -1))
    buckets = comm_of.mod(10)
    df["split"] = np.where(buckets <= 6, "train", np.where(buckets <= 8, "val", "test"))
    return df


def main() -> None:
    comments = pd.read_parquet(CLEAN / "comments.parquet")
    replies = load_replies()
    if not replies.empty:
        replies.to_parquet(CLEAN / "replies.parquet", index=False)
    else:
        pd.DataFrame().to_parquet(CLEAN / "replies.parquet", index=False)

    nodes = build_nodes(comments)
    feats, fstats = feature_matrix(nodes)
    edges = build_edges(nodes, comments, replies)
    circles = build_circles(edges) if len(edges) else pd.DataFrame(columns=["node_id", "community_id"])
    pairs = build_pairs(edges, feats, circles) if len(edges) else pd.DataFrame()

    nodes.to_parquet(OUT / "nodes.parquet", index=False)
    feats.to_parquet(OUT / "node_features.parquet", index=False)
    edges.to_parquet(OUT / "edges.parquet", index=False)
    circles.to_parquet(OUT / "circles.parquet", index=False)
    pairs.to_parquet(OUT / "pairs.parquet", index=False)
    (OUT / "feature_names.json").write_text(json.dumps(FEATURE_NAMES, indent=1), encoding="utf-8")

    stats = {
        "generated_at": pd.Timestamp.now("UTC").isoformat(),
        "nodes": int(len(nodes)),
        "node_features": FEATURE_NAMES,
        "node_feature_stats": fstats,
        "comments": int(len(comments)),
        "replies": int(len(replies)),
        "edges": int(len(edges)),
        "edges_by_kind": {str(k): int(v) for k, v in edges["kind"].value_counts().items()} if len(edges) else {},
        "circles": int(circles["community_id"].nunique()) if len(circles) else 0,
        "nodes_in_circles": int(len(circles)),
        "pairs": int(len(pairs)),
        "pairs_by_label": {str(k): int(v) for k, v in pairs["label"].value_counts().items()},
        "pairs_by_split": {str(k): int(v) for k, v in pairs["split"].value_counts().items()},
        "comments_with_emoji": int((comments["emoji_count"] > 0).sum()),
        "comments_with_emoticon": int((comments["emoticon_count"] > 0).sum()),
    }
    (OUT / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
