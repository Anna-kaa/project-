"""Рамка и длина ломаной для стенда."""

import math


def box(points):
    """Самая тесная рамка вокруг точек: (левый, верхний, правый, нижний).

    Верхний край - это меньший y, поэтому top = min(y), bottom = max(y).
    Левый край - это просто min(x), а вовсе не ноль.
    """
    xs = [x for x, y in points]
    ys = [y for x, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def length(points):
    """Длина замкнутой ломаной: от последней точки обратно к первой.

    Из одной точки - 0. Из двух точек - туда и обратно, то есть 2 * расстояние.
    """
    total = 0.0
    count = len(points)
    for i in range(count):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % count]      # у последней точки сосед - первая
        total += math.hypot(x2 - x1, y2 - y1)
    return total
