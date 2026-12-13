"""Bird's-eye-view (BEV) geometry for rotated boxes."""

from __future__ import annotations

import math

Point = tuple[float, float]


def wrap_angle(a: float) -> float:
    """Wrap to (-pi, pi]."""
    w = math.fmod(a + math.pi, 2 * math.pi)
    if w <= 0:
        w += 2 * math.pi
    return w - math.pi


def bev_corners(cx: float, cy: float, length: float, width: float, yaw: float) -> list[Point]:
    c, s = math.cos(yaw), math.sin(yaw)
    hl, hw = length / 2, width / 2
    local = [(hl, hw), (-hl, hw), (-hl, -hw), (hl, -hw)]  # counter-clockwise
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in local]


def polygon_area(poly: list[Point]) -> float:
    n = len(poly)
    if n < 3:
        return 0.0
    acc = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        acc += x1 * y2 - x2 * y1
    return abs(acc) / 2


def _clip(subject: list[Point], a: Point, b: Point) -> list[Point]:
    """Keep the part of `subject` on the left of edge a->b (Sutherland-Hodgman step)."""

    def inside(p: Point) -> bool:
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0

    def intersect(p: Point, q: Point) -> Point:
        dx1, dy1 = q[0] - p[0], q[1] - p[1]
        dx2, dy2 = b[0] - a[0], b[1] - a[1]
        denom = dx1 * dy2 - dy1 * dx2
        if denom == 0:
            return q
        t = ((a[0] - p[0]) * dy2 - (a[1] - p[1]) * dx2) / denom
        return (p[0] + t * dx1, p[1] + t * dy1)

    out: list[Point] = []
    n = len(subject)
    for i in range(n):
        cur, prev = subject[i], subject[i - 1]
        if inside(cur):
            if not inside(prev):
                out.append(intersect(prev, cur))
            out.append(cur)
        elif inside(prev):
            out.append(intersect(prev, cur))
    return out


def convex_intersection_area(p1: list[Point], p2: list[Point]) -> float:
    poly = p1
    for i in range(len(p2)):
        if not poly:
            return 0.0
        poly = _clip(poly, p2[i], p2[(i + 1) % len(p2)])
    return polygon_area(poly)


def bev_iou(
    a: tuple[float, float, float, float, float], b: tuple[float, float, float, float, float]
) -> float:
    """IoU of two rotated rectangles given as (cx, cy, length, width, yaw)."""
    ra = math.hypot(a[2], a[3]) / 2
    rb = math.hypot(b[2], b[3]) / 2
    if math.hypot(a[0] - b[0], a[1] - b[1]) > ra + rb:
        return 0.0  # cheap reject: circumscribed circles do not touch
    pa, pb = bev_corners(*a), bev_corners(*b)
    inter = convex_intersection_area(pa, pb)
    union = a[2] * a[3] + b[2] * b[3] - inter
    return 0.0 if union <= 0 else inter / union
