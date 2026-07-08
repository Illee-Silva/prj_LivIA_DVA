# Assistente Virtual em Python

Assistente de terminal em portugues do Brasil com entrada por voz, resposta falada, leitura sequencial de lembretes, leitura da agenda do dia e da agenda inteira, busca no Google, piadas, musica baixada sob demanda e controle de volume por comando.

## Descricao do projeto

Este projeto implementa um assistente virtual para uso local no terminal. Ele reconhece comandos em portugues do Brasil, responde com voz e tambem mostra no terminal o que foi ouvido e o que foi respondido. O foco e produtividade simples: consultar horario, data, agenda, lembretes, fazer buscas, tocar musica e executar acoes rapidas sem abrir navegador para cada tarefa.

O assistente ja inicia em modo de escuta continua. A palavra de ativacao e configuravel em [assistant/config.py](assistant/config.py).

## Funcionalidades da aplicacao

- Ouvir comandos por microfone e cair automaticamente para texto se a captura de voz nao estiver disponivel.
- Responder com fala e exibir as falas no terminal.
- Informar horas e data.
- Ler a agenda do dia a partir de `agenda.xlsx`.
- Ler a agenda inteira, evento por evento, com leitura sequencial.
- Adicionar compromissos na agenda.
- Salvar e ler lembretes locais.
- Ler lembretes um por vez, sem sobreposicao de fala.
- Pesquisar no Google e retornar um resumo extraido da pagina.
- Tocar musica baixada sob demanda e reproduzida localmente.
- Ajustar o volume da musica por porcentagem, por exemplo: `livia volume 20%`.
- Contar piadas.
- Parar a fala ou a musica em execucao.
- Ativar ou desativar o modo de escuta continua.

## Como executar

1. Instale as dependencias:

```bash
pip install -r requirements.txt
```

2. Coloque a planilha `agenda.xlsx` na raiz do projeto ou em `data/agenda.xlsx`.

3. Execute:

```bash
python main.py
```

## Formato esperado da agenda

O arquivo deve ter colunas equivalentes a:

- `Data`
- `Hora`
- `Descricao`
- `Responsavel`

O sistema tenta reconhecer variacoes proximas desses nomes.

## Comandos disponiveis

Use os comandos abaixo em portugues do Brasil. Em modo continuo, diga a palavra de ativacao antes do comando.

- Apresentacao: `o que voce faz?`, `quais sao suas funcoes?`
- Hora: `que horas sao?`, `me diga a hora`, `me fala as horas`
- Data: `que dia e hoje?`, `qual a data de hoje?`, `me diga o dia`
- Agenda do dia: `agenda hoje`, `eventos hoje`, `compromissos hoje`
- Agenda inteira: `agenda inteira`, `agenda completa`, `ler agenda inteira`
- Adicionar item na agenda: `adicionar na agenda reuniao com Joao hoje as 15:00`, `agendar consulta amanha as 09:30`
- Anotar lembrete: `anotar comprar leite`, `salvar lembrete pagar conta`
- Ler lembretes: `ler lembretes`, `mostrar lembretes`, `quais lembretes`
- Pesquisa no Google: `pesquisar clima em Sao Paulo`, `procure receita de bolo`, `me fala sobre Python`
- Musica: `tocar musica calma`, `toque musica legiao urbana`, `baixar musica lo-fi`
- Volume da musica: `volume 20%`, `volume 50%`
- Piada: `contar piada`, `me conta uma piada`
- Modo escuta continua: `modo escuta`, `desativar escuta`
- Parar: `parar`, `interromper`, `stop`
- Sair: `sair`, `encerrar`, `tchau`

## Exemplos de uso

```text
livia que dia e hoje?
livia agenda hoje
livia agenda inteira
livia adicionar na agenda reuniao com equipe hoje as 14:30
livia salvar lembrete pagar conta de luz
livia ler lembretes
livia tocar musica lo-fi
livia volume 20%
livia contar piada
livia o que voce faz?
livia me fala as horas
```

## Tecnologias utilizadas

- Python 3.14
- numpy
- openpyxl
- edge-tts
- pyttsx3
- sounddevice
- SpeechRecognition
- yt-dlp
- miniaudio
- imageio-ffmpeg

## Referencias

- [assistant/config.py](assistant/config.py)
- [assistant/app.py](assistant/app.py)
- [assistant/audio.py](assistant/audio.py)
- [assistant/agenda.py](assistant/agenda.py)
- [assistant/storage.py](assistant/storage.py)
- [requirements.txt](requirements.txt)
- Documentacao oficial das bibliotecas listadas acima.

## Observacoes

- A musica e baixada sob demanda com `yt-dlp` para `data/music_cache/`.
- Quando necessario, o audio e convertido com `imageio-ffmpeg` antes da reproducao.
- A reproducao local usa `sounddevice` e cai para `miniaudio` quando necessario.
- Se a captura de voz falhar, o assistente usa entrada por texto no terminal.
- Se a fala por voz falhar, ele continua respondendo no terminal.