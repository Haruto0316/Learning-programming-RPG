import wave

import pygame
import pytest

from audio.music import FADE_IN_MS, FADE_OUT_MS, MUSIC_DIRECTORY, Music, Track, track_for
from core.game import Scene


@pytest.mark.parametrize("track", list(Track))
def test_each_track_is_valid_audio(track):
    with wave.open(str(MUSIC_DIRECTORY / track.value), "rb") as stream:
        assert (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) == (1, 2, 22050)
        assert stream.getnframes() > (22050 if track in (Track.VICTORY, Track.DEFEAT) else 22050 * 15)
        assert any(stream.readframes(22050))


def test_bgm_follows_scene_transitions_and_preserves_volume(monkeypatch):
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.mixer.quit()
    music = Music(60)
    try:
        assert music.available
        music.update(track_for(Scene.TITLE, Scene.TITLE, False), 0)
        music.update(track_for(Scene.SETTINGS, Scene.TITLE, False), FADE_IN_MS)
        assert music.track == Track.TITLE
        assert pygame.mixer.music.get_busy()
        assert pygame.mixer.music.get_volume() == pytest.approx(0.60, abs=0.01)

        music.update(track_for(Scene.FIELD, Scene.TITLE, False), FADE_OUT_MS // 2)
        assert music.track == Track.TITLE
        assert pygame.mixer.music.get_volume() == pytest.approx(0.30, abs=0.01)
        music.update(track_for(Scene.DIALOGUE, Scene.TITLE, False), FADE_OUT_MS // 2)
        assert music.track == Track.VILLAGE
        music.update(track_for(Scene.SETTINGS, Scene.PAUSE, False), FADE_IN_MS)
        assert music.track == Track.VILLAGE
        music.set_volume(0)

        music.update(track_for(Scene.BATTLE, Scene.PAUSE, False), FADE_OUT_MS)
        music.update(Track.BATTLE, FADE_IN_MS)
        assert music.track == Track.BATTLE
        assert pygame.mixer.music.get_volume() == 0.0
        music.set_volume(40)
        assert pygame.mixer.music.get_volume() == pytest.approx(0.40, abs=0.01)

        music.update(track_for(Scene.RESULT, Scene.PAUSE, True), 0)
        assert music.track == Track.VICTORY
        pygame.mixer.music.stop()
        music.update(Track.VICTORY, FADE_IN_MS)
        assert not pygame.mixer.music.get_busy()
        music.update(track_for(Scene.RESULT, Scene.PAUSE, False), 0)
        assert music.track == Track.DEFEAT
    finally:
        pygame.mixer.quit()


def test_audio_device_failure_allows_silent_play(monkeypatch):
    pygame.mixer.quit()

    def unavailable():
        raise pygame.error("audio device unavailable")

    monkeypatch.setattr(pygame.mixer, "init", unavailable)
    music = Music(60)
    music.update(Track.TITLE, FADE_IN_MS)
    music.set_volume(20)
    assert not music.available
    assert music.track is None
