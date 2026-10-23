#!/usr/bin/env python3
"""
Orquestrador Principal: Buscador Automático de Concursos de TI (Bahia & Feira de Santana)
Fluxo 100% Real e Gratuito:
1. Web Scraping real no PCI Concursos Bahia (scraper.py)
2. Filtragem e análise com Google Gemini API (ai_analyzer.py)
3. Notificação real via Telegram Bot API (notifier.py)
   - Se houver vagas relevantes: envia lista detalhada com destaque para Feira de Santana e salários.
   - Se não houver nada relevante hoje: envia mensagem explícita informando 'Sem novidades relevantes hoje'.
"""

import sys
import logging
from dotenv import load_dotenv

# Carrega variáveis do arquivo .env ou variáveis injetadas pelo GitHub Actions
load_dotenv()

# Importa módulos locais
from scraper import collect_real_contests_text
from ai_analyzer import analyze_contests_text
from notifier import send_telegram_alert

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("ConcursosTIBot")


def main():
    logger.info("================================================================")
    logger.info("INICIANDO MONITOR AUTOMÁTICO DE CONCURSOS DE TI - BAHIA & FEIRA")
    logger.info("================================================================")

    # ETAPA 1: Raspagem no PCI Concursos
    logger.info("ETAPA 1: Executando Web Scraping nos portais oficiais da Bahia...")
    raw_text = collect_real_contests_text()

    if not raw_text or len(raw_text.strip()) < 30:
        logger.warning("Nenhum dado pôde ser capturado hoje nas páginas monitoradas. Encerrando.")
        sys.exit(0)

    # ETAPA 2: Filtragem com a Inteligência Artificial do Gemini
    logger.info("ETAPA 2: Enviando dados capturados para análise no Gemini...")
    try:
        analysis = analyze_contests_text(raw_text)
    except Exception as exc:
        logger.error(f"Falha durante a análise de IA: {exc}")
        sys.exit(1)

    has_it = analysis.get("has_relevant_it", False)
    status_text = analysis.get("status_code_text", "")
    total_found = len(analysis.get("contests", []))

    logger.info(f"Resultado da IA: has_relevant_it={has_it} | status='{status_text}' | vagas={total_found}")

    # ETAPA 3: Disparo de Alerta no Telegram
    logger.info("ETAPA 3: Disparando notificação diária para o Telegram...")
    success = send_telegram_alert(analysis)
    if success:
        logger.info("Processo finalizado com êxito! Notificação entregue no Telegram.")
    else:
        logger.warning("Aviso: Notificação no Telegram não pôde ser enviada. Verifique TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID.")


if __name__ == "__main__":
    main()
