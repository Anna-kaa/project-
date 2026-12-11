"""Робот-уборщик. Пока он один."""

DIRECTIONS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
RIGHT = {"N": "E", "E": "S", "S": "W", "W": "N"}

hall = None
x = 0
y = 0
direction = "E"
battery = 0
cleaned = 0
trail = []


def start(new_hall, start_x, start_y, start_direction, start_battery):
    global hall, x, y, direction, battery, cleaned, trail
    hall = new_hall
    x, y = start_x, start_y
    direction = start_direction
    battery = start_battery
    cleaned = 0
    trail = [(x, y)]


def is_free(x, y):
    return 0 <= y < len(hall) and 0 <= x < len(hall[y]) and hall[y][x] != "#"


def step(robots):
    global x, y, direction, battery, cleaned
    if battery == 0:
        return
    dx, dy = DIRECTIONS[direction]
    if not is_free(x + dx, y + dy):
        direction = RIGHT[direction]
        return
    x, y = x + dx, y + dy
    battery -= 1
    trail.append((x, y))
    if hall[y][x] == "*":
        hall[y][x] = "."
        cleaned += 1
