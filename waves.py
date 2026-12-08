#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy",
#   "requests",
# ]
# ///

import argparse
import math
import random
import sys
import time
import numpy as np
from clack import HEIGHT, WIDTH, clack_post

HEIGHT, WIDTH = WIDTH, HEIGHT

SUBSTEPS = 4
SPRAY_GRAVITY = 45.0


class Spray:
    """ ballistic droplets thrown off by the water """

    def __init__(self):
        self.drops = []

    def emit(self, x, y, vx, vy):
        """ launch one droplet """
        self.drops.append([x, y, vx, vy])

    def step(self, dt, floor):
        """ advance droplets, dropping any that fall below floor(x) """
        alive = []
        for x, y, vx, vy in self.drops:
            vy -= SPRAY_GRAVITY * dt
            x += vx * dt
            y += vy * dt
            if 0 <= x < WIDTH and y >= floor(x):
                alive.append([x, y, vx, vy])
        self.drops = alive

    def draw(self, frame):
        """ plot droplets onto a boolean frame """
        for x, y, _, _ in self.drops:
            row = HEIGHT - 1 - int(y)
            if 0 <= row < HEIGHT:
                frame[row, int(x)] = True


class Slosh:
    """ shallow water in a tank that is rocked from side to side """

    GRAVITY = 60.0
    DEPTH = 5.5
    DAMPING = 0.25
    VISCOSITY = 0.6
    PUSH = 15.0
    SPLASH_SPEED = 5.5

    def __init__(self):
        self.t = 0.0
        self.h = np.full(WIDTH, self.DEPTH)
        self.u = np.zeros(WIDTH + 1)
        self.spray = Spray()
        wave_speed = math.sqrt(self.GRAVITY * self.DEPTH)
        self.rock_rate = math.pi * wave_speed / WIDTH

    def rock(self):
        """ sideways acceleration of the tank right now """
        swell = 0.65 + 0.35 * math.sin(self.t * 0.23)
        return self.PUSH * swell * math.sin(self.rock_rate * self.t)

    def substep(self, dt):
        """ one explicit shallow-water update """
        h, u = self.h, self.u
        inner = u[1:-1]
        slope = h[1:] - h[:-1]
        curl = u[2:] - 2 * inner + u[:-2]
        inner += dt * (self.rock() - self.GRAVITY * slope
                       - self.DAMPING * inner + self.VISCOSITY * curl)
        upwind = np.where(inner > 0, h[:-1], h[1:])
        flux = np.zeros(WIDTH + 1)
        flux[1:-1] = inner * upwind
        before = h.copy()
        h -= dt * (flux[1:] - flux[:-1])
        np.clip(h, 0.3, HEIGHT + 2, out=h)
        self.splash((h - before) / dt)
        self.t += dt

    def splash(self, rise):
        """ throw spray when the water slams up a wall """
        for wall, inward in ((0, 1), (WIDTH - 1, -1)):
            fast = rise[wall] > self.SPLASH_SPEED
            high = self.h[wall] > self.DEPTH + 2.5
            if fast and high and random.random() < 0.35:
                self.spray.emit(wall + 0.5 + inward * random.random(),
                                self.h[wall] + 0.5,
                                inward * random.uniform(1, 7),
                                random.uniform(6, 15))

    def step(self, dt):
        """ advance the simulation and return a boolean frame """
        for _ in range(SUBSTEPS):
            self.substep(dt / SUBSTEPS)
        self.spray.step(dt, lambda x: self.h[int(x)] - 1)
        frame = np.zeros((HEIGHT, WIDTH), dtype=bool)
        for x in range(WIDTH):
            level = int(round(self.h[x]))
            if level > 0:
                frame[max(HEIGHT - level, 0):, x] = True
        self.spray.draw(frame)
        return frame


class Breaker:
    """ one wave rolling toward shore, steepening until it breaks """

    START = -6.0

    def __init__(self):
        self.x = self.START
        self.speed = random.uniform(8.0, 11.0)
        self.peak = random.uniform(6.0, 9.0)
        self.break_x = random.uniform(15.0, 20.0)
        self.collapse = 1.0
        self.broken = False

    def progress(self):
        """ 0 far out at sea, 1 at the break point """
        span = self.break_x - self.START
        return min((self.x - self.START) / span, 1.0)

    def amplitude(self):
        """ crest height above the still water """
        return self.peak * (0.3 + 0.7 * self.progress()) * self.collapse

    def lean(self):
        """ how far the crest overhangs per unit of height """
        return 0.75 * max(0.0, self.progress() - 0.4) / 0.6

    def width(self):
        """ the crest narrows as it shoals """
        return 4.2 - 1.6 * self.progress()

    def lift(self, x, above):
        """ water added at column x, as seen from a height above still """
        width = self.width()
        offset = x - self.x - self.lean() * np.maximum(above, 0.0)
        crest = np.exp(-(offset / width) ** 2)
        trough_offset = (offset - 2.2 * width) / (1.5 * width)
        trough = 0.3 * np.exp(-trough_offset ** 2)
        return self.amplitude() * (crest - trough)


class Breakers:
    """ a beach with waves that roll in, curl over and crash """

    STILL = 4.0

    def __init__(self):
        self.t = 0.0
        self.waves = [Breaker()]
        self.next_wave = random.uniform(2.2, 3.4)
        self.spray = Spray()
        columns = np.arange(WIDTH) + 0.5
        heights = np.arange(HEIGHT) + 0.5
        self.xs, self.ys = np.meshgrid(columns, heights)

    def crash(self, wave):
        """ burst the crest of a wave into spray """
        wave.broken = True
        top = self.STILL + wave.amplitude()
        tip = wave.x + wave.lean() * wave.amplitude()
        for _ in range(16):
            self.spray.emit(tip + random.uniform(-2.5, 1.5),
                            top - random.uniform(0, 3.5),
                            wave.speed * random.uniform(0.5, 1.6),
                            random.uniform(-3, 11))

    def step(self, dt):
        """ advance the simulation and return a boolean frame """
        self.t += dt
        self.next_wave -= dt
        if self.next_wave <= 0:
            self.waves.append(Breaker())
            self.next_wave = random.uniform(2.6, 4.0)
        for wave in self.waves:
            wave.x += wave.speed * dt
            if wave.x >= wave.break_x and not wave.broken:
                self.crash(wave)
            if wave.broken:
                wave.collapse *= math.exp(-dt / 0.22)
        self.waves = [w for w in self.waves if w.x < WIDTH + 12]
        self.spray.step(dt, lambda x: self.STILL - 1)

        above = self.ys - self.STILL
        ripple = 0.5 * np.sin(self.xs * 0.7 - self.t * 3.0)
        surface = self.STILL + ripple
        for wave in self.waves:
            surface = surface + wave.lift(self.xs, above)
        frame = np.flipud(self.ys <= surface)
        self.spray.draw(frame)
        return frame


def to_bitmap(frame):
    """ a boolean frame as the bytes the clack expects """
    cells = np.where(frame, b'x', b'.')
    return b'\n'.join([b''.join(row) for row in np.rot90(cells, 2)])


def preview(frame):
    """ draw a boolean frame in the terminal """
    lines = [''.join('O' if cell else ' ' for cell in row) for row in frame]
    sys.stdout.write('\x1b[H\x1b[J' + '\n'.join(lines) + '\n')
    sys.stdout.flush()


def scenes(mode, scene_seconds):
    """ yield (simulation, seconds to run it) forever """
    makers = {'slosh': [Slosh], 'waves': [Breakers],
              'both': [Breakers, Slosh]}[mode]
    while True:
        for maker in makers:
            yield maker(), scene_seconds


def run(mode, fps, scene_seconds, total_seconds, show):
    """ animate until total_seconds have passed, or forever if None """
    dt = 1.0 / fps
    started = time.monotonic()
    deadline = started
    for simulation, seconds in scenes(mode, scene_seconds):
        for _ in range(int(seconds * fps)):
            elapsed = time.monotonic() - started
            if total_seconds is not None and elapsed >= total_seconds:
                return
            show(simulation.step(dt))
            deadline = max(deadline + dt, time.monotonic() - dt)
            time.sleep(max(0.0, deadline - time.monotonic()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Crashing waves and sloshing liquid on the clack.')
    parser.add_argument('--mode', choices=['both', 'waves', 'slosh'],
                        default='both', help='Which animation to show.')
    parser.add_argument('--fps', type=float, default=12.0,
                        help='Frames per second.')
    parser.add_argument('--scene-seconds', type=float, default=25.0,
                        help='How long each animation runs in both mode.')
    parser.add_argument('--seconds', type=float, default=None,
                        help='Stop after this long (default: forever).')
    parser.add_argument('--preview', action='store_true',
                        help='Draw in the terminal instead of the clack.')
    args = parser.parse_args()

    if args.fps <= 0:
        raise ValueError('fps must be greater than zero')

    if args.preview:
        show = preview
    else:
        def show(frame):
            clack_post(to_bitmap(frame))

    try:
        run(args.mode, args.fps, args.scene_seconds, args.seconds, show)
    except KeyboardInterrupt:
        pass
