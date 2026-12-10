"""Ночная смена: окно. Менять не нужно."""

import argparse
import types
import math
import os
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import halls  # noqa: E402
import shift  # noqa: E402

ASSETS = HERE / "assets"
ROBOT_COLORS = [(236, 164, 58), (86, 168, 224), (190, 132, 232), (108, 196, 120), (232, 96, 96), (214, 204, 84)]
COLOR_NAMES = ["orange", "blue", "purple", "green", "red", "yellow"]
ANGLES = {"N": 0, "E": -90, "S": 180, "W": 90}
VECTORS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}


def load_robot_module():
    """Свежая загрузка robot.py из исходника: удалённые из файла классы не остаются в памяти."""
    path = HERE / "robot.py"
    module = types.ModuleType("robot")
    module.__file__ = str(path)
    sys.modules["robot"] = module
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), module.__dict__)
    return module


def student_error(error):
    frames = [f for f in traceback.extract_tb(error.__traceback__) if Path(f.filename).name == "robot.py"]
    where = f" (robot.py, строка {frames[-1].lineno})" if frames else ""
    return f"{type(error).__name__}{where}: {error}. Исправьте и нажмите R."


def pose(robot):
    try:
        x, y, direction = robot.x, robot.y, robot.direction
    except AttributeError:
        return None
    if type(x) is not int or type(y) is not int or direction not in VECTORS:
        return None
    return x, y, direction


def check_robot(robot, number):
    for name in ("x", "y", "direction", "trail"):
        if not hasattr(robot, name):
            raise AttributeError(f"у робота {number} нет атрибута {name}")
    if type(robot.x) is not int or type(robot.y) is not int:
        raise TypeError(f"у робота {number} x и y должны быть целыми числами, сейчас {robot.x!r}, {robot.y!r}")
    if robot.direction not in VECTORS:
        raise ValueError(f"у робота {number} direction должен быть одной из букв N, E, S, W, сейчас {robot.direction!r}")
    trail = robot.trail
    if not isinstance(trail, list) or not all(
            isinstance(cell, (tuple, list)) and len(cell) == 2 and all(type(v) is int for v in cell) for cell in trail):
        raise TypeError(f"у робота {number} trail должен быть списком клеток (x, y)")


class Night:
    """Всё, что происходит в зале, без рисования."""

    def __init__(self, number=0):
        self.number = number
        self.smart = False
        self.module = None
        self.error = ""
        self.reload()

    def reload(self):
        try:
            self.module = load_robot_module()
            self.error = ""
        except Exception as error:  # noqa: BLE001 - показываем студенту
            self.module = None
            self.error = student_error(error)
        self.reset()

    def reset(self):
        scene = halls.HALLS[self.number]
        self.hall = halls.make_hall(self.number)
        self.total = halls.dust(self.hall)
        self.robots, self.kinds, self.waits, self.start_battery = [], [], [], []
        self.still, self.stuck = [], []
        self.prev = None
        self.cleaned_now = set()
        self.spare = list(scene["spare"])
        self.ticks = 0
        self.timer = 0
        self.running = False
        self.notice = ""
        if self.module is not None and not self.error:
            for spec in scene["robots"]:
                self.add(spec)

    def make(self, spec):
        kind, args = spec[0], spec[1:]
        module = self.module
        if kind == "cleaner" and self.smart:
            if hasattr(module, "SmartCleaner"):
                return module.SmartCleaner(self.hall, *args)
            self.notice = "Класса SmartCleaner пока нет, в смене обычные уборщики."
        if kind == "cleaner":
            if hasattr(module, "Cleaner"):
                return module.Cleaner(self.hall, *args)
            module.start(self.hall, *args)
            return module
        if hasattr(module, "Guard"):
            return module.Guard(self.hall, *args)
        self.notice = "Охранника пока нет: класс Guard появится в задаче 3."
        return None

    def add(self, spec):
        try:
            robot = self.make(spec)
        except Exception as error:  # noqa: BLE001
            self.fail(error)
            return
        if robot is not None:
            try:
                check_robot(robot, len(self.robots) + 1)
            except Exception as error:  # noqa: BLE001
                self.fail(error)
                return
            self.robots.append(robot)
            self.kinds.append(spec[0])
            self.waits.append(0)
            self.still.append(0)
            self.stuck.append(False)
            self.start_battery.append(spec[4] if spec[0] == "cleaner" else None)
            self.prev = None

    def add_spare(self):
        if self.error:
            return
        if not self.spare:
            self.notice = "В этом зале больше нет мест для новых роботов."
            return
        self.add(self.spare.pop(0))

    def fail(self, error):
        if not self.error:
            self.error = student_error(error)
        self.running = False

    def dust_cells(self):
        return {(x, y) for y, row in enumerate(self.hall) for x, cell in enumerate(row) if cell == "*"}

    def tick(self):
        if self.error or not self.robots:
            self.running = False
            return False
        before, dust = [pose(robot) for robot in self.robots], self.dust_cells()
        try:
            shift.tick(self.robots)
            self.ticks += 1
        except Exception as error:  # noqa: BLE001
            self.fail(error)
            return False
        try:
            for number, robot in enumerate(self.robots, 1):
                check_robot(robot, number)
        except Exception as error:  # noqa: BLE001
            self.fail(error)
            return False
        after = [pose(robot) for robot in self.robots]
        self.prev = before
        self.cleaned_now = dust - self.dust_cells()
        cells = {p[:2]: i for i, p in enumerate(after) if p}
        ahead = [None] * len(after)
        for index, (old, new) in enumerate(zip(before, after)):
            self.still[index] = self.still[index] + 1 if old == new else 0
            blocked = False
            if new and old == new and new[2] in VECTORS:
                dx, dy = VECTORS[new[2]]
                ahead[index] = cells.get((new[0] + dx, new[1] + dy))
                blocked = ahead[index] is not None
            self.waits[index] = self.waits[index] + 1 if blocked else 0
        for index, other in enumerate(ahead):
            self.stuck[index] = self.waits[index] >= 3 and other is not None and self.still[other] >= 3
        return True

    def report(self):
        removed = self.total - halls.dust(self.hall)
        try:
            told = shift.report(self.robots)
        except Exception as error:  # noqa: BLE001
            self.fail(error)
            told = "?"
        return removed, told

    def describe(self, index):
        robot = self.robots[index]
        if self.kinds[index] == "guard":
            name = "охранник"
        else:
            name = "уборщик с памятью" if type(robot).__name__ == "SmartCleaner" else "уборщик"
        parts = [name]
        battery = getattr(robot, "battery", None)
        if battery is not None and self.kinds[index] == "cleaner":
            parts.append(f"заряд {battery}")
        parts.append(f"убрал {getattr(robot, 'cleaned', '?')}")
        return ", ".join(parts)


class LabApp:
    WIDTH, HEIGHT = 1140, 810
    MIN_WIDTH, MIN_HEIGHT = 960, 680
    BACKGROUND, PANEL, EDGE = (246, 243, 235), (252, 250, 245), (210, 207, 196)
    TEXT, MUTED = (35, 46, 49), (105, 112, 109)
    ACCENT = (182, 76, 34)
    WALL, DUST = (116, 130, 135), (229, 171, 72)

    def __init__(self, night):
        import pygame

        self.pg = pygame
        pygame.display.init()
        pygame.font.init()
        desktop = pygame.display.get_desktop_sizes()[0]
        size = (
            min(self.WIDTH, max(self.MIN_WIDTH, desktop[0] - 60)),
            min(self.HEIGHT, max(self.MIN_HEIGHT, desktop[1] - 90)),
        )
        self.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
        pygame.display.set_caption("Ночная смена")
        font_root = Path(os.environ.get("SystemRoot", "C:/Windows")) / "Fonts"

        def font(size, bold=False):
            path = font_root / ("segoeuib.ttf" if bold else "segoeui.ttf")
            if path.is_file():
                return pygame.font.Font(str(path), size)
            return pygame.font.SysFont("dejavusans,arial", size, bold=bold)

        self.font, self.small, self.tiny = font(17), font(15), font(12)
        self.heading, self.bold = font(27, True), font(17, True)
        self.night = night
        self.speed = 1
        self.closed = False
        self.buttons = {}
        self.frame = 0
        self.anim_from, self.anim_length = -100, 6
        self.sparkles = []
        self.images = {}
        names = ["robot_cleaner", "robot_guard", "guard", "exhibit_vase", "exhibit_bust", "exhibit_case",
                 "floor_tile", "wall_tile", "dust"] + ["cleaner_" + color for color in COLOR_NAMES]
        for name in names:
            path = ASSETS / (name + ".png")
            if path.is_file():
                try:
                    self.images[name] = pygame.image.load(str(path))
                except pygame.error:
                    pass
        self.cache = {}
        self.fit_canvas()


    def fit_canvas(self):
        pg = self.pg
        width, height = self.screen.get_size()
        margin, side, gap = 24, 220, 24
        left_width = width - margin * 2 - side - gap
        self.sidebar = pg.Rect(margin + left_width + gap, 144, side, height - 230)
        self.tray = pg.Rect(margin, 144, left_width, height - 267)
        self.status = pg.Rect(margin, height - 67, width - margin * 2, 50)
        self.buttons["reload"] = pg.Rect(width - margin - side, 22, side, 36)
        tab_width = (width - margin * 2) // len(halls.HALLS)
        for i in range(len(halls.HALLS)):
            self.buttons[f"hall{i}"] = pg.Rect(margin + i * tab_width, 70, tab_width, 40)
        for name, y in (("add", 179), ("smart", 223)):
            self.buttons[name] = pg.Rect(self.sidebar.x, y, side, 36)
        transport_y = self.tray.bottom + 8
        proportions = (0.27, 0.27, 0.27, 0.19)
        names = ("play", "step", "reset", "speed")
        usable, x = left_width - 3 * 8, margin
        for i, (name, fraction) in enumerate(zip(names, proportions)):
            button_width = round(usable * fraction) if i < 3 else margin + left_width - x
            self.buttons[name] = pg.Rect(x, transport_y, button_width, 40)
            x += button_width + 8
        hall = self.night.hall
        w, h = len(hall[0]), len(hall)
        cell = max(1, min((self.tray.width - 48) // w, (self.tray.height - 44) // h))
        self.canvas = pg.Rect(0, 0, cell * w, cell * h)
        self.canvas.center = (self.tray.centerx + 7, self.tray.centery + 7)

    def ticked(self, length):
        self.anim_from, self.anim_length = self.frame, length
        cell = self.canvas.width // len(self.night.hall[0])
        for x, y in self.night.cleaned_now:
            self.sparkles.append([self.canvas.x + x * cell + cell // 2, self.canvas.y + y * cell + cell // 2, 18])

    def command(self, name):
        night = self.night
        if name.startswith("hall"):
            night.number = int(name[4:])
            night.reset()
            self.sparkles = []
        elif name == "reload":
            night.reload()
        elif name == "play":
            night.running = not night.running and not night.error
        elif name == "step":
            night.running = False
            if night.tick():
                self.ticked(7)
        elif name == "reset":
            night.reset()
            self.sparkles = []
        elif name == "add":
            night.add_spare()
        elif name == "smart":
            night.smart = not night.smart
            night.reset()
        elif name == "speed":
            self.speed = {1: 2, 2: 4, 4: 1}[self.speed]
        self.fit_canvas()

    def handle_event(self, event):
        pg = self.pg
        if event.type == pg.QUIT:
            self.closed = True
        elif event.type == pg.VIDEORESIZE:
            size = (max(self.MIN_WIDTH, event.w), max(self.MIN_HEIGHT, event.h))
            self.screen = pg.display.set_mode(size, pg.RESIZABLE)
            self.cache = {}
            self.fit_canvas()
        elif event.type == pg.KEYDOWN:
            keys = {pg.K_SPACE: "play", pg.K_n: "step", pg.K_r: "reload", pg.K_m: "smart",
                    pg.K_1: "hall0", pg.K_2: "hall1", pg.K_3: "hall2", pg.K_4: "hall3"}
            if event.key == pg.K_ESCAPE:
                self.closed = True
            elif event.key in keys:
                self.command(keys[event.key])
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            for name, rect in self.buttons.items():
                if rect.collidepoint(event.pos):
                    self.command(name)
                    break
        elif event.type == pg.WINDOWFOCUSLOST:
            self.night.running = False


    def text(self, value, x, y, color=None, font=None):
        self.screen.blit((font or self.font).render(str(value), True, color or self.TEXT), (x, y))

    def wrapped(self, content, x, y, width, color=None):
        line = ""
        for word in content.split():
            candidate = (line + " " + word).strip()
            if line and self.small.size(candidate)[0] > width:
                self.text(line, x, y, color, self.small)
                y += 20
                line = word
            else:
                line = candidate
        if line:
            self.text(line, x, y, color, self.small)
        return y + 20

    def image(self, name, size, angle=0, tint=None):
        """Картинка из assets нужного размера, или None, если её нет."""
        if name not in self.images or size < 4:
            return None
        key = (name, size, round(angle), tint)
        if key not in self.cache:
            picture = self.pg.transform.smoothscale(self.images[name].convert_alpha(), (size, size))
            if tint:
                layer = self.pg.Surface((size, size), self.pg.SRCALPHA)
                layer.fill(tuple(int(255 - (255 - c) * 0.55) for c in tint) + (255,))
                picture = picture.copy()
                picture.blit(layer, (0, 0), special_flags=self.pg.BLEND_RGBA_MULT)
            if angle:
                picture = self.pg.transform.rotozoom(picture, angle, 1)
            if len(self.cache) > 400:
                self.cache = {}
            self.cache[key] = picture
        return self.cache[key]

    def draw_button(self, name, label, shortcut=None):
        pg, night = self.pg, self.night
        rect = self.buttons[name]
        selected = name == f"hall{night.number}" or (name == "smart" and night.smart)
        hovered = rect.collidepoint(pg.mouse.get_pos())
        primary = name == "step"
        if name.startswith("hall"):
            pg.draw.rect(self.screen, (239, 234, 223) if selected else self.BACKGROUND, rect)
            pg.draw.line(self.screen, self.EDGE, rect.bottomleft, rect.bottomright)
            if selected:
                pg.draw.rect(self.screen, self.ACCENT, (rect.x, rect.bottom - 3, rect.width, 3))
            self.text(str(int(name[4:]) + 1).zfill(2), rect.x + 12, rect.y + 9,
                      self.ACCENT if selected else self.MUTED, self.bold)
            self.text(label, rect.x + 46, rect.y + 9, self.TEXT, self.bold)
            return
        if primary:
            fill = self.ACCENT
        elif selected:
            fill = (240, 226, 208)
        elif hovered:
            fill = (235, 232, 223)
        else:
            fill = self.PANEL
        pg.draw.rect(self.screen, fill, rect)
        pg.draw.rect(self.screen, self.ACCENT if selected or primary else self.EDGE, rect, 1)
        color = self.PANEL if primary else self.TEXT
        label_font = self.small if rect.width < 150 else self.font
        rendered = label_font.render(label, True, color)
        offset = 12 if shortcut and rect.width > 170 else 0
        self.screen.blit(rendered, rendered.get_rect(center=(rect.centerx - offset, rect.centery - 1)))
        if shortcut and rect.width > 170:
            self.text(shortcut, rect.right - 25, rect.y + 8, self.MUTED, self.small)

    def draw_hall(self, cell):
        pg, hall = self.pg, self.night.hall
        h, w = len(hall), len(hall[0])
        floor, wall = self.image("floor_tile", cell), self.image("wall_tile", cell)
        exhibits = ("exhibit_vase", "exhibit_bust", "exhibit_case")
        for y, row in enumerate(hall):
            for x, value in enumerate(row):
                rect = pg.Rect(self.canvas.x + x * cell, self.canvas.y + y * cell, cell, cell)
                border = x in (0, w - 1) or y in (0, h - 1)
                if value == "#" and border:
                    if wall:
                        self.screen.blit(wall, rect)
                    else:
                        block = rect.inflate(-2, -2)
                        pg.draw.rect(self.screen, self.WALL, block)
                        pg.draw.line(self.screen, (142, 154, 155), block.topleft, (block.right - 1, block.y))
                    continue
                if floor:
                    self.screen.blit(floor, rect)
                else:
                    pg.draw.rect(self.screen, (31, 43, 47), rect)
                    pg.draw.rect(self.screen, (39, 51, 54), rect, 1)
                if value == "#":
                    picture = self.image(exhibits[(x * 7 + y * 13) % 3], int(cell * 0.92))
                    if picture:
                        self.screen.blit(picture, picture.get_rect(center=rect.center))
                    else:
                        plinth = rect.inflate(-cell // 5, -cell // 5)
                        pg.draw.rect(self.screen, (176, 168, 150), plinth, border_radius=4)
                        pg.draw.circle(self.screen, (226, 220, 204), plinth.center, cell // 5)
                elif value == "*":
                    picture = self.image("dust", int(cell * 0.62))
                    if picture:
                        self.screen.blit(picture, picture.get_rect(center=rect.center))
                    else:
                        for k in range(5):
                            px = rect.x + 6 + (k * 11 + y * 7) % max(1, cell - 12)
                            py = rect.y + 6 + (k * 17 + x * 5) % max(1, cell - 12)
                            pg.draw.rect(self.screen, self.DUST, (px, py, 3, 3))

    def draw_grid(self, cell):
        pg, hall = self.pg, self.night.hall
        grid = pg.Surface(self.canvas.size, pg.SRCALPHA)
        for x in range(1, len(hall[0])):
            pg.draw.line(grid, (255, 255, 255, 18), (x * cell, 0), (x * cell, self.canvas.height))
        for y in range(1, len(hall)):
            pg.draw.line(grid, (255, 255, 255, 18), (0, y * cell), (self.canvas.width, y * cell))
        self.screen.blit(grid, self.canvas.topleft)

    def robot_place(self, index, cell, ease):
        """Центр и угол робота с учётом плавного переезда между тактами."""
        night = self.night
        now = pose(night.robots[index])
        if now is None:
            return None
        x, y, direction = now
        angle = ANGLES.get(direction, 0)
        old = night.prev[index] if night.prev and index < len(night.prev) else None
        if old and abs(old[0] - x) + abs(old[1] - y) <= 1:
            x, y = old[0] + (x - old[0]) * ease, old[1] + (y - old[1]) * ease
            start = ANGLES.get(old[2], angle)
            turn = (angle - start + 180) % 360 - 180
            angle = start + turn * ease
        return (self.canvas.x + x * cell + cell / 2, self.canvas.y + y * cell + cell / 2, angle)

    def draw_robots(self, cell, ease):
        pg, night = self.pg, self.night
        overlay = pg.Surface(self.canvas.size, pg.SRCALPHA)
        ox, oy = self.canvas.topleft
        places = [self.robot_place(i, cell, ease) for i in range(len(night.robots))]
        for index, place in enumerate(places):
            if place is None:
                continue
            color = ROBOT_COLORS[index % len(ROBOT_COLORS)]
            pg.draw.circle(overlay, color + (26,), (place[0] - ox, place[1] - oy), int(cell * 1.5))
            pg.draw.circle(overlay, color + (34,), (place[0] - ox, place[1] - oy), int(cell * 0.85))
        for index, robot in enumerate(night.robots):
            color = ROBOT_COLORS[index % len(ROBOT_COLORS)]
            try:
                trail = list(getattr(robot, "trail", []))
            except Exception:  # noqa: BLE001
                trail = []
            nudge = (index % 3 - 1) * max(1, cell // 14)
            points = [(cx * cell + cell // 2 + nudge, cy * cell + cell // 2 + nudge) for cx, cy in trail]
            if places[index] and points:
                points[-1] = (places[index][0] - ox + nudge, places[index][1] - oy + nudge)
            count = len(points) - 1
            for k in range(count):
                fresh = (k + 1) / count
                alpha = int(45 + 190 * fresh ** 2)
                pg.draw.line(overlay, color + (alpha,), points[k], points[k + 1], 3 if fresh > 0.7 else 2)
        for spark in self.sparkles:
            sx, sy, life = spark[0] - ox, spark[1] - oy, spark[2]
            size = cell * (0.15 + (18 - life) * 0.025)
            alpha = int(255 * life / 18)
            for dx, dy in ((1, 0), (0, 1), (0.7, 0.7), (0.7, -0.7)):
                pg.draw.line(overlay, (255, 244, 196, alpha), (sx - dx * size, sy - dy * size),
                             (sx + dx * size, sy + dy * size), 2)
        self.screen.blit(overlay, self.canvas.topleft)
        for index, place in enumerate(places):
            if place is None:
                continue
            self.draw_robot(index, place, cell)

    def draw_robot(self, index, place, cell):
        pg, night = self.pg, self.night
        cx, cy, angle = place
        color = ROBOT_COLORS[index % len(ROBOT_COLORS)]
        guard = night.kinds[index] == "guard"
        own = "guard" if guard else "cleaner_" + COLOR_NAMES[index % len(COLOR_NAMES)]
        picture = self.image(own, int(cell * 0.95), angle)
        if picture:
            self.screen.blit(picture, picture.get_rect(center=(cx, cy)))
            if guard:
                pg.draw.circle(self.screen, color, (cx, cy), int(cell * 0.47), 2)
        elif self.image("robot_cleaner", 8) and not guard or guard and self.image("robot_guard", 8):
            picture = self.image("robot_guard" if guard else "robot_cleaner", int(cell * 0.86), angle,
                                 None if guard else color)
            self.screen.blit(picture, picture.get_rect(center=(cx, cy)))
            pg.draw.circle(self.screen, color, (cx, cy), int(cell * 0.42), 2)
            rad = math.radians(angle)
            dx, dy = -math.sin(rad), -math.cos(rad)
            tip = (cx + dx * cell * 0.55, cy + dy * cell * 0.55)
            base = (cx + dx * cell * 0.4, cy + dy * cell * 0.4)
            side = (dy * cell * 0.11, -dx * cell * 0.11)
            pg.draw.polygon(self.screen, color, [tip, (base[0] + side[0], base[1] + side[1]),
                                                 (base[0] - side[0], base[1] - side[1])])
        else:
            rad = math.radians(angle)
            dx, dy = -math.sin(rad), -math.cos(rad)
            r = cell * 0.38
            tip = (cx + dx * r, cy + dy * r)
            left = (cx - dx * r * 0.7 + dy * r * 0.75, cy - dy * r * 0.7 - dx * r * 0.75)
            right = (cx - dx * r * 0.7 - dy * r * 0.75, cy - dy * r * 0.7 + dx * r * 0.75)
            if guard:
                box = pg.Rect(0, 0, int(r * 1.5), int(r * 1.5))
                box.center = (cx, cy)
                pg.draw.rect(self.screen, color, box, 3)
                pg.draw.line(self.screen, color, (cx, cy), tip, 3)
            else:
                pg.draw.polygon(self.screen, color, [tip, left, right])
        start = night.start_battery[index] if index < len(night.start_battery) else None
        battery = getattr(night.robots[index], "battery", None)
        if start and isinstance(battery, int):
            share = max(0.0, min(1.0, battery / start))
            bar = pg.Rect(0, 0, int(cell * 0.7), 5)
            bar.midtop = (cx, cy + cell * 0.42)
            pg.draw.rect(self.screen, (20, 26, 28), bar.inflate(2, 2))
            fill = (108, 196, 120) if share > 0.5 else (229, 171, 72) if share > 0.2 else (226, 88, 72)
            pg.draw.rect(self.screen, fill, (bar.x, bar.y, int(bar.width * share), bar.height))
        waited = night.waits[index] if index < len(night.waits) else 0
        if waited:
            alarm = night.stuck[index] if index < len(night.stuck) else False
            label = self.tiny.render(f"ждёт {waited}" + ("!" if alarm else ""), True, self.PANEL if alarm else self.TEXT)
            bubble = label.get_rect().inflate(10, 4)
            bubble.midbottom = (cx, cy - cell * 0.42)
            pg.draw.rect(self.screen, self.ACCENT if alarm else self.PANEL, bubble, border_radius=6)
            pg.draw.rect(self.screen, self.ACCENT if alarm else self.EDGE, bubble, 1, border_radius=6)
            self.screen.blit(label, label.get_rect(center=bubble.center))

    def draw(self):
        pg, night = self.pg, self.night
        self.fit_canvas()
        width, height = self.screen.get_size()
        self.screen.fill(self.BACKGROUND)
        self.text("Ночная смена", 24, 14, font=self.heading)
        self.draw_button("reload", "Загрузить код", "R")
        for i, scene in enumerate(halls.HALLS):
            self.draw_button(f"hall{i}", scene["title"])
        self.wrapped("Линия - след робота, над ждущим роботом - сколько тактов он ждёт. Ходят по порядку списка справа.",
                     26, 119, width - 52, self.MUTED)
        pg.draw.rect(self.screen, (27, 38, 42), self.tray)
        pg.draw.rect(self.screen, (65, 77, 78), self.tray, 1)
        hall = night.hall
        w, h = len(hall[0]), len(hall)
        cell = self.canvas.width // w
        self.draw_hall(cell)
        self.draw_grid(cell)
        pg.draw.rect(self.screen, (88, 101, 101), self.canvas.inflate(2, 2), 1)
        for x in range(0, w, 4):
            xx = self.canvas.x + x * cell
            self.text(x, xx + 1, self.canvas.y - 23, (145, 158, 157), self.small)
            pg.draw.line(self.screen, (91, 108, 107), (xx, self.canvas.y - 5), (xx, self.canvas.y - 2))
        for y in range(0, h, 4):
            self.text(y, self.canvas.x - 23, self.canvas.y + y * cell - 5, (145, 158, 157), self.small)
        progress = min(1.0, (self.frame - self.anim_from) / max(1, self.anim_length))
        ease = progress * progress * (3 - 2 * progress)
        try:
            self.draw_robots(cell, ease)
        except Exception as error:  # noqa: BLE001 - данные робота испорчены, окно продолжает работать
            night.fail(error)
        sx = self.sidebar.x
        self.text("Смена", sx, 147, font=self.bold)
        self.draw_button("add", "Добавить робота")
        self.draw_button("smart", "Уборщик с памятью", "M")
        removed, told = night.report()
        self.text(f"Убрано в зале: {removed} из {night.total}", sx, 278, font=self.bold)
        self.text(f"Роботы докладывают: {told}", sx, 302, self.TEXT, self.small)
        self.text("Роботы", sx, 340, font=self.bold)
        y = 368
        for index in range(len(night.robots)):
            try:
                line = night.describe(index)
            except Exception as error:  # noqa: BLE001
                night.fail(error)
                break
            pg.draw.rect(self.screen, ROBOT_COLORS[index % len(ROBOT_COLORS)], (sx, y + 4, 12, 12))
            y = self.wrapped(line, sx + 20, y, self.sidebar.width - 20, self.TEXT)
        transport = {"play": "Пауза" if night.running else "Запустить", "step": "Один шаг (N)",
                     "reset": "Сброс", "speed": f"Темп x{self.speed}"}
        for name, label in transport.items():
            self.draw_button(name, label)
        minutes = 20 * 60 + night.ticks * 3
        clock = f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"
        self.text(f"Такт {night.ticks}   {clock}", sx, self.sidebar.bottom - 44, self.TEXT, self.small)
        state = "Идёт" if night.running else "Пауза"
        self.text(f"{state}  {w}x{h}", sx, self.sidebar.bottom - 24, self.MUTED, self.small)
        pg.draw.line(self.screen, self.EDGE, self.status.topleft, self.status.topright)
        color = self.ACCENT if night.error else self.MUTED
        offset = 160 if night.error else 2
        if night.error:
            self.text("Ошибка в коде", self.status.x + 2, self.status.y + 11, color, self.bold)
        message = night.error or night.notice or "R - загрузить изменения robot.py. Пробел - запустить смену."
        self.wrapped(message, self.status.x + offset, self.status.y + 11, self.status.width - offset - 6, color)
        pg.display.flip()

    def run(self, max_frames=None, screenshot=None):
        clock = self.pg.time.Clock()
        try:
            while not self.closed and (max_frames is None or self.frame < max_frames):
                for event in self.pg.event.get():
                    self.handle_event(event)
                if self.night.running:
                    self.night.timer += 1
                    period = max(1, 8 // self.speed)
                    if self.night.timer % period == 0 and self.night.tick():
                        self.ticked(period)
                for spark in self.sparkles:
                    spark[2] -= 1
                self.sparkles = [spark for spark in self.sparkles if spark[2] > 0]
                self.draw()
                self.frame += 1
                clock.tick(30)
            if screenshot:
                target = Path(screenshot)
                target.parent.mkdir(parents=True, exist_ok=True)
                self.pg.image.save(self.screen, str(target))
        finally:
            self.pg.quit()
        return self.frame


def main():
    parser = argparse.ArgumentParser(description="Ночная смена")
    parser.add_argument("--hall", type=int, default=0)
    parser.add_argument("--frames", type=int)
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--smoke-test", action="store_true")
    args = parser.parse_args()
    if args.smoke_test:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    night = Night(args.hall)
    try:
        app = LabApp(night)
    except ImportError:
        parser.exit(1, "Нет PyGame: python -m pip install -r requirements.txt\n")
    if args.smoke_test:
        night.add_spare()
        for _ in range(30):
            night.tick()
        removed, told = night.report()
        print(f"SMOKE: такт {night.ticks}, роботов {len(night.robots)}, убрано {removed}, доклад {told}. {night.error}")
    app.run(args.frames if args.frames is not None else 3 if args.smoke_test else None, args.screenshot)


if __name__ == "__main__":
    main()
