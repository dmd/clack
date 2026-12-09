#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy",
#   "requests",
# ]
# ///

import argparse
import time
import numpy as np
from clack import HEIGHT, WIDTH, clack_post
from waves import to_bitmap, preview

HEIGHT, WIDTH = WIDTH, HEIGHT

LOUDEST = 9
LOW, MID, HIGH, TICK = 170, 90, 60, 60

RHYTHMS = {
    'samba': {
        'bpm': 100, 'steps_per_beat': 4,
        'voices': [
            ('surdo', LOW, '3...9...3...9...3...9...3...9.5.'),
            ('tamborim', MID, '6.6.66.6.6.6.66.'),
            ('agogo', HIGH, '6.6.4.446.66.4.4'),
            ('caixa', TICK, '7227722772277227'),
        ]},
    'bossa': {
        'bpm': 140, 'steps_per_beat': 2,
        'voices': [
            ('kick', LOW, '6..66..6'),
            ('rim', MID, '9..9..9...9..9..'),
            ('hat', TICK, '5353535353535353'),
        ]},
    'rock': {
        'bpm': 120, 'steps_per_beat': 2,
        'voices': [
            ('kick', LOW, '9...97..9..997..'),
            ('snare', MID, '..9...9...9...99'),
            ('hat', TICK, '6363636363636363'),
        ]},
    'funk': {
        'bpm': 96, 'steps_per_beat': 4,
        'voices': [
            ('kick', LOW, '9.9...9..9...9..9.9...9..9.9..9.'),
            ('snare', MID, '....9..2.2.29..2....9..2.2.29.99'),
            ('hat', TICK, '6262626262626262'),
        ]},
    'salsa': {
        'bpm': 100, 'steps_per_beat': 4,
        'voices': [
            ('conga', LOW, '...5..77...5..77'),
            ('clave', MID, '9..9..9...9.9...'),
            ('cascara', HIGH, '6.66.6.66.66.6.6'),
            ('guiro', TICK, '6.336.336.336.33'),
        ]},
    'shuffle': {
        'bpm': 110, 'steps_per_beat': 3,
        'voices': [
            ('kick', LOW, '9.....9.4...9.....9..4.4'),
            ('snare', MID, '...9.....9.....9.....9.6'),
            ('hat', TICK, '6.36.36.36.3'),
        ]},
    'bembe': {
        'bpm': 120, 'steps_per_beat': 3,
        'voices': [
            ('low drum', LOW, '9.....6..6..9.....6.66..'),
            ('bell', MID, '8.8.88.8.8.8'),
            ('high drum', HIGH, '..66....66..'),
            ('shaker', TICK, '633633633633'),
        ]},
}


class Voice:
    """ one instrument: a pool of discs and the rhythm it plays """

    def __init__(self, name, first_disc, size, pattern):
        self.name = name
        self.discs = np.arange(first_disc, first_disc + size)
        self.pattern = pattern

    def flips(self, step):
        """ how many discs this voice flips on a step """
        mark = self.pattern[step % len(self.pattern)]
        if mark == '.':
            return 0
        return max(1, round(int(mark) / LOUDEST * len(self.discs)))

    def hit(self, discs, step):
        """ flip this voice's discs for a step, more of them when louder """
        chosen = self.discs[:self.flips(step)]
        discs[chosen] = ~discs[chosen]


def build_voices(rhythm):
    """ give each voice of a rhythm its own run of discs """
    voices = []
    first_disc = 0
    for name, size, pattern in rhythm['voices']:
        voices.append(Voice(name, first_disc, size, pattern))
        first_disc += size
    if first_disc > HEIGHT * WIDTH:
        raise ValueError('rhythm needs more discs than the clack has')
    return voices


def play(rhythm, bpm, seconds, show, lateness):
    """ play one rhythm, recording how late each step was shown """
    voices = build_voices(rhythm)
    step_seconds = 60.0 / bpm / rhythm['steps_per_beat']
    discs = np.zeros(HEIGHT * WIDTH, dtype=bool)
    step = 0
    start = time.monotonic() + step_seconds
    while seconds is None or step * step_seconds < seconds:
        for voice in voices:
            voice.hit(discs, step)
        due = start + step * step_seconds
        time.sleep(max(0.0, due - time.monotonic()))
        show(discs.reshape(HEIGHT, WIDTH))
        lateness.append(time.monotonic() - due)
        step += 1


def playlist(choice, seconds, each):
    """ yield (name, seconds to play) for the chosen rhythm or all """
    if choice != 'all':
        yield choice, seconds
        return
    started = time.monotonic()
    while True:
        for name in RHYTHMS:
            if seconds is not None:
                remaining = seconds - (time.monotonic() - started)
                if remaining <= 0:
                    return
                yield name, min(each, remaining)
            else:
                yield name, each


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Play drum rhythms with the sound of flipping discs.')
    parser.add_argument('rhythm', nargs='?', default='all',
                        choices=['all'] + list(RHYTHMS),
                        help='Which rhythm to play (default: each in turn).')
    parser.add_argument('--bpm', type=float, default=None,
                        help="Tempo, overriding the rhythm's own.")
    parser.add_argument('--seconds', type=float, default=None,
                        help='Stop after this long (default: forever).')
    parser.add_argument('--each', type=float, default=16.0,
                        help='Seconds per rhythm when playing all.')
    parser.add_argument('--preview', action='store_true',
                        help='Draw in the terminal instead of the clack.')
    args = parser.parse_args()

    if args.bpm is not None and args.bpm <= 0:
        raise ValueError('bpm must be greater than zero')
    if args.each <= 0:
        raise ValueError('each must be greater than zero')

    if args.preview:
        show = preview
    else:
        def show(frame):
            clack_post(to_bitmap(frame))

    lateness = []
    try:
        for name, duration in playlist(args.rhythm, args.seconds, args.each):
            rhythm = RHYTHMS[name]
            bpm = args.bpm or rhythm['bpm']
            if not args.preview:
                print('{} at {:g} bpm'.format(name, bpm))
            play(rhythm, bpm, duration, show, lateness)
    except KeyboardInterrupt:
        pass
    if lateness:
        print('steps: {}  mean delay: {:.0f} ms  worst: {:.0f} ms'.format(
            len(lateness), 1000 * np.mean(lateness),
            1000 * np.max(lateness)))
