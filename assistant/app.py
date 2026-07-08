from __future__ import annotations

import random
import re
import unicodedata
import time as time_module
from datetime import date, datetime, time, timedelta
from urllib.parse import quote_plus

from .agenda import add_event, ensure_agenda_file, find_agenda_file, load_all_events, load_todays_events
from .audio import VoiceIO, stop_current_speech
from .config import (
    AGENDA_KEYWORDS,
    AGENDA_ADD_KEYWORDS,
    AGENDA_FULL_KEYWORDS,
    CAPABILITIES,
    DATE_KEYWORDS,
    DONE_PHRASES,
    HELP_KEYWORDS,
    EXIT_KEYWORDS,
    FAREWELL_PHRASES,
    JOKE_KEYWORDS,
    JOKES,
    LISTEN_MODE_KEYWORDS,
    MUSIC_KEYWORDS,
    NOTE_KEYWORDS,
    READ_NOTE_KEYWORDS,
    OPENING_PHRASES,
    SEARCH_KEYWORDS,
    STOP_LISTEN_MODE_KEYWORDS,
    STOP_KEYWORDS,
    VOLUME_KEYWORDS,
    THANKS_KEYWORDS,
    THANKS_PHRASES,
    TIME_KEYWORDS,
    WAKE_WORDS,
)
from .storage import extract_after_keywords, load_notes, open_music, save_note, set_music_volume


def _normalize(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    stripped = "".join(char for char in normalized if not unicodedata.combining(char))
    return " ".join(stripped.lower().split())


def _pick(values: list[str]) -> str:
    return random.choice(values)


class VirtualAssistant:
    def __init__(self) -> None:
        self.voice = VoiceIO(language="pt-BR")
        self.continuous_listen = True

    def run(self) -> None:
        ensure_agenda_file()
        print(f"Assistente pronto. Diga {WAKE_WORDS[0]} antes do comando.")
        self.voice.speak(_pick(OPENING_PHRASES))

        while True:
            result = self.voice.listen()
            transcript = result.text.strip()
            if not transcript:
                continue

            print(f"Ouvido: {transcript}")
            if self.continuous_listen:
                transcript = self._extract_wake_command(transcript)
                if transcript is None:
                    continue
                print(f"Comando após ativação: {transcript}")

            if self._handle_stop(transcript):
                continue
            if self._handle_exit(transcript):
                self.voice.speak(_pick(FAREWELL_PHRASES))
                break

            if self._handle_thanks(transcript):
                self.voice.speak(_pick(THANKS_PHRASES))
                continue

            handled = self._handle_intent(transcript, result)
            if not handled:
                self.voice.speak("Não entendi. Pode falar de outra forma?")

    def _handle_exit(self, text: str) -> bool:
        normalized = _normalize(text)
        return any(keyword in normalized for keyword in EXIT_KEYWORDS)

    def _handle_thanks(self, text: str) -> bool:
        normalized = _normalize(text)
        return any(keyword in normalized for keyword in THANKS_KEYWORDS)

    def _handle_intent(self, text: str, result) -> bool:
        normalized = _normalize(text)

        if self._handle_listen_mode(normalized):
            return True
        if self._handle_help(normalized):
            return True
        if self._handle_full_agenda(normalized):
            return True
        if self._handle_agenda(normalized):
            return True
        if self._handle_add_agenda(text, normalized):
            return True
        if self._handle_time(normalized):
            return True
        if self._handle_date(normalized):
            return True
        if self._handle_joke(normalized):
            return True
        if self._handle_music_volume(text, normalized):
            return True
        if self._handle_music(text, normalized):
            return True
        if self._handle_search(text, normalized):
            return True
        if self._handle_read_notes(normalized):
            return True
        if self._handle_note(text, normalized):
            return True

        return False

    def _handle_stop(self, text: str) -> bool:
        normalized = _normalize(text)
        if not any(keyword in normalized for keyword in STOP_KEYWORDS):
            return False

        stop_current_speech(stop_music=True)
        self.voice.speak("Interrompido.")
        return True

    def _extract_wake_command(self, transcript: str) -> str | None:
        normalized = _normalize(transcript)
        if not any(keyword in normalized for keyword in WAKE_WORDS):
            print("Modo escuta: aguardando palavra de ativação.")
            return None

        remaining = transcript
        for wake_word in WAKE_WORDS:
            index = _normalize(remaining).find(wake_word)
            if index >= 0:
                remaining = remaining[index + len(wake_word):].strip(" ,:.-")
                break
        return remaining or ""

    def _handle_listen_mode(self, normalized: str) -> bool:
        if any(keyword in normalized for keyword in LISTEN_MODE_KEYWORDS):
            self.continuous_listen = True
            self.voice.speak(f"Modo de escuta contínua ativado. Use a palavra {WAKE_WORDS[0]} antes do comando.")
            return True

        if any(keyword in normalized for keyword in STOP_LISTEN_MODE_KEYWORDS):
            self.continuous_listen = False
            self.voice.speak("Modo de escuta contínua desativado.")
            return True

        return False

    def _handle_help(self, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in HELP_KEYWORDS):
            return False

        self.voice.speak(
            "Eu posso dizer as horas, dizer o dia e a data, informar a agenda de hoje e a agenda inteira, salvar e ler lembretes, "
            "adicionar itens na agenda, pesquisar e responder no Google, baixar e tocar música, ajustar o volume da música, contar piada e parar o que estiver fazendo."
        )
        return True

    def _handle_full_agenda(self, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in AGENDA_FULL_KEYWORDS):
            return False

        agenda_file = find_agenda_file()
        if agenda_file is None:
            self.voice.speak("Não encontrei a agenda.xlsx. Coloque o arquivo na raiz do projeto ou em data/.")
            return True

        events = load_all_events()
        if not events:
            self.voice.speak("Sua agenda está vazia.")
            return True

        self.voice.speak_blocking("Agenda inteira:")
        current_date = None
        for event in events:
            if current_date != event.event_date:
                current_date = event.event_date
                self.voice.speak_blocking(f"Data {current_date.strftime('%d/%m/%Y')}.")
                time_module.sleep(0.15)

            responsible = event.responsible or "não informado"
            self.voice.speak_blocking(
                f"Hora {event.event_time.strftime('%H:%M')}. {event.description}. Responsável: {responsible}."
            )
            time_module.sleep(0.15)
        return True

    def _handle_agenda(self, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in AGENDA_KEYWORDS):
            return False

        agenda_file = find_agenda_file()
        if agenda_file is None:
            self.voice.speak("Não encontrei a agenda.xlsx. Coloque o arquivo na raiz do projeto ou em data/.")
            return True

        events = load_todays_events(datetime.now())
        if not events:
            self.voice.speak("Sua agenda está livre para hoje.")
            return True

        self.voice.speak_blocking("Agenda de hoje:")
        for event in events:
            responsible = event.responsible or "não informado"
            self.voice.speak_blocking(
                f"Evento: {event.description}. Responsável: {responsible}. Horário: {event.event_time.strftime('%H:%M')}."
            )
            time_module.sleep(0.15)
        return True

    def _handle_add_agenda(self, raw_text: str, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in AGENDA_ADD_KEYWORDS):
            return False

        description = extract_after_keywords(raw_text, AGENDA_ADD_KEYWORDS)
        if not description:
            self.voice.speak("Certo, me informe o compromisso que você quer salvar.")
            description = self._prompt_for_text("Me diga a descrição do compromisso.")
        if not description:
            self.voice.speak("Não recebi a descrição.")
            return True

        event_date = self._parse_date_input(description)
        if event_date is None:
            self.voice.speak("Agora me diga a data.")
            date_text = self._prompt_for_text("Informe a data no formato dia mês e ano.")
            event_date = self._parse_date_input(date_text)
        if event_date is None:
            self.voice.speak("Não consegui entender a data.")
            return True

        event_time = self._parse_time_input(description)
        if event_time is None:
            self.voice.speak("Agora me diga o horário.")
            time_text = self._prompt_for_text("Informe o horário no formato hora e minuto.")
            event_time = self._parse_time_input(time_text)
        if event_time is None:
            self.voice.speak("Não consegui entender o horário.")
            return True

        self.voice.speak("Se quiser, me diga o responsável. Se não, diga não.")
        responsible = self._prompt_for_text("Informe o responsável ou diga não.")
        if _normalize(responsible) in {"nao", "não", "n"}:
            responsible = ""

        description = self._clean_agenda_description(description)
        if not description:
            description = self._prompt_for_text("Agora me diga a descrição do compromisso.")
        if not description:
            self.voice.speak("Não recebi a descrição final do compromisso.")
            return True

        add_event(description=description, event_date=event_date, event_time=event_time, responsible=responsible)
        self.voice.speak(f"Evento adicionado na agenda: {description}.")
        self.voice.speak(_pick(DONE_PHRASES))
        return True

    def _handle_time(self, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in TIME_KEYWORDS):
            return False

        now = datetime.now().strftime("%H:%M")
        self.voice.speak(f"Agora são {now}.")
        return True

    def _handle_date(self, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in DATE_KEYWORDS):
            return False

        now = datetime.now()
        weekdays = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
        weekday = weekdays[now.weekday()]
        date_text = now.strftime("%d/%m/%Y")
        self.voice.speak(f"Hoje é {weekday}, {date_text}.")
        return True

    def _handle_joke(self, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in JOKE_KEYWORDS):
            return False

        self.voice.speak(random.choice(JOKES))
        return True

    def _handle_music(self, raw_text: str, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in MUSIC_KEYWORDS):
            return False

        query = extract_after_keywords(raw_text, MUSIC_KEYWORDS)
        self.voice.speak("Certo, tocando musica.")
        print(f"Assistente: {open_music(query)}")
        return True

    def _handle_music_volume(self, raw_text: str, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in VOLUME_KEYWORDS):
            return False

        match = re.search(r"\bvolume\b(?:\s+da\s+m[úu]sica)?\s*(\d{1,3})\s*%?", normalized)
        if not match:
            match = re.search(r"(\d{1,3})\s*%", normalized)
        if not match:
            self.voice.speak("Me diga o volume em porcentagem.")
            return True

        volume_percent = max(0, min(int(match.group(1)), 100))
        set_music_volume(volume_percent)
        self.voice.speak(f"Volume em {volume_percent}%.")
        return True

    def _handle_search(self, raw_text: str, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in SEARCH_KEYWORDS):
            return False

        query = extract_after_keywords(raw_text, SEARCH_KEYWORDS)
        if not query:
            self.voice.speak("Certo, me diga o que você quer pesquisar.")
            query = self._prompt_for_text("Informe o termo de pesquisa.")

        if not query:
            self.voice.speak("Não recebi o termo de pesquisa.")
            return True

        self.voice.speak(f"Pesquisando no Google por {query}.")
        answer = self._search_and_answer(query)
        self.voice.speak(answer)
        return True

    def _handle_note(self, raw_text: str, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in NOTE_KEYWORDS):
            return False

        content = extract_after_keywords(raw_text, NOTE_KEYWORDS)
        if not content:
            self.voice.speak("O que você quer que eu anote?")
            follow_up = self.voice.listen()
            content = follow_up.text.strip()

        if not content:
            self.voice.speak("Não recebi o conteúdo da anotação.")
            return True

        note = save_note(content, kind="lembrete")
        self.voice.speak(f"Lembrete salvo: {note.content}")
        self.voice.speak(_pick(DONE_PHRASES))
        return True

    def _handle_read_notes(self, normalized: str) -> bool:
        if not any(keyword in normalized for keyword in READ_NOTE_KEYWORDS):
            return False

        notes = [note for note in load_notes() if note.kind.lower() == "lembrete"]
        if not notes:
            self.voice.speak("Você não tem lembretes salvos.")
            return True

        self.voice.speak_blocking("Seus lembretes são:")
        for note in notes[-10:]:
            self.voice.speak_blocking(f"Lembrete: {note.content}.")
            time_module.sleep(0.15)
        return True

    def _prompt_for_text(self, prompt: str) -> str:
        print(f"Assistente: {prompt}")
        for _ in range(3):
            answer = self.voice.listen().text.strip()
            if answer:
                print(f"Ouvido: {answer}")
                return answer
        return ""

    def _search_and_answer(self, query: str) -> str:
        try:
            from urllib.request import Request, urlopen
        except Exception:
            return "Não consegui acessar a busca agora."

        try:
            request = Request(
                f"https://www.google.com/search?q={quote_plus(query)}",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urlopen(request, timeout=10) as response:
                html = response.read().decode("utf-8", errors="ignore")

            snippets: list[str] = []
            markers = ['<div class="VwiC3b"', '<div class="BNeawe s3v9rd AP7Wnd">']
            for marker in markers:
                position = html.find(marker)
                while position >= 0 and len(snippets) < 2:
                    start = html.find('>', position)
                    end = html.find('</div>', start)
                    if start < 0 or end < 0:
                        break
                    snippet = html[start + 1:end]
                    snippet = snippet.replace("<span>", "").replace("</span>", "")
                    snippet = " ".join(snippet.split())
                    if snippet and snippet not in snippets:
                        snippets.append(snippet)
                    position = html.find(marker, end)

            if snippets:
                return snippets[0]
            return "Encontrei a pesquisa, mas não consegui extrair uma resposta clara."
        except Exception:
            return "Não consegui buscar uma resposta no momento."

    def _parse_date_input(self, text: str) -> date | None:
        normalized = _normalize(text)
        if not normalized:
            return None

        if "depois de amanha" in normalized:
            return date.today() + timedelta(days=2)
        if "amanha" in normalized:
            return date.today() + timedelta(days=1)
        if "hoje" in normalized:
            return date.today()

        raw = text.strip()
        for pattern in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%Y-%m-%d"):
            try:
                return datetime.strptime(raw, pattern).date()
            except ValueError:
                continue

        match = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", raw)
        if match:
            day, month, year = match.groups()
            year_value = int(year)
            if year_value < 100:
                year_value += 2000
            try:
                return date(year_value, int(month), int(day))
            except ValueError:
                return None

        return None

    def _parse_time_input(self, text: str) -> time | None:
        normalized = _normalize(text)
        if not normalized:
            return None

        match = re.search(r"\b(?:as|a)\s*(\d{1,2})(?::(\d{2}))?\b", normalized)
        if not match:
            match = re.search(r"\b(?:as|a)\s*(\d{1,2})h(\d{2})?\b", normalized)
        if not match:
            match = re.search(r"\b(\d{1,2}):(\d{2})\b", normalized)
        if not match:
            match = re.search(r"\b(\d{1,2})h(\d{2})?\b", normalized)
        if not match:
            return None

        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        if hour > 23 or minute > 59:
            return None
        return time(hour=hour, minute=minute)

    def _clean_agenda_description(self, text: str) -> str:
        cleaned = re.sub(r"\bdepois de amanh[ãa]\b", " ", text, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bamanh[ãa]\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bhoje\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", " ", cleaned)
        cleaned = re.sub(r"\b(?:as|às)?\s*\d{1,2}(?::\d{2})?\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b(?:as|às)?\s*\d{1,2}h\d{0,2}\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = " ".join(cleaned.split())
        return cleaned