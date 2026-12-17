"""Кривые-сюрпризы для кнопки «Сюрприз». Сюда можно дописывать свои."""

from snowflake import Snowflake


class Levy(Snowflake):
    """Кривая Леви: вместо отрезка - уголок."""

    def bend(self, a, b):
        half_x, half_y = (b[0] - a[0]) / 2, (b[1] - a[1]) / 2
        return [a, (a[0] + half_x - half_y, a[1] + half_y + half_x)]


class Zigzag(Snowflake):
    """Зигзаг: отрезок превращается в два зубца - вверх и вниз.

    Из трёх точек выходит три отрезка, поэтому точек на глубине d: 3 * 3**d.
    На глубине 4 это 3 * 81 = 243 точки.
    """

    def bend(self, a, b):
        x1, y1 = a
        dx, dy = b[0] - x1, b[1] - y1
        side_x, side_y = -dy / 3, dx / 3        # вбок на треть длины отрезка
        return [a,
                (x1 + dx / 3 + side_x, y1 + dy / 3 + side_y),
                (x1 + dx * 2 / 3 - side_x, y1 + dy * 2 / 3 - side_y)]
