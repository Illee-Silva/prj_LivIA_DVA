from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
NOTES_FILE = DATA_DIR / "notas.json"
MUSIC_CACHE_DIR = DATA_DIR / "music_cache"
AGENDA_CANDIDATES = [BASE_DIR / "agenda.xlsx", DATA_DIR / "agenda.xlsx"]

# Edite aqui o nome do assistente e as palavras de ativação.
ASSISTANT_NAME = "livia"
WAKE_WORDS = ["livia"]

OPENING_PHRASES = ["Como posso ajudar?", "Ok, vamos lá!", "Certo, é só falar!"]
DONE_PHRASES = ["Ok!", "Feito!", "Concluído!", "Tudo certo!", "Terminado!"]
THANKS_PHRASES = ["Se precisar é só chamar!", "Qualquer coisa estou aqui!"]
FAREWELL_PHRASES = ["Até mais!", "Até breve!", "Até logo!", "Até a próxima"]

CAPABILITIES = (
    "Gravar e ler lembretes, ler a agenda do dia e a agenda inteira, fazer pesquisas no Google, "
    "falar as horas, falar a data, baixar e tocar música, ajustar o volume da música, e contar piada."
)

JOKES = [
    "Por que o computador foi ao médico? Porque pegou um vírus.",
    "O que o zero disse para o oito? Belo cinto.",
    "Por que o livro de matemática ficou triste? Porque tinha muitos problemas.",
    "Qual é o café mais perigoso do mundo? O ex-presso.",
]

SEARCH_KEYWORDS = ["pesquisar", "pesquise", "pesquisa", "google", "buscar", "procure", "me fala sobre", "me diga sobre"]
HELP_KEYWORDS = ["oque voce faz", "o que voce faz", "oque vc faz", "o que vc faz", "quais sao suas funcoes", "quais são suas funções", "o que sabe fazer"]
NOTE_KEYWORDS = ["anotar", "nota", "lembrete", "salvar lembrete", "registre", "salvar nota"]
READ_NOTE_KEYWORDS = ["ler lembretes", "mostrar lembretes", "ver lembretes", "listar lembretes", "quais lembretes", "meus lembretes"]
TIME_KEYWORDS = ["horas", "hora", "que horas", "horario", "horário", "me fala as horas", "me diga as horas", "me fala a hora", "me diga a hora"]
DATE_KEYWORDS = ["data", "dia", "dia de hoje", "hoje é que dia", "qual o dia", "que dia é hoje", "qual a data de hoje", "que dia estamos", "me diga o dia"]
AGENDA_KEYWORDS = ["agenda hoje", "eventos hoje", "compromissos hoje", "agenda do dia"]
AGENDA_FULL_KEYWORDS = ["agenda inteira", "agenda completa", "ler agenda inteira", "ler agenda completa", "mostrar agenda inteira", "mostrar agenda completa"]
AGENDA_ADD_KEYWORDS = ["adicionar na agenda", "adicionar agenda", "agendar", "novo compromisso", "novo evento", "salvar na agenda"]
LISTEN_MODE_KEYWORDS = ["modo escuta", "escuta continua", "escuta contínua", "ativar escuta", "ativar modo escuta"]
STOP_LISTEN_MODE_KEYWORDS = ["desativar escuta", "parar escuta", "modo escuta off", "desativar modo escuta"]
STOP_KEYWORDS = ["parar", "para", "pare", "stop", "interromper", "cancela", "cancelar", "para a musica", "para a música"]
VOLUME_KEYWORDS = ["volume", "volume da musica", "volume da música"]
MUSIC_KEYWORDS = ["tocar musica", "tocar música", "musica", "música", "toque musica", "toque música", "toca musica", "toca música", "baixar musica", "baixar música", "play musica", "play música"]
JOKE_KEYWORDS = ["piada", "contar piada", "uma piada"]
EXIT_KEYWORDS = ["sair", "encerrar", "fechar", "finalizar", "tchau", "adeus"]
THANKS_KEYWORDS = ["obrigado", "obrigada", "valeu", "agradecido", "agradecida"]