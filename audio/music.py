"""場面に合わせてBGMを切り替え、音量とフェードを管理する。"""

from enum import Enum
from pathlib import Path

import pygame

from core.game import Scene

MUSIC_DIRECTORY = Path(__file__).resolve().parents[1] / "assets" / "music"
FADE_OUT_MS = 160
FADE_IN_MS = 200


class Track(Enum):
    TITLE = "title.wav"
    VILLAGE = "village.wav"
    ARCHIVE = "archive.wav"
    FROST = "frost.wav"
    GROVE = "grove.wav"
    CANAL = "canal.wav"
    WORKSHOP = "workshop.wav"
    FORGE = "forge.wav"
    TOWER = "tower.wav"
    GARDEN = "garden.wav"
    ECHO = "echo.wav"
    RECORDS = "records.wav"
    BATTLE = "battle.wav"
    VICTORY = "victory.wav"
    DEFEAT = "defeat.wav"


RESULT_TRACKS = (Track.VICTORY, Track.DEFEAT)
SCENE_TRACKS = {
    Scene.TITLE: Track.TITLE,
    Scene.INTRO: Track.TITLE,
    Scene.TUTORIAL: Track.VILLAGE,
    Scene.FIELD: Track.VILLAGE,
    Scene.DIALOGUE: Track.VILLAGE,
    Scene.PAUSE: Track.VILLAGE,
    Scene.BATTLE: Track.BATTLE,
}


def track_for(scene: Scene, settings_parent: Scene, won_battle: bool, theme: str = "village") -> Track:
    if scene == Scene.SETTINGS:
        scene = settings_parent
    if scene == Scene.RESULT:
        return Track.VICTORY if won_battle else Track.DEFEAT
    if scene in (Scene.FIELD, Scene.DIALOGUE, Scene.PAUSE, Scene.QUESTS, Scene.INVENTORY,
                 Scene.SKILLS, Scene.SHOP, Scene.DEVELOPER, Scene.CODE_EDITOR, Scene.BUILDER, Scene.CODE_QUEST):
        return {"archive": Track.ARCHIVE, "ice": Track.FROST, "grove": Track.GROVE,
                "canal": Track.CANAL, "workshop": Track.WORKSHOP, "forge": Track.FORGE,
                "tower": Track.TOWER, "garden": Track.GARDEN, "echo": Track.ECHO,
                "records": Track.RECORDS, "crystal-town": Track.CANAL, "paper-town": Track.ARCHIVE,
                "grove-town": Track.GROVE, "wind-town": Track.TOWER, "star-town": Track.GARDEN,
                "harbor-town": Track.RECORDS, "citadel": Track.FORGE, "castle": Track.ECHO}.get(theme, Track.VILLAGE)
    return SCENE_TRACKS[scene]


class Music:
    def __init__(self, volume: int) -> None:
        self.track: Track | None = None
        self.volume = volume / 100
        self.gain = 0.0
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error:
            self.available = False
        else:
            self.available = True

    def set_volume(self, volume: int) -> None:
        self.volume = volume / 100
        if self.available:
            pygame.mixer.music.set_volume(self.volume * self.gain)

    def update(self, desired: Track, elapsed_ms: int) -> None:
        if not self.available:
            return
        if self.track == desired:
            if self.gain < 1.0:
                self.gain = min(1.0, self.gain + elapsed_ms / FADE_IN_MS)
                pygame.mixer.music.set_volume(self.volume * self.gain)
            return
        if self.track is not None and desired not in RESULT_TRACKS and pygame.mixer.music.get_busy():
            self.gain = max(0.0, self.gain - elapsed_ms / FADE_OUT_MS)
            pygame.mixer.music.set_volume(self.volume * self.gain)
            if self.gain > 0.0:
                return
        self._start(desired)

    def _start(self, track: Track) -> None:
        try:
            pygame.mixer.music.load(MUSIC_DIRECTORY / track.value)
            # load() リセット後に音量を適用してから再生する。
            self.gain = 1.0 if track in RESULT_TRACKS else 0.0
            pygame.mixer.music.set_volume(self.volume * self.gain)
            pygame.mixer.music.play(loops=0 if track in RESULT_TRACKS else -1)
        except (OSError, pygame.error):
            self.available = False
        else:
            self.track = track
