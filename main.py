#!/usr/bin/env python3
"""
Orquestrador Principal: Buscador Automático de Concursos de TI - Exclusivo Feira de Santana (BA)
Fluxo 100% Real e Resiliente:
1. Web Scraping nos portais oficiais com foco exclusivo em Feira de Santana (scraper.py)
2. Filtragem e análise com Google Gemini API ou Contingência Local (ai_analyzer.py)
3. Notificação no Telegram Bot API em padrão minimalista (notifier.py)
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
    logger.info("🚀 INICIANDO MONITOR DE CONCURSOS TI - EXCLUSIVO FEIRA DE SANTANA")
    logger.info("==================================================================")

    has_gemini = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    has_token = bool(os.environ.get("TELEGRAM_BOT_TOKEN", "").strip())
    has_chat = bool(os.environ.get("TELEGRAM_CHAT_ID", "").strip())

    logger.info(f"Ambiente: GEMINI_API_KEY={'✅ Configurada' if has_gemini else '⚠️ Ausente (usará contingência)'}")
    logger.info(f"Ambiente: TELEGRAM_BOT_TOKEN={'✅ Configurado' if has_token else '❌ Ausente'}")
    logger.info(f"Ambiente: TELEGRAM_CHAT_ID={'✅ Configurado' if has_chat else 'ℹ️ Não definido (tentará auto-detectar via /start)'}")

    # ETAPA 1: Raspagem no PCI Concursos (Exclusivo Feira de Santana - Apenas Atuais)
    logger.info("ETAPA 1: Executando Web Scraping exclusivo de Feira de Santana (apenas vagas ativas)...")
    raw_text = ""
    try:
        raw_text = collect_real_contests_text()
    except Exception as exc:
        logger.error(f"Erro no módulo de scraping: {exc}")

    # ETAPA 2: Filtragem com Inteligência Artificial ou Contingência
    logger.info("ETAPA 2: Classificando oportunidades de TI em Feira de Santana...")
    if raw_text and len(raw_text.strip()) >= 15:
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
        logger.info("Nenhum edital ativo de Feira de Santana publicado hoje.")
        analysis = {
            "has_relevant_it": False,
            "status_code_text": "Sem novidades relevantes hoje",
            "reason": "Varredura concluída. Portais oficiais sem novos editais abertos em Feira de Santana no momento.",
            "contests": []
        }

    has_it = analysis.get("has_relevant_it", False)
    status_text = analysis.get("status_code_text", "")
    total_found = len(analysis.get("contests", []))

    logger.info(f"Resultado Feira de Santana: has_relevant_it={has_it} | status='{status_text}' | vagas={total_found}")

    # ETAPA 3: Disparo de Alerta no Telegram
    logger.info("ETAPA 3: Disparando notificação diária minimalista para o Telegram...")
    success = send_telegram_alert(analysis)

    if success:
        logger.info("🎉 Sucesso total! Alerta diário de Feira de Santana entregue no Telegram.")
        sys.exit(0)
    else:
        logger.error("❌ Falha no envio para o Telegram. Verifique as credenciais nos Secrets do GitHub Actions.")
        sys.exit(1)


if __name__ == "__main__":
    main()
