"""依存ライブラリなしでゲーム用のオリジナルBGMを再生成する。"""

import math
import random
import sys
import wave
from array import array
from dataclasses import dataclass, field
from pathlib import Path

RATE = 22050
OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "music"

# MIDI番号で音高を表す。60が中央のド。
type Chord = tuple[int, int, int, int]
type Phrase = tuple[tuple[float, int, float], ...]


@dataclass(frozen=True)
class Note:
    beat: float
    pitch: int
    length: float
    voice: str
    level: float


@dataclass
class Score:
    bpm: int
    beats: int
    peak: float
    loop: bool = True
    notes: list[Note] = field(default_factory=list)

    def add(self, beat: float, pitch: int, length: float, voice: str, level: float) -> None:
        self.notes.append(Note(beat, pitch, length, voice, level))

    def phrase(self, beat: float, notes: Phrase, voice: str, level: float) -> None:
        for offset, pitch, length in notes:
            self.add(beat + offset, pitch, length, voice, level)


def title() -> Score:
    score = Score(82, 32, 0.60)
    chords: tuple[Chord, ...] = (
        (50, 57, 65, 69), (46, 53, 62, 65), (48, 55, 64, 67), (45, 52, 61, 67),
        (50, 57, 65, 69), (43, 50, 62, 70), (46, 53, 62, 65), (45, 52, 61, 67),
    )
    melody: tuple[Phrase, ...] = (
        ((0.75, 69, 0.65), (1.5, 72, 0.8), (2.5, 74, 1.25)),
        ((0, 77, 1.25), (1.5, 76, 0.45), (2, 74, 0.8), (3, 69, 0.8)),
        ((0, 67, 0.9), (1, 72, 1.2), (2.5, 76, 0.75), (3.25, 74, 0.5)),
        ((0, 73, 1.7), (2, 69, 0.7), (3, 64, 0.5)),
        ((0, 65, 0.7), (1, 69, 0.7), (2, 74, 1.6)),
        ((0, 70, 0.9), (1, 74, 0.7), (2, 79, 1.15), (3.25, 77, 0.6)),
        ((0, 77, 0.8), (1, 74, 1.1), (2.5, 72, 0.7), (3.25, 70, 0.5)),
        ((0, 69, 1.1), (1.5, 73, 0.65), (2.5, 76, 0.6), (3.25, 73, 0.55)),
    )
    for bar, chord in enumerate(chords):
        start = bar * 4
        for pitch in chord[:3]:
            score.add(start, pitch, 3.8, "pad", 0.095)
        for offset, index in ((0, 0), (0.5, 1), (1.5, 2), (2, 3), (2.5, 1), (3.5, 2)):
            score.add(start + offset, chord[index], 0.85, "harp", 0.18 if index == 0 else 0.105)
        score.phrase(start, melody[bar], "glass", 0.22)
    return score


def village() -> Score:
    score = Score(102, 36, 0.54)
    chords: tuple[Chord, ...] = (
        (43, 59, 62, 67), (47, 59, 62, 66), (48, 60, 64, 67), (50, 57, 62, 66),
        (40, 55, 59, 64), (45, 57, 60, 64), (48, 60, 64, 67), (50, 54, 60, 62),
        (43, 59, 62, 67), (48, 55, 60, 64), (50, 57, 62, 66), (43, 55, 59, 62),
    )
    melody: tuple[Phrase, ...] = (
        ((0, 67, 0.82), (1, 71, 0.45), (1.5, 74, 0.45), (2, 76, 0.85)),
        ((0, 74, 0.85), (1, 71, 0.85), (2, 69, 0.85)),
        ((0, 67, 0.45), (0.5, 69, 0.45), (1, 72, 0.8), (2, 76, 0.85)),
        ((0, 74, 1.55), (1.75, 69, 0.45), (2.25, 66, 0.55)),
        ((0, 67, 0.85), (1, 71, 0.8), (2, 76, 0.85)),
        ((0, 81, 0.65), (0.75, 79, 0.7), (1.5, 76, 0.6), (2.25, 72, 0.65)),
        ((0, 74, 0.45), (0.5, 76, 0.45), (1, 79, 1.05), (2.25, 76, 0.65)),
        ((0, 74, 0.85), (1, 72, 0.85), (2, 69, 0.85)),
        ((0, 71, 0.85), (1, 67, 0.45), (1.5, 71, 0.45), (2, 74, 0.85)),
        ((0, 76, 1.05), (1.25, 79, 0.6), (2, 76, 0.85)),
        ((0, 74, 0.65), (0.75, 72, 0.65), (1.5, 69, 0.65), (2.25, 66, 0.65)),
        ((0, 67, 1.5), (2, 62, 0.45), (2.5, 66, 0.45)),
    )
    for bar, chord in enumerate(chords):
        start = bar * 3
        score.add(start, chord[0], 1.5, "harp", 0.24)
        for offset, index in ((0.75, 1), (1.25, 2), (1.75, 3), (2.25, 2), (2.75, 1)):
            score.add(start + offset, chord[index], 0.65, "harp", 0.125)
        score.phrase(start, melody[bar], "flute", 0.23)
    return score


def battle() -> Score:
    score = Score(142, 48, 0.70)
    chords: tuple[Chord, ...] = (
        (38, 50, 57, 65), (38, 50, 57, 65), (34, 46, 53, 62), (36, 48, 55, 64),
        (38, 50, 57, 65), (41, 53, 60, 69), (43, 55, 62, 70), (33, 45, 52, 61),
        (38, 50, 57, 65), (34, 46, 53, 62), (43, 55, 62, 70), (33, 45, 52, 61),
    )
    melody: tuple[Phrase, ...] = (
        ((0, 74, 0.7), (0.75, 74, 0.22), (1, 77, 0.42), (1.5, 76, 0.42), (2, 74, 1.45)),
        ((0, 69, 0.4), (0.5, 72, 0.4), (1, 74, 0.65), (2, 77, 0.45), (3, 76, 0.55)),
        ((0, 74, 0.85), (1, 77, 0.42), (1.5, 82, 0.42), (2, 81, 1.5)),
        ((0, 79, 0.65), (0.75, 76, 0.65), (1.5, 72, 0.65), (2.5, 76, 0.45), (3, 73, 0.7)),
        ((0, 74, 0.78), (1, 77, 0.48), (1.5, 81, 0.48), (2, 84, 0.85), (3, 81, 0.7)),
        ((0, 77, 0.7), (0.75, 76, 0.47), (1.25, 77, 0.68), (2, 81, 1.55)),
        ((0, 82, 0.7), (0.75, 81, 0.45), (1.25, 79, 0.62), (2, 74, 0.76), (3, 79, 0.62)),
        ((0, 76, 0.6), (0.75, 73, 0.6), (1.5, 69, 0.4), (2, 73, 0.55), (3, 76, 0.75)),
        ((0, 77, 0.4), (0.5, 76, 0.4), (1, 74, 0.7), (2, 81, 1.6)),
        ((0, 82, 0.55), (0.75, 81, 0.55), (1.5, 77, 0.55), (2.25, 74, 1.3)),
        ((0, 79, 0.75), (1, 82, 0.6), (1.75, 81, 0.6), (2.5, 79, 0.9)),
        ((0, 76, 0.45), (0.5, 77, 0.45), (1, 76, 0.45), (1.5, 73, 0.9), (3, 69, 0.52)),
    )
    for bar, chord in enumerate(chords):
        start = bar * 4
        for offset in (0, 0.5, 1.5, 2, 2.5, 3.5):
            pitch = chord[0 if offset in (0, 1.5, 2) else 1]
            score.add(start + offset, pitch, 0.45, "bass", 0.26)
        for offset in (0.75, 1.75, 2.75, 3.75):
            for pitch in chord[2:]:
                score.add(start + offset, pitch, 0.22, "reed", 0.075)
        for offset in (0, 2, 2.75):
            score.add(start + offset, 0, 0.32, "drum", 0.30)
        for offset in (1, 3):
            score.add(start + offset, 0, 0.25, "snare", 0.16)
        score.phrase(start, melody[bar], "reed", 0.27)
    return score


def dungeon(ice: bool) -> Score:
    score = Score(82 if ice else 72, 24, 0.48)
    chords = ((45, 57, 60, 64), (41, 57, 60, 65), (43, 55, 59, 62),
              (40, 52, 56, 62), (45, 57, 60, 64), (40, 52, 56, 62))
    for bar, chord in enumerate(chords):
        start = bar * 4
        for pitch in chord[:3]:
            score.add(start, pitch, 3.7, "pad", 0.075)
        for offset, index in ((0, 0), (1, 2), (2, 1), (3, 3), (3.5, 1)):
            score.add(start + offset, chord[index] + (12 if ice and offset else 0), 0.65, "glass" if ice else "harp", 0.15)
        if not ice and bar % 2 == 0:
            score.add(start + 2, 0, 0.35, "drum", 0.13)
    return score


def grove() -> Score:
    score = Score(90, 24, 0.48)
    chords = ((45, 57, 60, 64), (48, 55, 60, 67), (41, 57, 60, 65),
              (43, 55, 62, 67), (45, 57, 60, 64), (40, 55, 59, 62))
    for bar, chord in enumerate(chords):
        start = bar * 4
        score.add(start, chord[0], 2.6, "pad", 0.17)
        for offset, pitch in zip((0, 0.75, 1.5), chord[1:]):
            score.add(start + offset, pitch, 0.62, "flute", 0.20)
            score.add(start + offset + 2, pitch + 12, 0.46, "harp", 0.075)
    return score


def district(place: str) -> Score:
    bpm, root, melody, backing = {
        "canal": (88, 50, "flute", "harp"),
        "workshop": (112, 45, "glass", "reed"),
        "forge": (96, 43, "harp", "pad"),
    }[place]
    score = Score(bpm, 32, 0.50)
    for bar, offset in enumerate((0, 5, 2, 7, 0, 9, 5, 7)):
        start = 4 * bar
        note = root + offset
        score.add(start, note, 2.9, backing, 0.16)
        score.add(start + 1.5, note + 7, 1.8, backing, 0.10)
        for beat, pitch, length in ((0.25, 12, 0.62), (1, 16, 0.38), (2, 19, 0.7), (3.25, 16, 0.48)):
            score.add(start + beat, note + pitch, length, melody, 0.22 if beat == 2 else 0.16)
    return score


def tower() -> Score:
    score = Score(100, 32, 0.46)
    for bar, root in enumerate((57, 60, 55, 53, 57, 62, 60, 55)):
        beat = bar * 4
        score.add(beat, root - 12, 3.5, "pad", 0.16)
        score.add(beat + 1.5, root + 12, 1.4, "glass", 0.12)
        score.phrase(beat, ((0, root, 0.75), (1, root + 7, 0.42),
                            (2, root + 10, 0.48), (2.75, root + 7, 0.95)), "flute", 0.22)
    return score


def garden() -> Score:
    score = Score(104, 32, 0.48)
    for bar, root in enumerate((55, 59, 60, 62, 55, 64, 60, 62)):
        start = bar * 4
        score.add(start, root - 12, 3.2, "pad", 0.16)
        score.phrase(start, ((0, root, 0.68), (0.75, root + 4, 0.45), (1.5, root + 7, 0.95)), "harp", 0.21)
        score.phrase(start, ((2.25, root + 12, 0.45), (3.25, root + 7, 0.50)), "glass", 0.15)
    return score


def echo_library() -> Score:
    score = Score(92, 32, 0.48)
    for bar, root in enumerate((45, 48, 50, 47, 45, 53, 50, 47)):
        beat = bar * 4
        score.add(beat, root, 3.2, "pad", 0.17)
        score.add(beat + 0.25, root + 12, 0.7, "reed", 0.21)
        score.add(beat + 1.5, root + 19, 0.45, "glass", 0.13)
        score.add(beat + 2.6, root + 12, 0.65, "glass", 0.10)
    return score


def memory_vault() -> Score:
    score = Score(90, 24, 0.47)
    for bar, root in enumerate((50, 53, 57, 55, 53, 48)):
        start = bar * 4
        score.add(start, root - 12, 3.4, "pad", 0.17)
        score.phrase(start, ((0.5, root + 12, 0.7), (1.5, root + 19, 0.5), (3, root + 16, 0.75)), "glass", 0.19)
        score.add(start + 2, root + 7, 1.2, "harp", 0.14)
    return score


def ending(won: bool) -> Score:
    score = Score(96, 5, 0.58 if won else 0.45, loop=False)
    if won:
        score.phrase(0, ((0, 74, 0.35), (0.4, 77, 0.35), (0.8, 81, 0.35), (1.2, 86, 2.6)), "glass", 0.29)
        for pitch in (50, 57, 65, 69, 74):
            score.add(1.2, pitch, 2.3, "harp", 0.12)
    else:
        score.phrase(0, ((0, 74, 0.85), (1, 70, 0.75), (2, 69, 1.35)), "flute", 0.22)
        for pitch in (45, 57, 61, 65):
            score.add(1.75, pitch, 1.8, "pad", 0.13)
    return score


# 各音色の倍音、立ち上がり、余韻、減衰を定義する。
VOICES = {
    "harp": ((1, 0.36, 0.16, 0.06), 0.008, 0.28, 3.8),
    "glass": ((1, 0.08, 0.25, 0.04), 0.016, 0.38, 1.7),
    "pad": ((1, 0.21, 0.08, 0), 0.22, 0.48, 0),
    "flute": ((1, 0.14, 0.04, 0), 0.032, 0.085, 0),
    "bass": ((1, 0.40, 0.16, 0), 0.008, 0.09, 2.5),
    "reed": ((1, 0.46, 0.23, 0.10), 0.013, 0.075, 0.75),
}


def synthesize(score: Score) -> array:
    seconds_per_beat = 60 / score.bpm
    audio = array("f", [0.0]) * round(score.beats * seconds_per_beat * RATE)
    for note in score.notes:
        start = round(note.beat * seconds_per_beat * RATE)
        duration = note.length * seconds_per_beat
        if note.voice in VOICES:
            mix_note(audio, start, duration, note, score.loop)
        else:
            mix_percussion(audio, start, duration, note, score.loop)

    gain = 32767 * score.peak / max(abs(value) for value in audio)
    pcm = array("h", (round(value * gain) for value in audio))
    if sys.byteorder != "little":
        pcm.byteswap()
    return pcm


def mix_note(audio: array, start: int, duration: float, note: Note, loop: bool) -> None:
    harmonics, attack, release, decay = VOICES[note.voice]
    frequency = 440 * 2 ** ((note.pitch - 69) / 12)
    omega = math.tau * frequency
    active = [(index * omega, amount) for index, amount in enumerate(harmonics, 1) if amount]
    for sample in range(round((duration + release) * RATE)):
        index = start + sample
        if not loop and index >= len(audio):
            break
        time = sample / RATE
        envelope = min(1.0, time / attack, (duration + release - time) / release)
        phase_time = time
        if note.voice in ("flute", "pad"):
            phase_time += 0.00014 * math.sin(math.tau * 4.6 * time)
        value = sum(amount * math.sin(phase * phase_time) for phase, amount in active)
        audio[index % len(audio)] += value * note.level * envelope * math.exp(-decay * time)


def mix_percussion(audio: array, start: int, duration: float, note: Note, loop: bool) -> None:
    noise = random.Random(start)
    for sample in range(round(duration * RATE)):
        index = start + sample
        if not loop and index >= len(audio):
            break
        time = sample / RATE
        if note.voice == "drum":
            phase = math.tau * (48 * time + 2 * (1 - math.exp(-time * 33)))
            value = math.sin(phase) * math.exp(-time * 22)
        else:
            value = noise.uniform(-1, 1) * math.exp(-time * 32)
        envelope = min(1.0, time * 280, (duration - time) * 160)
        audio[index % len(audio)] += note.level * value * envelope


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    scores = {
        "title": title(), "village": village(), "battle": battle(),
        "victory": ending(True), "defeat": ending(False),
        "archive": dungeon(False), "frost": dungeon(True), "grove": grove(), "tower": tower(), "garden": garden(),
        "echo": echo_library(), "records": memory_vault(),
        **{place: district(place) for place in ("canal", "workshop", "forge")},
    }
    for name, score in scores.items():
        path = OUTPUT / f"{name}.wav"
        with wave.open(str(path), "wb") as stream:
            stream.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            stream.writeframes(synthesize(score).tobytes())
        print(path.name)
