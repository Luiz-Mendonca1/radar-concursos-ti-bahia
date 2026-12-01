# Radar de concursos de TI

Monitora concursos públicos em Feira de Santana e municípios com sede a aproximadamente 50 km em linha reta. O sistema notifica pelo Telegram apenas oportunidades de TI com inscrições abertas e prazo futuro confirmado.

## Como funciona

- Consulta portais de concursos e valida município, cargo e prazo.
- Usa o Gemini quando há uma chave configurada; caso contrário, aplica o filtro local.
- Envia somente novos alertas e mantém o histórico em `data/radar.sqlite3`.

## GitHub Actions

Configure estes segredos no repositório, em **Settings > Secrets and variables > Actions**:

- `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID` para enviar alertas.
- `API_KEYS`, `GEMINI_API_KEYS` ou `GEMINI_API_KEY` para habilitar a análise com Gemini (opcional).

O workflow executa diariamente às 07:00, horário da Bahia, e também pode ser iniciado manualmente pela aba **Actions**.

## Execução local

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Preencha as variáveis no `.env` e execute:

```powershell
python -u main.py
```

Preserve `data/radar.sqlite3` entre execuções para evitar repetir alertas. Não compartilhe nem envie o arquivo `.env` ao Git.

## Testes

```powershell
python -m unittest tests.test_monitor -v
```
