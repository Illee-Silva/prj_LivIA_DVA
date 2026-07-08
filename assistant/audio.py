from __future__ import annotations

import asyncio
import ctypes
from dataclasses import dataclass
from io import BytesIO
import wave
from pathlib import Path
import tempfile
import uuid
from collections import deque
from threading import Lock
import threading
import time

import numpy as np

try:
    import edge_tts
except Exception:  # pragma: no cover - fallback
    edge_tts = None

try:
    import pyttsx3
except Exception:  # pragma: no cover - fallback
    pyttsx3 = None

try:
    import sounddevice as sd
except Exception:  # pragma: no cover - fallback
    sd = None

try:
    import speech_recognition as sr
except Exception:  # pragma: no cover - fallback
    sr = None

try:
    import miniaudio
except Exception:  # pragma: no cover - fallback
    miniaudio = None


@dataclass
class ListeningResult:
    text: str
    audio: np.ndarray | None
    sample_rate: int


_CURRENT_MEDIA_ALIAS: str | None = None
_CURRENT_MEDIA_LOCK = Lock()
_CURRENT_SPEECH_DEVICE = None
_CURRENT_SPEECH_TEMPFILE: Path | None = None


def stop_current_speech(stop_music: bool = False) -> None:
    global _CURRENT_MEDIA_ALIAS, _CURRENT_SPEECH_DEVICE, _CURRENT_SPEECH_TEMPFILE

    if stop_music:
        try:
            from .storage import stop_music_playback
            stop_music_playback()
        except Exception:
            pass

    with _CURRENT_MEDIA_LOCK:
        speech_device = _CURRENT_SPEECH_DEVICE
        speech_tempfile = _CURRENT_SPEECH_TEMPFILE
        _CURRENT_SPEECH_DEVICE = None
        _CURRENT_SPEECH_TEMPFILE = None

    if speech_device is not None:
        try:
            speech_device.stop()
            speech_device.close()
        except Exception:
            pass

    if speech_tempfile is not None:
        try:
            speech_tempfile.unlink(missing_ok=True)
        except Exception:
            pass

    with _CURRENT_MEDIA_LOCK:
        if _CURRENT_MEDIA_ALIAS is None:
            return

        try:
            ctypes.windll.winmm.mciSendStringW(f"stop {_CURRENT_MEDIA_ALIAS}", None, 0, None)
            ctypes.windll.winmm.mciSendStringW(f"close {_CURRENT_MEDIA_ALIAS}", None, 0, None)
        except Exception:
            pass
        finally:
            _CURRENT_MEDIA_ALIAS = None


class VoiceIO:
    PT_BR_EDGE_VOICES = ["pt-BR-FranciscaNeural", "pt-BR-AntonioNeural"]

    def __init__(self, language: str = "pt-BR") -> None:
        self.language = language
        self.engine = None
        self.engine_voice = None
        if pyttsx3 is not None:
            try:
                self.engine = pyttsx3.init()
                self.engine.setProperty("rate", 175)
                self.engine_voice = self._select_pyttsx3_voice()
                if self.engine_voice is not None:
                    self.engine.setProperty("voice", self.engine_voice)
            except Exception:
                self.engine = None
                self.engine_voice = None

    def speak(self, text: str) -> None:
        print(f"Assistente: {text}")
        stop_current_speech(stop_music=False)
        if self._speak_edge_tts(text):
            return
        if self.engine is None:
            return
        try:
            self.engine.say(text)
            self.engine.runAndWait()
        except Exception:
            pass

    def speak_blocking(self, text: str) -> None:
        print(f"Assistente: {text}")
        stop_current_speech(stop_music=False)
        if self._speak_edge_tts_blocking(text):
            return

        if self.engine is not None:
            try:
                self.engine.stop()
                self.engine.say(text)
                self.engine.runAndWait()
                time.sleep(0.15)
                return
            except Exception:
                pass

        if self._speak_edge_tts(text):
            time.sleep(max(1.0, min(10.0, len(text) / 12.0)))

    def _select_pyttsx3_voice(self) -> str | None:
        if self.engine is None:
            return None

        try:
            voices = self.engine.getProperty("voices") or []
        except Exception:
            return None

        for voice in voices:
            voice_id = getattr(voice, "id", "")
            voice_name = getattr(voice, "name", "")
            voice_languages = getattr(voice, "languages", []) or []
            if any("pt" in str(language).lower() for language in voice_languages):
                return voice_id
            if "portugu" in str(voice_name).lower() or "brazil" in str(voice_name).lower() or "pt" in str(voice_id).lower():
                return voice_id
        return None

    def _speak_edge_tts(self, text: str) -> bool:
        if edge_tts is None:
            return False

        voice = self.PT_BR_EDGE_VOICES[0]
        temp_file = Path(tempfile.gettempdir()) / f"virtual_assistant_tts_{uuid.uuid4().hex}.mp3"

        async def _generate() -> None:
            communicate = edge_tts.Communicate(text=text, voice=voice)
            await communicate.save(str(temp_file))

        def _playback_worker() -> None:
            global _CURRENT_SPEECH_DEVICE, _CURRENT_SPEECH_TEMPFILE

            try:
                asyncio.run(_generate())
                if miniaudio is not None:
                    info = miniaudio.get_file_info(str(temp_file))
                    device = miniaudio.PlaybackDevice(
                        output_format=miniaudio.SampleFormat.SIGNED16,
                        nchannels=info.nchannels,
                        sample_rate=info.sample_rate,
                    )
                    stream = miniaudio.stream_file(
                        str(temp_file),
                        output_format=miniaudio.SampleFormat.SIGNED16,
                        nchannels=info.nchannels,
                        sample_rate=info.sample_rate,
                    )
                    with _CURRENT_MEDIA_LOCK:
                        _CURRENT_SPEECH_DEVICE = device
                        _CURRENT_SPEECH_TEMPFILE = temp_file
                    device.start(stream)
                    return
                self._play_media_file(temp_file)
            except Exception:
                try:
                    temp_file.unlink(missing_ok=True)
                except Exception:
                    pass

        threading.Thread(target=_playback_worker, daemon=True).start()
        return True

    def _speak_edge_tts_blocking(self, text: str) -> bool:
        if edge_tts is None:
            return False

        voice = self.PT_BR_EDGE_VOICES[0]
        temp_file = Path(tempfile.gettempdir()) / f"virtual_assistant_tts_{uuid.uuid4().hex}.mp3"

        async def _generate() -> None:
            communicate = edge_tts.Communicate(text=text, voice=voice)
            await communicate.save(str(temp_file))

        try:
            asyncio.run(_generate())
            self._play_media_file(temp_file)
            return True
        except Exception:
            try:
                temp_file.unlink(missing_ok=True)
            except Exception:
                pass
            return False

    def _play_media_file(self, file_path: Path) -> None:
        global _CURRENT_MEDIA_ALIAS

        alias = f"tts_{uuid.uuid4().hex}"
        command_open = f'open "{file_path}" type mpegvideo alias {alias}'
        command_play = f"play {alias} wait"
        command_close = f"close {alias}"

        with _CURRENT_MEDIA_LOCK:
            _CURRENT_MEDIA_ALIAS = alias

        ctypes.windll.winmm.mciSendStringW(command_open, None, 0, None)
        try:
            ctypes.windll.winmm.mciSendStringW(command_play, None, 0, None)
        finally:
            ctypes.windll.winmm.mciSendStringW(command_close, None, 0, None)
            with _CURRENT_MEDIA_LOCK:
                if _CURRENT_MEDIA_ALIAS == alias:
                    _CURRENT_MEDIA_ALIAS = None

    def listen(self, seconds: int = 20, sample_rate: int = 16000) -> ListeningResult:
        if sd is None or sr is None:
            text = input("Você: ").strip()
            return ListeningResult(text=text, audio=None, sample_rate=sample_rate)

        print("Fale agora...")
        try:
            block_duration = 0.12
            block_size = int(sample_rate * block_duration)
            max_blocks = max(1, int(seconds / block_duration))
            pre_roll_blocks = max(1, int(0.5 / block_duration))
            silence_limit = 1.4
            minimum_voice_seconds = 0.4
            threshold = 0.015
            silence_floor = threshold * 0.65

            recorded_blocks: list[np.ndarray] = []
            recent_blocks: deque[np.ndarray] = deque(maxlen=pre_roll_blocks)
            speech_started = False
            voice_duration = 0.0
            silence_duration = 0.0

            with sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32", blocksize=block_size) as stream:
                for _ in range(max_blocks):
                    chunk, _ = stream.read(block_size)
                    samples = np.squeeze(chunk)
                    if samples.size == 0:
                        continue

                    rms = float(np.sqrt(np.mean(np.square(samples), dtype=np.float64)))

                    if not speech_started:
                        recent_blocks.append(samples.copy())
                        if rms >= threshold:
                            speech_started = True
                            recorded_blocks.extend(recent_blocks)
                            voice_duration += block_duration * len(recent_blocks)
                            recent_blocks.clear()
                        continue

                    recorded_blocks.append(samples.copy())
                    voice_duration += block_duration
                    if rms < silence_floor:
                        silence_duration += block_duration
                    else:
                        silence_duration = 0.0

                    if voice_duration >= minimum_voice_seconds and silence_duration >= silence_limit:
                        break

            if not recorded_blocks:
                return ListeningResult(text="", audio=None, sample_rate=sample_rate)

            samples = np.concatenate(recorded_blocks)
            if samples.size == 0:
                return ListeningResult(text="", audio=None, sample_rate=sample_rate)

            samples = np.clip(samples, -1.0, 1.0)
            int_samples = (samples * 32767).astype(np.int16)
            wav_bytes = self._as_wav_bytes(int_samples, sample_rate)
            recognizer = sr.Recognizer()
            audio_data = sr.AudioData(wav_bytes, sample_rate, 2)
            text = recognizer.recognize_google(audio_data, language=self.language).strip()
            return ListeningResult(text=text, audio=int_samples, sample_rate=sample_rate)
        except sr.UnknownValueError:
            return ListeningResult(text="", audio=None, sample_rate=sample_rate)
        except sr.RequestError:
            text = input("Você: ").strip()
            return ListeningResult(text=text, audio=None, sample_rate=sample_rate)
        except Exception:
            text = input("Você: ").strip()
            return ListeningResult(text=text, audio=None, sample_rate=sample_rate)

    def _as_wav_bytes(self, samples: np.ndarray, sample_rate: int) -> bytes:
        buffer = BytesIO()
        with wave.open(buffer, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(np.asarray(samples, dtype=np.int16).tobytes())
        return buffer.getvalue()


def analyze_emotion(samples: np.ndarray | None, sample_rate: int, transcript: str) -> str:
    return ""