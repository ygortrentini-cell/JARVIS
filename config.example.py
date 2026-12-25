# Modelo de configuração. Copie para config.py e ajuste as opções do seu PC.
NOME_ASSISTENTE = "Jarvis"
NOME_USUARIO = "Usuário"
MODELO_IA = "qwen3.5:4b"
IDIOMA = "pt"

# None seleciona o microfone padrão do Windows.
AUDIO_DEVICE = None
# Opcional: nome parcial do microfone para preferi-lo mesmo se os índices mudarem.
AUDIO_DEVICE_NOME = None
MODELO_WHISPER = "small"
# Usa o Whisper base para transcrever com menos demora; small é alternativa.
MODO_VOZ_RAPIDA = True
TEMPO_GRAVACAO = 12
LIMIAR_VOZ = 0.0035
PAUSA_FINAL = 0.7
TEMPO_ESPERA_FALA = 3.0
DURACAO_MAXIMA_FALA = 12.0
PRE_AUDIO_MS = 240
# Duas palmas: reduza o pico se o microfone tiver dificuldade para detectar o gesto;
# aumente-o se ruídos do ambiente acionarem o gesto sem querer.
LIMIAR_PALMA_PICO = 0.035
LIMIAR_PALMA_CREST = 2.4
INTERVALO_PALMAS = 1.5

VELOCIDADE_VOZ = 1.03
TONALIDADE_VOZ = 0.92
MAX_HISTORICO = 10

# Verifica Releases oficiais, mas não prepara nem instala código sem você ativar.
# Use True somente quando quiser permitir que o JARVIS prepare uma atualização.
MODO_MELHORIA_COMPLETA = False
