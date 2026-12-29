"""推荐核心算法（纯函数实现，便于单元测试与离线评测）。

组成：
- build_interactions: 将细粒度行为序列聚合为“用户-图书”隐式评分矩阵
- item_similarity: 基于物品的协同过滤（余弦相似度）
- book_features: 内容特征向量（分类 + 标签）
- user_profile: 行为画像（按行为强度加权的内容特征向量）
- recommend: 混合推荐（协同过滤 + 内容 + 热门），含冷启动策略
"""
import math
from collections import defaultdict

# 行为强度权重：收藏、读完等深度行为权重更高
EVENT_WEIGHTS = {
    "click": 0.6,
    "view": 1.0,
    "favorite": 3.0,
    "unfavorite": 0.0,
    "rate": 2.5,
    "read_start": 2.0,
    "read_progress": 1.0,
    "read_finish": 4.0,
    "category_jump": 0.4,
    "search": 0.0,
}


def event_weight(event_type, progress=0.0):
    if event_type == "read_progress":
        return 1.0 + max(0.0, min(100.0, float(progress))) / 100.0 * 2.0
    if event_type == "read_finish":
        return 4.0
    return EVENT_WEIGHTS.get(event_type, 0.0)


def build_interactions(rows):
    """rows: [(user_id, book_id, event_type, progress), ...] → {uid: {bid: score}}"""
    data = defaultdict(lambda: defaultdict(float))
    for row in rows:
        if row is None:
            continue
        uid, bid, etype, progress = row[0], row[1], row[2], (row[3] if len(row) > 3 else 0)
        if uid is None or bid is None:
            continue
        w = event_weight(etype, progress)
        if w == 0:
            continue
        data[uid][bid] += w
    return {u: dict(items) for u, items in data.items()}


def item_similarity(interactions):
    """基于物品的协同过滤：用共同交互用户计算余弦相似度。"""
    norms = defaultdict(float)
    for items in interactions.values():
        for b, w in items.items():
            norms[b] += w * w
    dot = defaultdict(lambda: defaultdict(float))
    for items in interactions.values():
        books = list(items.items())
        for i in range(len(books)):
            b1, w1 = books[i]
            for j in range(i + 1, len(books)):
                b2, w2 = books[j]
                dot[b1][b2] += w1 * w2
                dot[b2][b1] += w1 * w2
    sim = {}
    for b1, row in dot.items():
        n1 = math.sqrt(norms.get(b1, 0.0))
        if n1 == 0:
            continue
        for b2, d in row.items():
            n2 = math.sqrt(norms.get(b2, 0.0))
            if n2 == 0:
                continue
            sim.setdefault(b1, {})[b2] = d / (n1 * n2)
    return sim


def book_features(books):
    """books: iterable of dict(id, category, tags) → {bid: {feature: weight}}（已 L2 归一化）"""
    feats = {}
    for b in books:
        vec = defaultdict(float)
        if b.get("category"):
            vec["cat:" + str(b["category"])] += 1.5
        for tag in b.get("tags") or []:
            vec["tag:" + str(tag)] += 1.0
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        feats[b["id"]] = {k: v / norm for k, v in vec.items()}
    return feats


def cosine(a, b):
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(k, 0.0) for k, v in a.items())


def normalize(vec):
    norm = math.sqrt(sum(v * v for v in vec.values()))
    if norm <= 0:
        return {}
    return {k: v / norm for k, v in vec.items()}


def user_profile(user_id, interactions, features):
    """行为画像：把用户交互过的图书内容特征按行为强度加权求和并归一化。"""
    vec = defaultdict(float)
    for bid, w in interactions.get(user_id, {}).items():
        for f, fv in features.get(bid, {}).items():
            vec[f] += w * fv
    return normalize(vec)


def popularity_scores(books):
    """热门度归一化（基于浏览/点击/收藏/读完等统计）。"""
    raw = {}
    for b in books:
        raw[b["id"]] = (
            b.get("view_count", 0) * 0.2
            + b.get("click_count", 0) * 0.3
            + b.get("favorite_count", 0) * 2.0
            + b.get("finish_count", 0) * 3.0
            + b.get("rating_count", 0) * 0.5
        )
    mx = max(raw.values()) if raw else 0.0
    return {k: (v / mx if mx > 0 else 0.0) for k, v in raw.items()}


def _dominant_reason(bid, user_items, sim, profile, features, scores, books):
    """生成推荐理由：协同/内容/热门中最强的一项。"""
    b = books.get(bid, {})
    if scores["cf"] > 0 and scores["cf"] >= max(scores["content"], scores["popular"]):
        # 找出与该书最相似的已读书
        related = None
        best = 0.0
        for ub, w in user_items.items():
            s = sim.get(ub, {}).get(bid, 0.0)
            if s > best:
                best, related = s, ub
        if related:
            return f"读过《{books.get(related, {}).get('title', '')}》的人还读了它"
        return "读了相关图书的人还读了它"
    if scores["content"] > 0 and scores["content"] >= scores["popular"]:
        tags = [t for t in (b.get("tags") or []) if ("tag:" + str(t)) in profile]
        if tags:
            return "匹配你的偏好标签：" + "、".join(str(t) for t in tags[:2])
        return "匹配你的阅读偏好"
    return "全站热门"


def recommend(user_id, interactions, features, sim, pop, books, n=10, weights=None,
              preferred_categories=None):
    """混合推荐：score = w_cf*CF + w_content*CONTENT + w_pop*POPULAR。

    - 新用户（无行为）：按预设偏好分类 + 热门度推荐（冷启动）
    - 新图书（无交互）：CF 为 0，由内容特征与热门度补足
    返回 [{'book_id', 'score', 'cf', 'content', 'popular', 'reason'}, ...]
    """
    weights = weights or {"cf": 0.20, "content": 0.60, "popular": 0.20}
    user_items = interactions.get(user_id, {})
    profile = user_profile(user_id, interactions, features)

    # 冷启动：完全没有行为、但有偏好分类
    if not user_items and preferred_categories:
        pref_vec = {}
        for c in preferred_categories:
            pref_vec["cat:" + str(c)] = 1.5
        profile = normalize(pref_vec)

    results = []
    for bid, b in books.items():
        if bid in user_items:
            continue
        # 协同过滤分
        cf = 0.0
        if sim and user_items:
            for ub, w in user_items.items():
                s = sim.get(ub, {}).get(bid)
                if s:
                    cf += s * w
            cf = cf / (sum(abs(w) for w in user_items.values()) or 1.0)
        # 内容分
        content = cosine(profile, features.get(bid, {}))
        # 热门分
        p = pop.get(bid, 0.0)

        if not user_items:
            # 新用户：以偏好分类内容 + 热门为主
            if profile:
                score = content * 0.7 + p * 0.3
                if pref_categories_reason(profile, b):
                    reason = "你关注的分馆：" + prefer_label(b)
                else:
                    reason = "全站热门"
            else:
                score = p
                reason = "全站热门"
            comp = {"cf": 0.0, "content": content, "popular": p}
        else:
            score = weights["cf"] * cf + weights["content"] * content + weights["popular"] * p
            comp = {"cf": cf, "content": content, "popular": p}
            reason = _dominant_reason(bid, user_items, sim or {}, profile, features, comp, books)
        results.append(
            {"book_id": bid, "score": round(score, 6), "cf": round(cf, 6),
             "content": round(content, 6), "popular": round(p, 6), "reason": reason}
        )
    results.sort(key=lambda x: (-x["score"], x["book_id"]))
    return results[:n]


def pref_categories_reason(profile, book):
    return any(("cat:" + str(c)) in profile for c in ([book.get("category")] if book.get("category") else []))


def prefer_label(book):
    return str(book.get("category") or "热门")


def similar_books(book_id, features, sim, books, n=6):
    """相似图书：内容相似度与协同过滤相似度加权。"""
    scores = []
    base_feat = features.get(book_id, {})
    for bid, b in books.items():
        if bid == book_id:
            continue
        c = cosine(base_feat, features.get(bid, {}))
        s = (sim or {}).get(book_id, {}).get(bid, 0.0)
        score = 0.5 * c + 0.5 * s
        if score > 0:
            scores.append((score, bid))
    scores.sort(reverse=True)
    return [{"book_id": bid, "score": round(score, 4), "reason": "内容与人群相似"} for score, bid in scores[:n]]


