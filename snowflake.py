"""Снежинка Коха: точки кривой, класс Snowflake, квадратная кривая и картинка экспоната."""

import math

import pygame

CANVAS = (800, 600)
BACKGROUND = (15, 15, 25)
INK = (255, 255, 255)

# Треугольник и глубина летнего экспоната - числа практиканта.
# 225 / 13 - это просто y верхней вершины, подставленное руками число.
SUMMER_TRIANGLE = ((150, 450), (650, 450), (400, 225 / 13))
SUMMER_DEPTH = 5


class Snowflake:
    """Кривая Коха на треугольнике a, b, c."""

    def __init__(self, a, b, c, depth, color):
        self.a = (a[0], a[1])
        self.b = (b[0], b[1])
        self.c = (c[0], c[1])
        self.depth = depth                    # setter проверит, что это целое >= 0
        self.color = tuple(color)
        self._points = None                   # посчитанные точки; None - надо посчитать

    # --- форма ---------------------------------------------------------------

    def bend(self, a, b):
        """Чем кривая заменяет отрезок от a до b. Первая точка - сама a, точка b не входит."""
        x1, y1 = a
        dx, dy = b[0] - x1, b[1] - y1
        step = math.hypot(dx, dy) / 3
        turn = math.atan2(dy, dx) + math.pi / 3          # зубец в ту же сторону, что у практиканта
        return [a,
                (x1 + dx / 3, y1 + dy / 3),
                (x1 + dx / 3 + step * math.cos(turn), y1 + dy / 3 + step * math.sin(turn)),
                (x1 + dx * 2 / 3, y1 + dy * 2 / 3)]

    def points(self):
        """Точки снежинки по порядку обхода a -> b -> c -> a.

        Пока кривую не меняли, это один и тот же список - считаем один раз.
        """
        if self._points is None:
            self._points = self._build()
        return self._points

    def _build(self):
        points = []
        for start, end in ((self.a, self.b), (self.b, self.c), (self.c, self.a)):
            points += self._segment(start, end, self.depth)
        return points

    def _segment(self, a, b, depth):
        """Точки, которыми кривая заменяет отрезок a -> b: a входит, b - нет."""
        if depth == 0:
            return [a]
        corners = self.bend(a, b)             # сколько точек вернул bend - столько отрезков и вышло
        points = []
        for i, corner in enumerate(corners):
            following = corners[i + 1] if i + 1 < len(corners) else b
            points += self._segment(corner, following, depth - 1)
        return points

    # --- изменения -----------------------------------------------------------

    @property
    def depth(self):
        return self._depth

    @depth.setter
    def depth(self, value):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("глубина - целое число от нуля: " + repr(value))
        self._depth = value
        self._points = None                   # глубина поменялась - точки посчитаем заново

    def set_depth(self, depth):
        self.depth = depth                    # проверка и сброс кэша внутри setter'а

    def set_color(self, color):
        self.color = tuple(color)             # цвет на форму не влияет, точки остаются те же

    def move(self, dx, dy):
        """Сдвинуть кривую целиком на (dx, dy). Сдвиги складываются."""
        self.a = (self.a[0] + dx, self.a[1] + dy)
        self.b = (self.b[0] + dx, self.b[1] + dy)
        self.c = (self.c[0] + dx, self.c[1] + dy)
        if self._points is not None:
            # точки уже посчитаны: их проще сдвинуть, чем ломать все отрезки заново
            self._points = [(x + dx, y + dy) for x, y in self._points]

    def scale(self, factor):
        """Кривая в factor раз больше, вершина a остаётся на месте."""
        if isinstance(factor, bool) or not isinstance(factor, (int, float)) or factor <= 0:
            raise ValueError("размер - положительное число: " + repr(factor))
        ax, ay = self.a
        self.b = (ax + (self.b[0] - ax) * factor, ay + (self.b[1] - ay) * factor)
        self.c = (ax + (self.c[0] - ax) * factor, ay + (self.c[1] - ay) * factor)
        self._points = None

    def copy(self):
        """Такая же кривая, но совсем отдельная."""
        return type(self)(self.a, self.b, self.c, self.depth, self.color)

    def describe(self):
        return f"{type(self).__name__}: глубина {self.depth}, точек {len(self.points())}"


class SquareFlake(Snowflake):
    """Квадратная кривая: на средней трети отрезка стоит квадрат.

    Всё остальное (points, move, scale, set_depth, set_color, describe, copy)
    унаследовано от Snowflake - здесь только bend.
    """

    def bend(self, a, b):
        x1, y1 = a
        dx, dy = b[0] - x1, b[1] - y1
        side_x, side_y = -dy / 3, dx / 3      # вбок на треть длины отрезка, в ту же сторону
        first = (x1 + dx / 3, y1 + dy / 3)
        second = (first[0] + side_x, first[1] + side_y)
        third = (second[0] + dx / 3, second[1] + dy / 3)
        fourth = (third[0] - side_x, third[1] - side_y)
        return [a, first, second, third, fourth]


def snowflake_points(a, b, c, depth):
    """Точки снежинки Коха на треугольнике a, b, c: обход a -> b -> c -> a, начало - a."""
    return Snowflake(a, b, c, depth, INK).points()


# --- сам экспонат: окно открывается только при запуске файла -----------------

def draw(surface, points):
    surface.fill(BACKGROUND)
    pygame.draw.lines(surface, INK, True, points, 1)


def show():
    """Летний экспонат: одно окно со снежинкой."""
    pygame.init()
    screen = pygame.display.set_mode(CANVAS)
    pygame.display.set_caption("снежинка практиканта")
    clock = pygame.time.Clock()
    points = snowflake_points(*SUMMER_TRIANGLE, SUMMER_DEPTH)
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        draw(screen, points)
        pygame.display.flip()
        clock.tick(60)
    pygame.quit()


if __name__ == "__main__":
    show()
