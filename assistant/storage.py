from __future__ import annotations

import array
import json
import subprocess
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import tempfile
from threading import Lock
from typing import Iterable
import uuid

import numpy as np

try:
    import miniaudio
except Exception:  # pragma: no cover - fallback
    miniaudio = None

try:
    import imageio_ffmpeg
except Exception:  # pragma: no cover - fallback
    imageio_ffmpeg = None

try:
    import sounddevice as sd
except Exception:  # pragma: no cover - fallback
    sd = None

from .config import DATA_DIR, MUSIC_CACHE_DIR, NOTES_FILE


SUPPORTED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".webm"}


_CURRENT_MUSIC_PROCESS: subprocess.Popen | None = None
_CURRENT_MUSIC_LOCK = Lock()
_CURRENT_MINIAUDIO_DEVICE = None
_CURRENT_MINIAUDIO_STREAM = None
_CURRENT_MUSIC_STREAM = None
_CURRENT_MUSIC_FILE: Path | None = None
_CURRENT_MUSIC_TEMPFILE: Path | None = None
_CURRENT_MUSIC_VOLUME_PERCENT = 100


@dataclass
class Note:
    kind: str
    content: str
    created_at: str


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_notes() -> list[Note]:
    ensure_data_dir()
    if not NOTES_FILE.exists():
        return []
    try:
        payload = json.loads(NOTES_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    notes: list[Note] = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict):
            continue
        notes.append(
            Note(
                kind=str(item.get("kind", "nota")),
                content=str(item.get("content", "")).strip(),
                created_at=str(item.get("created_at", "")),
            )
        )
    return notes


def save_note(content: str, kind: str = "nota") -> Note:
    ensure_data_dir()
    notes = load_notes()
    note = Note(kind=kind, content=content.strip(), created_at=datetime.now().isoformat(timespec="seconds"))
    notes.append(note)
    NOTES_FILE.write_text(
        json.dumps([note.__dict__ for note in notes], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return note


def normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


def find_local_audio_files() -> list[Path]:
    if not MUSIC_CACHE_DIR.exists():
        return []
    files = [file for file in MUSIC_CACHE_DIR.rglob("*") if file.is_file() and file.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS]
    return sorted(files)


def cleanup_music_cache(file_path: Path | None) -> None:
    if file_path is None:
        return

    try:
        music_dir = MUSIC_CACHE_DIR.resolve()
        target_dir = file_path.resolve().parent
        if music_dir not in target_dir.parents and target_dir != music_dir:
            return
    except Exception:
        return

    for cached_file in file_path.parent.glob(f"{file_path.stem}.*"):
        try:
            if cached_file.is_file():
                cached_file.unlink(missing_ok=True)
        except Exception:
            pass


def _scale_music_chunk(chunk: array.array, volume_percent: int) -> array.array:
    volume_factor = max(0, min(volume_percent, 100)) / 100.0
    if volume_factor >= 0.999:
        return chunk

    scaled = array.array(chunk.typecode)
    if chunk.typecode in {"h", "H"}:
        minimum = -32768 if chunk.typecode == "h" else 0
        maximum = 32767 if chunk.typecode == "h" else 65535
        for sample in chunk:
            scaled_sample = int(sample * volume_factor)
            if scaled_sample < minimum:
                scaled_sample = minimum
            if scaled_sample > maximum:
                scaled_sample = maximum
            scaled.append(scaled_sample)
        return scaled

    return chunk


def set_music_volume(volume_percent: int) -> int:
    global _CURRENT_MUSIC_VOLUME_PERCENT

    volume_percent = max(0, min(int(volume_percent), 100))
    with _CURRENT_MUSIC_LOCK:
        _CURRENT_MUSIC_VOLUME_PERCENT = volume_percent
    return volume_percent


def get_music_volume() -> int:
    with _CURRENT_MUSIC_LOCK:
        return _CURRENT_MUSIC_VOLUME_PERCENT


def open_music(query: str | None = None) -> str:
    ensure_data_dir()
    audio_files = find_local_audio_files()
    query_normalized = normalize_whitespace(query or "").strip()
    if query_normalized:
        matching = [file for file in audio_files if query_normalized.lower() in file.stem.lower()]
        for candidate in matching:
            playable = ensure_playable_audio(candidate)
            try:
                backend = play_local_audio(playable)
            except RuntimeError:
                continue
            return f"Tocando '{playable.stem}' pelo terminal via {backend}."
        downloaded = download_music(query_normalized)
        if downloaded is not None:
            try:
                playable = ensure_playable_audio(downloaded)
                backend = play_local_audio(playable)
            except RuntimeError as exc:
                return str(exc)
            return f"Baixei e iniciei '{playable.stem}' pelo terminal via {backend}."
        return f"Não consegui baixar a música para {query_normalized}."
    if audio_files:
        for candidate in audio_files:
            playable = ensure_playable_audio(candidate)
            try:
                backend = play_local_audio(playable)
            except RuntimeError:
                continue
            return f"Tocando '{playable.stem}' pelo terminal via {backend}."
    return "Diga o nome da música para eu baixar e tocar pelo terminal."


def download_music(query: str) -> Path | None:
    try:
        from yt_dlp import YoutubeDL
    except Exception:
        return None

    MUSIC_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    output_template = str(MUSIC_CACHE_DIR / "%(title)s-%(id)s.%(ext)s")
    options = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "default_search": "ytsearch1",
    }

    search_term = query if query.startswith(("http://", "https://")) else f"ytsearch1:{query}"

    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(search_term, download=True)
            if isinstance(info, dict) and info.get("entries"):
                entries = [entry for entry in info["entries"] if entry]
                if not entries:
                    return None
                info = entries[0]
            if not isinstance(info, dict):
                return None

            file_path = Path(ydl.prepare_filename(info))
            if file_path.exists():
                return ensure_playable_audio(file_path)

            candidates = list(MUSIC_CACHE_DIR.glob(f"{file_path.stem}.*"))
            return ensure_playable_audio(candidates[0]) if candidates else None
    except Exception:
        return None


def ensure_playable_audio(file_path: Path) -> Path:
    if file_path.suffix.lower() == ".wav":
        return file_path

    if imageio_ffmpeg is None:
        return file_path

    playable_path = file_path.with_suffix(".wav")
    if playable_path.exists() and playable_path.stat().st_mtime >= file_path.stat().st_mtime:
        return playable_path

    ffmpeg_executable = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg_executable,
        "-y",
        "-i",
        str(file_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "44100",
        str(playable_path),
    ]
    subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return playable_path


def _prepare_playback_file(file_path: Path) -> tuple[Path, Path | None]:
    try:
        file_path.as_posix().encode("ascii")
        return file_path, None
    except UnicodeEncodeError:
        temp_path = Path(tempfile.gettempdir()) / f"virtual_assistant_music_{uuid.uuid4().hex}{file_path.suffix}"
        shutil.copy2(file_path, temp_path)
        return temp_path, temp_path


def play_local_audio(file_path: Path) -> str:
    global _CURRENT_MUSIC_PROCESS, _CURRENT_MINIAUDIO_DEVICE, _CURRENT_MINIAUDIO_STREAM, _CURRENT_MUSIC_STREAM, _CURRENT_MUSIC_FILE, _CURRENT_MUSIC_TEMPFILE

    playback_path, temp_copy = _prepare_playback_file(file_path)

    if sd is not None and miniaudio is not None:
        try:
            decoded = miniaudio.decode_file(
                str(playback_path),
                output_format=miniaudio.SampleFormat.SIGNED16,
            )
            samples = np.asarray(decoded.samples, dtype=np.int16)
            if samples.ndim == 1:
                samples = samples.reshape((-1, decoded.nchannels))
            elif samples.ndim != 2:
                samples = samples.reshape((-1, decoded.nchannels))

            total_frames = samples.shape[0]
            frame_index = 0

            def callback(outdata, frames, time, status):
                nonlocal frame_index
                if status:
                    pass

                start = frame_index
                end = min(start + frames, total_frames)
                chunk = samples[start:end]

                outdata.fill(0)
                if chunk.size:
                    volume_factor = get_music_volume() / 100.0
                    if volume_factor < 0.999:
                        chunk = np.clip(chunk.astype(np.float32) * volume_factor, -32768, 32767).astype(np.int16)
                    outdata[: chunk.shape[0], : chunk.shape[1]] = chunk

                frame_index = end
                if frame_index >= total_frames:
                    cleanup_music_cache(file_path)
                    if temp_copy is not None:
                        temp_copy.unlink(missing_ok=True)
                    raise sd.CallbackStop()

            stream = sd.OutputStream(
                samplerate=decoded.sample_rate,
                channels=decoded.nchannels,
                dtype="int16",
                callback=callback,
            )
            stream.start()
            with _CURRENT_MUSIC_LOCK:
                _CURRENT_MUSIC_STREAM = stream
                _CURRENT_MUSIC_FILE = file_path
                _CURRENT_MUSIC_TEMPFILE = temp_copy
            return "sounddevice"
        except Exception:
            with _CURRENT_MUSIC_LOCK:
                _CURRENT_MUSIC_STREAM = None

    if miniaudio is not None:
        try:
            decoded = miniaudio.decode_file(
                str(playback_path),
                output_format=miniaudio.SampleFormat.SIGNED16,
            )
            device = miniaudio.PlaybackDevice(
                output_format=miniaudio.SampleFormat.SIGNED16,
                nchannels=decoded.nchannels,
                sample_rate=decoded.sample_rate,
            )
            samples = decoded.samples
            channels = decoded.nchannels
            total_frames = len(samples) // channels

            def music_stream() -> Iterable[array.array]:
                global _CURRENT_MINIAUDIO_DEVICE, _CURRENT_MINIAUDIO_STREAM, _CURRENT_MUSIC_FILE

                try:
                    frames = yield b""
                    frame_index = 0
                    while frame_index < total_frames:
                        frames_to_send = max(1, int(frames))
                        end_frame = min(frame_index + frames_to_send, total_frames)
                        start_sample = frame_index * channels
                        end_sample = end_frame * channels
                        chunk = samples[start_sample:end_sample]
                        frame_index = end_frame
                        frames = yield _scale_music_chunk(chunk, get_music_volume())
                finally:
                    cleanup_music_cache(file_path)
                    if temp_copy is not None:
                        temp_copy.unlink(missing_ok=True)
                    with _CURRENT_MUSIC_LOCK:
                        if _CURRENT_MUSIC_FILE == file_path:
                            _CURRENT_MINIAUDIO_DEVICE = None
                            _CURRENT_MINIAUDIO_STREAM = None
                            _CURRENT_MUSIC_FILE = None
                            _CURRENT_MUSIC_TEMPFILE = None

            callback = music_stream()
            next(callback)
            device.start(callback)
            with _CURRENT_MUSIC_LOCK:
                _CURRENT_MINIAUDIO_DEVICE = device
                _CURRENT_MINIAUDIO_STREAM = callback
                _CURRENT_MUSIC_FILE = file_path
                _CURRENT_MUSIC_TEMPFILE = temp_copy
            return "miniaudio"
        except Exception:
            with _CURRENT_MUSIC_LOCK:
                _CURRENT_MINIAUDIO_DEVICE = None
                _CURRENT_MINIAUDIO_STREAM = None
                _CURRENT_MUSIC_FILE = None
                _CURRENT_MUSIC_TEMPFILE = None

    command = _find_terminal_player_command()
    if command is None:
        raise RuntimeError("Nenhum player de terminal foi encontrado. Instale ffplay (ffmpeg) ou mpv.")

    process = subprocess.Popen(
        [*command, str(file_path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
    )
    with _CURRENT_MUSIC_LOCK:
        _CURRENT_MUSIC_PROCESS = process
        _CURRENT_MUSIC_FILE = file_path
    return command[0]


def _find_terminal_player_command() -> list[str] | None:
    ffplay = shutil.which("ffplay")
    if ffplay:
        return [ffplay, "-nodisp", "-autoexit", "-loglevel", "quiet"]

    mpv = shutil.which("mpv")
    if mpv:
        return [mpv, "--no-video", "--really-quiet", "--force-window=no"]

    return None


def stop_music_playback() -> None:
    global _CURRENT_MUSIC_PROCESS, _CURRENT_MINIAUDIO_DEVICE, _CURRENT_MINIAUDIO_STREAM, _CURRENT_MUSIC_STREAM, _CURRENT_MUSIC_FILE, _CURRENT_MUSIC_TEMPFILE

    with _CURRENT_MUSIC_LOCK:
        process = _CURRENT_MUSIC_PROCESS
        _CURRENT_MUSIC_PROCESS = None
        device = _CURRENT_MINIAUDIO_DEVICE
        stream = _CURRENT_MINIAUDIO_STREAM
        music_stream = _CURRENT_MUSIC_STREAM
        file_path = _CURRENT_MUSIC_FILE
        temp_file = _CURRENT_MUSIC_TEMPFILE
        _CURRENT_MINIAUDIO_DEVICE = None
        _CURRENT_MINIAUDIO_STREAM = None
        _CURRENT_MUSIC_STREAM = None
        _CURRENT_MUSIC_FILE = None
        _CURRENT_MUSIC_TEMPFILE = None

    if process is None or process.poll() is not None:
        process = None

    if device is not None:
        try:
            device.stop()
            device.close()
        except Exception:
            pass

    if music_stream is not None:
        try:
            music_stream.stop()
            music_stream.close()
        except Exception:
            pass

    if process is not None:
        try:
            process.terminate()
        except Exception:
            pass

    cleanup_music_cache(file_path)

    if temp_file is not None:
        try:
            temp_file.unlink(missing_ok=True)
        except Exception:
            pass


def extract_after_keywords(text: str, keywords: Iterable[str]) -> str:
    lowered = text.lower()
    for keyword in keywords:
        position = lowered.find(keyword.lower())
        if position >= 0:
            extracted = text[position + len(keyword) :].strip(" :,-")
            if extracted:
                return extracted
    return ""