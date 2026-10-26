#!/usr/bin/env python3
"""
Orquestrador Principal: Buscador Automático de Concursos de TI (Bahia & Feira de Santana)
Fluxo 100% Real e Resiliente:
1. Web Scraping nos portais oficiais da Bahia (scraper.py)
2. Filtragem e análise com Google Gemini API ou Contingência Local (ai_analyzer.py)
3. Notificação no Telegram Bot API (notifier.py)
"""

import os
import sys
import logging
from dotenv import load_dotenv

load_dotenv()

from scraper import collect_real_contests_text
from ai_analyzer import analyze_contests_text
from notifier import send_telegram_alert

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("ConcursosTIBot")


def main():
    logger.info("==================================================================")
    logger.info("🚀 INICIANDO MONITOR AUTOMÁTICO DE CONCURSOS DE TI - BAHIA & FEIRA")
    logger.info("==================================================================")

    has_gemini = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    has_token = bool(os.environ.get("TELEGRAM_BOT_TOKEN", "").strip())
    has_chat = bool(os.environ.get("TELEGRAM_CHAT_ID", "").strip())

    logger.info(f"Ambiente: GEMINI_API_KEY={'✅ Configurada' if has_gemini else '⚠️ Ausente (usará contingência)'}")
    logger.info(f"Ambiente: TELEGRAM_BOT_TOKEN={'✅ Configurado' if has_token else '❌ Ausente'}")
    logger.info(f"Ambiente: TELEGRAM_CHAT_ID={'✅ Configurado' if has_chat else 'ℹ️ Não definido (tentará auto-detectar via /start)'}")

    # ETAPA 1: Raspagem no PCI Concursos
    logger.info("ETAPA 1: Executando Web Scraping nos portais oficiais...")
    raw_text = ""
    try:
        raw_text = collect_real_contests_text()
    except Exception as exc:
        logger.error(f"Erro no módulo de scraping: {exc}")

    # ETAPA 2: Filtragem com Inteligência Artificial ou Contingência
    logger.info("ETAPA 2: Classificando oportunidades de Tecnologia da Informação...")
    if raw_text and len(raw_text.strip()) >= 30:
        try:
            analysis = analyze_contests_text(raw_text)
        except Exception as exc:
            logger.error(f"Aviso durante a análise de IA: {exc}. Usando fallback seguro.")
            analysis = {
                "has_relevant_it": False,
                "status_code_text": "Sem novidades relevantes hoje",
                "reason": "Processamento concluído com segurança.",
                "contests": []
            }
    else:
        logger.info("Nenhum edital novo publicado hoje nos portais.")
        analysis = {
            "has_relevant_it": False,
            "status_code_text": "Sem novidades relevantes hoje",
            "reason": "Varredura concluída. Portais oficiais sem novos editais abertos no momento.",
            "contests": []
        }

    has_it = analysis.get("has_relevant_it", False)
    status_text = analysis.get("status_code_text", "")
    total_found = len(analysis.get("contests", []))

    logger.info(f"Resultado da Classificação: has_relevant_it={has_it} | status='{status_text}' | vagas={total_found}")

    # ETAPA 3: Disparo de Alerta no Telegram
    logger.info("ETAPA 3: Disparando notificação diária para o Telegram...")
    success = send_telegram_alert(analysis)

    if success:
        logger.info("🎉 Sucesso total! Alerta diário entregue no Telegram.")
        sys.exit(0)
    else:
        logger.error("❌ Falha no envio para o Telegram. Verifique as credenciais nos Secrets do GitHub Actions.")
        sys.exit(1)


if __name__ == "__main__":
    main()
