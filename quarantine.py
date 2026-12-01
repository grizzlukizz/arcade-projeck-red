"""Зона 04. Небольшая игра про выживание на Python Arcade."""

import math
import sys
from dataclasses import dataclass, field

import arcade

WIDTH, HEIGHT = 640, 690
ARENA = (20, 620, 20, 620)
WALLS = (
    (105, 240, 460, 495),
    (390, 535, 411, 448),
    (95, 220, 218, 253),
    (390, 535, 145, 180),
)
SPAWNS = [(x, y) for x in (74, 168, 264, 360, 456, 552) for y in (42, 598)]
SPAWNS += [(x, y) for x in (42, 598) for y in (130, 250, 370, 490)]

# Скорость, здоровье, размер и цвет.
ZOMBIES = {
    "normal": (85, 2, 11, (112, 166, 88)),
    "fast": (143, 2, 11, (159, 201, 88)),
    "heavy": (49, 6, 15, (60, 113, 75)),
}


@dataclass
class Zombie:
    x: float
    y: float
    kind: str
    hp: int
    corners: list = field(default_factory=list)


@dataclass
class Bullet:
    x: float
    y: float
    vx: float
    vy: float


def distance(x, y, a, b):
    return math.hypot(a - x, b - y)


def inside(rect, x, y, margin=0):
    left, right, bottom, top = rect
    return left - margin < x < right + margin and bottom - margin < y < top + margin


def move(x, y, dx, dy, size):
    left, right, bottom, top = ARENA
    new_x = max(left + size, min(right - size, x + dx))
    new_y = max(bottom + size, min(top - size, y + dy))
    if not any(inside(wall, new_x, y, size) for wall in WALLS):
        x = new_x
    if not any(inside(wall, x, new_y, size) for wall in WALLS):
        y = new_y
    return x, y


class Game(arcade.Window):
    def __init__(self, visible=True):
        super().__init__(WIDTH, HEIGHT, "Зона 04", visible=visible)
        self.background_color = (30, 33, 37)
        self.restart()
        self.state = "menu"

    def restart(self):
        self.x, self.y = 320, 320
        self.mouse_x, self.mouse_y = 400, 320
        self.health, self.magazine, self.reserve = 5, 30, 90
        self.wave = self.kills = 0
        self.shot_timer = self.hurt_timer = self.wave_timer = 0
        self.firing = False
        self.keys = set()
        self.zombies, self.bullets, self.supplies = [], [], []
        self.state = "play"
        self.next_wave()

    def next_wave(self):
        self.wave += 1
        self.wave_timer = 2
        for i in range(min(18, 3 + self.wave * 2)):
            x, y = SPAWNS[(self.wave * 4 + i) % len(SPAWNS)]
            kind = "normal"
            if self.wave >= 3 and i % 5 == 4:
                kind = "heavy"
            elif self.wave >= 2 and i % 3 == 2:
                kind = "fast"
            self.zombies.append(Zombie(x, y, kind, ZOMBIES[kind][1]))

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE:
            self.keys.clear()
            self.firing = False
            if self.state == "play":
                self.state = "pause"
            elif self.state == "pause":
                self.state = "play"
            else:
                self.state = "menu"
        elif key == arcade.key.ENTER and self.state in ("menu", "over"):
            self.restart()
        elif self.state == "play":
            self.keys.add(key)
            if key == arcade.key.R:
                rounds = min(30 - self.magazine, self.reserve)
                self.magazine += rounds
                self.reserve -= rounds

    def on_key_release(self, key, modifiers):
        self.keys.discard(key)

    def on_mouse_motion(self, x, y, dx, dy):
        self.mouse_x, self.mouse_y = x, y

    def on_mouse_drag(self, x, y, dx, dy, buttons, modifiers):
        self.on_mouse_motion(x, y, dx, dy)

    def on_mouse_press(self, x, y, button, modifiers):
        self.mouse_x, self.mouse_y = x, y
        self.firing = self.state == "play" and button == arcade.MOUSE_BUTTON_LEFT

    def on_mouse_release(self, x, y, button, modifiers):
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.firing = False

    def on_update(self, delta_time):
        if self.state != "play":
            return
        dt = min(delta_time, .04)
        dx = int(arcade.key.D in self.keys or arcade.key.RIGHT in self.keys)
        dx -= int(arcade.key.A in self.keys or arcade.key.LEFT in self.keys)
        dy = int(arcade.key.W in self.keys or arcade.key.UP in self.keys)
        dy -= int(arcade.key.S in self.keys or arcade.key.DOWN in self.keys)
        if dx or dy:
            speed = 220 * dt / math.hypot(dx, dy)
            self.x, self.y = move(self.x, self.y, dx * speed, dy * speed, 12)

        self.shot_timer -= dt
        self.hurt_timer -= dt
        length = distance(self.x, self.y, self.mouse_x, self.mouse_y)
        if self.firing and self.magazine and self.shot_timer <= 0 and length > 0:
            vx = (self.mouse_x - self.x) / length * 570
            vy = (self.mouse_y - self.y) / length * 570
            self.bullets.append(Bullet(self.x, self.y, vx, vy))
            self.magazine -= 1
            self.shot_timer = .17

        self.move_bullets(dt)
        self.move_zombies(dt)
        for supply in self.supplies[:]:
            if distance(self.x, self.y, *supply) < 23:
                self.reserve += 18
                self.health = min(5, self.health + 1)
                self.supplies.remove(supply)
        if self.health <= 0:
            self.state = "over"
            self.firing = False
        elif not self.zombies:
            self.wave_timer -= dt
            if self.wave_timer <= 0:
                self.next_wave()

    def move_bullets(self, dt):
        for bullet in self.bullets[:]:
            # Два коротких шага помогают попадать даже в небольшие цели.
            for _ in range(2):
                bullet.x += bullet.vx * dt / 2
                bullet.y += bullet.vy * dt / 2
                if not inside(ARENA, bullet.x, bullet.y) or any(
                    inside(wall, bullet.x, bullet.y) for wall in WALLS
                ):
                    self.bullets.remove(bullet)
                    break
                for zombie in self.zombies:
                    if distance(bullet.x, bullet.y, zombie.x, zombie.y) > ZOMBIES[zombie.kind][2]:
                        continue
                    zombie.hp -= 1
                    self.bullets.remove(bullet)
                    if zombie.hp == 0:
                        self.zombies.remove(zombie)
                        self.kills += 1
                        if self.kills % 4 == 0:
                            self.supplies.append((zombie.x, zombie.y))
                            self.supplies = self.supplies[-8:]
                    break
                else:
                    continue
                break

    def move_zombies(self, dt):
        for zombie in self.zombies:
            speed, _, size, _ = ZOMBIES[zombie.kind]
            gap = distance(zombie.x, zombie.y, self.x, self.y)
            if gap <= size + 12:
                zombie.corners.clear()
                if self.hurt_timer <= 0:
                    self.health -= 1
                    self.hurt_timer = .7
                continue
            if zombie.corners and distance(zombie.x, zombie.y, *zombie.corners[0]) < 2:
                zombie.corners.pop(0)
            target_x, target_y = zombie.corners[0] if zombie.corners else (self.x, self.y)
            length = distance(zombie.x, zombie.y, target_x, target_y)
            if length == 0:
                continue
            dx, dy = (target_x - zombie.x) / length, (target_y - zombie.y) / length
            step = min(speed * dt, length)
            x, y = move(zombie.x, zombie.y, dx * step, dy * step, size)
            if distance(zombie.x, zombie.y, x, y) < .02:
                zombie.corners = self.go_around(zombie, dx, dy, size)
            zombie.x, zombie.y = x, y

    def go_around(self, zombie, dx, dy, size):
        for wall in WALLS:
            if not inside(wall, zombie.x + dx * 6, zombie.y + dy * 6, size):
                continue
            left, right, bottom, top = wall
            pad = size + 8
            corners = [(left-pad, bottom-pad), (left-pad, top+pad),
                       (right+pad, bottom-pad), (right+pad, top+pad)]
            if zombie.x <= left - size:
                options = ((0, 2), (1, 3))
            elif zombie.x >= right + size:
                options = ((2, 0), (3, 1))
            elif zombie.y <= bottom - size:
                options = ((0, 1), (2, 3))
            else:
                options = ((1, 0), (3, 2))
            first, second = min(options, key=lambda pair:
                distance(zombie.x, zombie.y, *corners[pair[0]])
                + distance(self.x, self.y, *corners[pair[1]]))
            return [corners[first], corners[second]]
        return []

    def on_draw(self):
        self.clear()
        arcade.draw_lrbt_rectangle_filled(*ARENA, (62, 67, 68))
        for wall in WALLS:
            arcade.draw_lrbt_rectangle_filled(*wall, (115, 115, 122))
        for x, y in self.supplies:
            arcade.draw_lrbt_rectangle_filled(x - 7, x + 7, y - 7, y + 7, (101, 182, 232))
        for bullet in self.bullets:
            arcade.draw_circle_filled(bullet.x, bullet.y, 3, (247, 215, 112))
        for zombie in self.zombies:
            _, _, size, color = ZOMBIES[zombie.kind]
            arcade.draw_circle_filled(zombie.x, zombie.y, size, color)

        angle = math.atan2(self.mouse_y - self.y, self.mouse_x - self.x)
        color = (227, 108, 99) if self.hurt_timer > .45 else (84, 146, 216)
        arcade.draw_circle_filled(self.x, self.y, 12, color)
        arcade.draw_line(self.x, self.y, self.x + math.cos(angle) * 20,
                         self.y + math.sin(angle) * 20, (26, 29, 34), 5)
        arcade.draw_text(f"Волна {self.wave}     Здоровье {self.health}     Убито {self.kills}",
                         20, 655, arcade.color.WHITE, 15)
        arcade.draw_text(f"АК-47   {self.magazine} / {self.reserve}     R — перезарядка",
                         20, 630, arcade.color.WHITE, 14)
        if self.state == "play" and not self.zombies:
            arcade.draw_text("Следующая волна…", 320, 588, arcade.color.WHITE, 15, anchor_x="center")
        if self.state != "play":
            self.draw_menu()

    def draw_menu(self):
        arcade.draw_lrbt_rectangle_filled(80, 560, 205, 435, (34, 37, 39))
        title = {"menu": "Зона 04", "pause": "Пауза", "over": "Ты проиграл"}[self.state]
        arcade.draw_text(title, 320, 371, arcade.color.WHITE, 35, anchor_x="center")
        if self.state == "menu":
            lines = ("WASD или стрелки — движение", "ЛКМ — огонь, R — перезарядка", "Enter — начать")
        elif self.state == "pause":
            lines = ("Esc — продолжить",)
        else:
            lines = (f"Волна {self.wave}. Убито {self.kills}.", "Enter — начать заново", "Esc — в меню")
        for i, line in enumerate(lines):
            arcade.draw_text(line, 320, 326 - i * 32, arcade.color.WHITE, 15, anchor_x="center")


if __name__ == "__main__":
    if "--check-build" in sys.argv:
        shader = arcade.resources.resolve(":system:shaders/shape_element_list_fs.glsl")
        if not shader.read_bytes():
            raise RuntimeError("Не найден ресурс Arcade")
    else:
        Game()
        arcade.run()
