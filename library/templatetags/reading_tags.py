from django import template

register = template.Library()


@register.filter
def cat_color(value):
    """分类配色索引 0-9。"""
    try:
        return int(value) % 10
    except (TypeError, ValueError):
        return 0


@register.filter
def minutes(seconds):
    """秒 → 分钟（保留一位小数）。"""
    try:
        return round(float(seconds) / 60.0, 1)
    except (TypeError, ValueError):
        return 0


@register.filter
def pct(value):
    try:
        return round(float(value), 1)
    except (TypeError, ValueError):
        return 0


@register.filter
def star_range(score):
    """返回 1-5 的星形状态列表：2=满，1=半，0=空。"""
    try:
        s = float(score)
    except (TypeError, ValueError):
        s = 0
    out = []
    for i in range(1, 6):
        if s >= i:
            out.append(2)
        elif s >= i - 0.5:
            out.append(1)
        else:
            out.append(0)
    return out
