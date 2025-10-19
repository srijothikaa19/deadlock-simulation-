import pygame
import random

# ---------- Configuration ----------
pygame.init()
WIDTH, HEIGHT = 900, 800
WIN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Traffic Simulator — Deadlock (realistic spawn)")

# Colors
WHITE = (255, 255, 255)
BLACK = (20, 20, 20)
ROAD = (40, 40, 40)
SIDEWALK = (100, 100, 100)
GRASS = (34, 139, 34)
ACCENT = (30, 144, 255)
RED = (220, 20, 60)
GREEN = (0, 200, 0)
BLUE = (65, 105, 225)
ORANGE = (255, 140, 0)
YELLOW = (255, 215, 0)
BAR_BG = (245, 245, 245)

# UI
BAR_HEIGHT = 64
FONT = pygame.font.SysFont("Arial", 20)
BIG_FONT = pygame.font.SysFont("Arial", 56)

# Simulation params
SAFE_GAP = 36         # minimal pixels gap between cars (rear-to-front)
CAR_SIZE = 28
MAX_SPEED = 3.2
ACCEL = 0.12
BRAKE = 0.45

# How many cars per lane when creating a deadlock (1 = single blocking car per lane,
# higher values simulate multiple processes queued behind)
DEADLOCK_CARS_PER_LANE = 2

# Lane coordinates (spawn positions aligned to lanes)
lane_x_up = WIDTH // 2 - 40               # x for cars moving up (spawn bottom)
lane_x_down = WIDTH // 2 + 15             # x for cars moving down (spawn top)
lane_y_left = HEIGHT // 2 - 40 + BAR_HEIGHT   # y for cars moving right (spawn left)
lane_y_right = HEIGHT // 2 + 15 + BAR_HEIGHT  # y for cars moving left (spawn right)

# Intersection rectangle (visual + logical)
INTER_X = WIDTH // 2 - 60
INTER_Y = HEIGHT // 2 - 60 + BAR_HEIGHT
INTER_W = 120
INTER_H = 120
INTER_RECT = pygame.Rect(INTER_X, INTER_Y, INTER_W, INTER_H)

# ---------- Classes ----------

class TrafficLight:
    def __init__(self, x, y, orientation):
        self.x = x
        self.y = y
        self.orientation = orientation  # 'vertical' or 'horizontal'
        self.state = "green"            # 'green','yellow','red'
        self.timer = 0
        self.duration = {"green": 240, "yellow": 60, "red": 240}

    def update(self):
        self.timer += 1
        if self.timer > self.duration[self.state]:
            if self.state == "green":
                self.state = "yellow"
            elif self.state == "yellow":
                self.state = "red"
            else:
                self.state = "green"
            self.timer = 0

    def draw(self, surf):
        if self.orientation == "vertical":
            pygame.draw.rect(surf, SIDEWALK, (self.x - 12, self.y - 12, 34, 98), border_radius=6)
            pygame.draw.circle(surf, RED if self.state == "red" else (80, 80, 80), (self.x + 5, self.y), 12)
            pygame.draw.circle(surf, YELLOW if self.state == "yellow" else (80, 80, 80), (self.x + 5, self.y + 32), 12)
            pygame.draw.circle(surf, GREEN if self.state == "green" else (80, 80, 80), (self.x + 5, self.y + 64), 12)
        else:
            pygame.draw.rect(surf, SIDEWALK, (self.x - 12, self.y - 12, 98, 34), border_radius=6)
            pygame.draw.circle(surf, RED if self.state == "red" else (80, 80, 80), (self.x, self.y + 5), 12)
            pygame.draw.circle(surf, YELLOW if self.state == "yellow" else (80, 80, 80), (self.x + 32, self.y + 5), 12)
            pygame.draw.circle(surf, GREEN if self.state == "green" else (80, 80, 80), (self.x + 64, self.y + 5), 12)

    def is_green(self):
        return self.state == "green"


class Car:
    def __init__(self, x, y, direction, color):
        self.x = float(x)
        self.y = float(y)
        self.direction = direction  # 'up','down','left','right'
        self.color = color
        self.width = CAR_SIZE
        self.height = CAR_SIZE
        self.waiting = False
        self.passed_intersection = False
        self.speed = 0.0

    def front_pos(self):
        if self.direction == "up":
            return (self.x + self.width / 2, self.y)
        if self.direction == "down":
            return (self.x + self.width / 2, self.y + self.height)
        if self.direction == "left":
            return (self.x, self.y + self.height / 2)
        return (self.x + self.width, self.y + self.height / 2)

    def update(self, lights, lane_queue, deadlock_active=False):
        """
        lane_queue: list of cars in same lane ordered front-most -> back-most.
        deadlock_active: stops cars that are inside intersection (they will be "stuck").
        """
        leader = None
        try:
            idx = lane_queue.index(self)
            if idx > 0:
                leader = lane_queue[idx - 1]
        except ValueError:
            leader = None

        must_brake = False

        # Leader gap check
        if leader:
            if self.direction in ("up", "down"):
                if self.direction == "up":
                    gap = self.y - (leader.y + leader.height)
                else:
                    gap = leader.y - (self.y + self.height)
            else:
                if self.direction == "left":
                    gap = self.x - (leader.x + leader.width)
                else:
                    gap = leader.x - (self.x + self.width)
            if gap < SAFE_GAP:
                must_brake = True

        # If deadlock_active, cars that are inside the intersection remain stopped
        front = self.front_pos()
        if deadlock_active and INTER_RECT.collidepoint(front):
            must_brake = True

        # Light-based approach (only if not passed intersection yet and not deadlock entering)
        if not self.passed_intersection and not deadlock_active:
            if self.direction == "up":
                approach_line = INTER_Y + INTER_H  # bottom of intersection
                if self.y <= approach_line and not lights["vertical"].is_green():
                    must_brake = True
            elif self.direction == "down":
                approach_line = INTER_Y
                if self.y + self.height >= approach_line and not lights["vertical"].is_green():
                    must_brake = True
            elif self.direction == "left":
                approach_line = INTER_X + INTER_W
                if self.x <= approach_line and not lights["horizontal"].is_green():
                    must_brake = True
            elif self.direction == "right":
                approach_line = INTER_X
                if self.x + self.width >= approach_line and not lights["horizontal"].is_green():
                    must_brake = True

        # Smooth braking/acceleration
        if must_brake:
            self.speed = max(0.0, self.speed - BRAKE)
            self.waiting = True
        else:
            self.speed = min(MAX_SPEED, self.speed + ACCEL)
            self.waiting = False

        # Move
        if self.direction == "up":
            self.y -= self.speed
        elif self.direction == "down":
            self.y += self.speed
        elif self.direction == "left":
            self.x -= self.speed
        elif self.direction == "right":
            self.x += self.speed

        # Mark passed intersection once fully crossed
        if not self.passed_intersection:
            if self.direction == "up" and self.y + self.height < INTER_Y:
                self.passed_intersection = True
            if self.direction == "down" and self.y > INTER_Y + INTER_H:
                self.passed_intersection = True
            if self.direction == "left" and self.x + self.width < INTER_X:
                self.passed_intersection = True
            if self.direction == "right" and self.x > INTER_X + INTER_W:
                self.passed_intersection = True

    def draw(self, win):
        r = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        pygame.draw.rect(win, self.color, r, border_radius=4)
        pygame.draw.rect(win, BLACK, r, 1, border_radius=4)
        # small directional triangle
        cx = int(self.x + self.width/2)
        cy = int(self.y + self.height/2)
        s = 8
        if self.direction == "up":
            pygame.draw.polygon(win, BLACK, [(cx, cy - s), (cx - s//1.5, cy + s//2), (cx + s//1.5, cy + s//2)])
        elif self.direction == "down":
            pygame.draw.polygon(win, BLACK, [(cx, cy + s), (cx - s//1.5, cy - s//2), (cx + s//1.5, cy - s//2)])
        elif self.direction == "left":
            pygame.draw.polygon(win, BLACK, [(cx - s, cy), (cx + s//2, cy - s//1.5), (cx + s//2, cy + s//1.5)])
        else:
            pygame.draw.polygon(win, BLACK, [(cx + s, cy), (cx - s//2, cy - s//1.5), (cx - s//2, cy + s//1.5)])


# ---------- Utilities ----------

def spawn_allowed_in_lane(lane_list, spawn_x, spawn_y, dir):
    """Return True if spawn spot has SAFE_GAP from back-most car in lane."""
    if not lane_list:
        return True
    back = lane_list[-1]  # back-most (farthest from intersection)
    if dir == "up":
        return spawn_y - (back.y + back.height) > SAFE_GAP
    elif dir == "down":
        return back.y - (spawn_y + CAR_SIZE) > SAFE_GAP
    elif dir == "left":
        return spawn_x - (back.x + back.width) > SAFE_GAP
    else:  # right
        return back.x - (spawn_x + CAR_SIZE) > SAFE_GAP


def draw_top_bar(win, passed_cars, mode):
    pygame.draw.rect(win, BAR_BG, (0,0,WIDTH,BAR_HEIGHT))
    text = FONT.render(f"Passed Cars: {passed_cars}   Mode: {mode.upper()}   (N = Normal | D = Deadlock)", True, BLACK)
    win.blit(text, (20, 18))


def draw_roads(win):
    # grass
    pygame.draw.rect(win, GRASS, (0, BAR_HEIGHT, WIDTH, HEIGHT - BAR_HEIGHT))
    # sidewalks
    pygame.draw.rect(win, SIDEWALK, (INTER_X - 80, BAR_HEIGHT, 80, HEIGHT - BAR_HEIGHT))
    pygame.draw.rect(win, SIDEWALK, (INTER_X + INTER_W, BAR_HEIGHT, 80, HEIGHT - BAR_HEIGHT))
    pygame.draw.rect(win, SIDEWALK, (0, INTER_Y - 80, WIDTH, 80))
    pygame.draw.rect(win, SIDEWALK, (0, INTER_Y + INTER_H, WIDTH, 80))
    # roads
    pygame.draw.rect(win, ROAD, (INTER_X, BAR_HEIGHT, INTER_W, HEIGHT - BAR_HEIGHT))
    pygame.draw.rect(win, ROAD, (0, INTER_Y, WIDTH, INTER_H))
    # intersection border
    pygame.draw.rect(win, (220,220,220), (INTER_X, INTER_Y, INTER_W, INTER_H), 3, border_radius=6)
    # dashed lane lines outside intersection
    dash_len = 18; gap = 12
    y = BAR_HEIGHT + 10
    while y < INTER_Y - 10:
        pygame.draw.line(win, WHITE, (WIDTH//2 - 10, y), (WIDTH//2 - 10, y + dash_len), 2)
        pygame.draw.line(win, WHITE, (WIDTH//2 + 10, y), (WIDTH//2 + 10, y + dash_len), 2)
        y += dash_len + gap
    y = INTER_Y + INTER_H + 10
    while y < HEIGHT - 10:
        pygame.draw.line(win, WHITE, (WIDTH//2 - 10, y), (WIDTH//2 - 10, y + dash_len), 2)
        pygame.draw.line(win, WHITE, (WIDTH//2 + 10, y), (WIDTH//2 + 10, y + dash_len), 2)
        y += dash_len + gap
    x = 10
    while x < INTER_X - 10:
        pygame.draw.line(win, WHITE, (x, HEIGHT//2 - 10 + BAR_HEIGHT), (x + dash_len, HEIGHT//2 - 10 + BAR_HEIGHT), 2)
        pygame.draw.line(win, WHITE, (x, HEIGHT//2 + 10 + BAR_HEIGHT), (x + dash_len, HEIGHT//2 + 10 + BAR_HEIGHT), 2)
        x += dash_len + gap
    x = INTER_X + INTER_W + 10
    while x < WIDTH - 10:
        pygame.draw.line(win, WHITE, (x, HEIGHT//2 - 10 + BAR_HEIGHT), (x + dash_len, HEIGHT//2 - 10 + BAR_HEIGHT), 2)
        pygame.draw.line(win, WHITE, (x, HEIGHT//2 + 10 + BAR_HEIGHT), (x + dash_len, HEIGHT//2 + 10 + BAR_HEIGHT), 2)
        x += dash_len + gap


# ---------- Main ----------

def main():
    clock = pygame.time.Clock()
    lanes = {"up": [], "down": [], "left": [], "right": []}
    cars = []
    passed_cars = 0
    spawn_timer = 0
    mode = "normal"

    # deadlock state variables
    deadlock_entering = False   # during this period lights allow entering
    deadlock_timer = 0
    DEADLOCK_ENTER_DURATION = 90  # frames (about 1.5s) to let cars move into intersection
    deadlock_active = False     # after entering phase, cars inside intersection remain stuck

    lights = {
        "vertical": TrafficLight(WIDTH // 2 + 80, HEIGHT // 2 - 100 + BAR_HEIGHT, "vertical"),
        "horizontal": TrafficLight(WIDTH // 2 - 100, HEIGHT // 2 + 80 + BAR_HEIGHT, "horizontal"),
    }

    run = True
    while run:
        clock.tick(60)
        WIN.fill((200,200,200))

        draw_roads(WIN)
        draw_top_bar(WIN, passed_cars, mode)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_n:
                    mode = "normal"
                    deadlock_entering = False
                    deadlock_active = False
                    # reset lights to normal cycle
                    for light in lights.values():
                        light.state = "green"
                        light.timer = 0
                    # keep existing traffic
                elif event.key == pygame.K_d:
                    mode = "deadlock"
                    # clear lanes & cars, prepare new deadlock spawn from approaches
                    for lane in lanes.values():
                        lane.clear()
                    cars.clear()
                    deadlock_entering = True
                    deadlock_timer = 0
                    deadlock_active = False
                    # spawn multiple cars per lane (they start off-screen and will move in during entering)
                    # spawn positions depend on direction; spawn back-most first so ordering is front->back
                    # we'll assemble a temp list and then sort lanes
                    # 'up' cars spawn at bottom (y large), leader closest to intersection should have smallest y among these spawns
                    for dir_name in ["up","down","left","right"]:
                        for i in range(DEADLOCK_CARS_PER_LANE):
                            # offset each car behind the next by SAFE_GAP + CAR_SIZE
                            offset = i * (CAR_SIZE + SAFE_GAP)
                            if dir_name == "up":
                                sx, sy = lane_x_up, HEIGHT + offset
                                c = Car(sx, sy, "up", RED if i==0 and dir_name=="up" else random.choice([RED,BLUE,GREEN,ORANGE]))
                            elif dir_name == "down":
                                sx, sy = lane_x_down, -CAR_SIZE + BAR_HEIGHT - offset
                                c = Car(sx, sy, "down", BLUE if i==0 and dir_name=="down" else random.choice([RED,BLUE,GREEN,ORANGE]))
                            elif dir_name == "left":
                                sx, sy = WIDTH + offset, lane_y_right
                                c = Car(sx, sy, "left", GREEN if i==0 and dir_name=="left" else random.choice([RED,BLUE,GREEN,ORANGE]))
                            else:  # right
                                sx, sy = -CAR_SIZE - offset, lane_y_left
                                c = Car(sx, sy, "right", ORANGE if i==0 and dir_name=="right" else random.choice([RED,BLUE,GREEN,ORANGE]))
                            lanes[dir_name].append(c)
                            cars.append(c)
                    # ensure lights are green during entering so leaders can move in
                    for light in lights.values():
                        light.state = "green"
                        light.timer = 0

        # Update lights:
        if mode == "normal" and not deadlock_entering:
            for light in lights.values():
                light.update()
                light.draw(WIN)
        else:
            # If deadlock entering, force lights green for both directions temporarily (to let cars enter)
            if deadlock_entering:
                # show green visually
                for light in lights.values():
                    light.state = "green"
                    light.draw(WIN)
                deadlock_timer += 1
                if deadlock_timer > DEADLOCK_ENTER_DURATION:
                    # stop allowing entry — force red for both and activate deadlock
                    deadlock_entering = False
                    deadlock_active = True
                    for light in lights.values():
                        light.state = "red"
                        light.timer = 0
            else:
                for light in lights.values():
                    light.draw(WIN)

        # spawn new cars in normal mode (respecting lane spacing)
        if mode == "normal" and not deadlock_entering:
            spawn_timer += 1
            if spawn_timer > 80:
                spawn_timer = 0
                direction = random.choice(["up","down","left","right"])
                color = random.choice([RED, BLUE, GREEN, ORANGE])
                if direction == "up":
                    sx, sy = lane_x_up, HEIGHT
                elif direction == "down":
                    sx, sy = lane_x_down, -CAR_SIZE + BAR_HEIGHT
                elif direction == "left":
                    sx, sy = WIDTH, lane_y_right
                else:
                    sx, sy = -CAR_SIZE, lane_y_left

                if spawn_allowed_in_lane(lanes[direction], sx, sy, direction):
                    c = Car(sx, sy, direction, color)
                    lanes[direction].append(c)
                    cars.append(c)

        # Update cars per-lane (lane_list ordered front->back)
        for dir_name, lane_list in lanes.items():
            # ensure ordering: front-most car should be index 0
            # for vertical lanes, front-most is the car with smaller y for 'up', larger y for 'down'
            if lane_list:
                if dir_name == "up":
                    lane_list.sort(key=lambda c: c.y)  # smaller y nearer intersection
                elif dir_name == "down":
                    lane_list.sort(key=lambda c: -c.y)
                elif dir_name == "left":
                    lane_list.sort(key=lambda c: c.x)  # smaller x nearer intersection
                else:  # right
                    lane_list.sort(key=lambda c: -c.x)

            for car in lane_list:
                car.update(lights, lane_list, deadlock_active=deadlock_active)

        # draw cars
        for c in cars:
            c.draw(WIN)

        # cleanup off-screen cars and rebuild lanes lists and cars list
        new_cars = []
        for d in lanes:
            new_lane = []
            for car in lanes[d]:
                if -400 < car.x < WIDTH + 400 and -400 < car.y < HEIGHT + 400:
                    new_lane.append(car)
                else:
                    passed_cars += 1
            lanes[d] = new_lane
            new_cars.extend(new_lane)
        cars = new_cars

        # deadlock label
        if deadlock_active:
            dl = BIG_FONT.render("DEADLOCK!", True, RED)
            WIN.blit(dl, (WIDTH // 2 - dl.get_width()//2, BAR_HEIGHT + 8))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
