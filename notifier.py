"""
Módulo de Notificação para Telegram Bot API.
Dispara alertas para o chat pessoal, grupo ou canal público do Telegram.
"""

import os
import re
import logging
import requests
from datetime import datetime
from typing import Dict, Any, List

logger = logging.getLogger("NotifierTelegram")


def build_telegram_html(analysis: Dict[str, Any]) -> str:
    has_it = analysis.get("has_relevant_it", False)
    status_text = analysis.get("status_code_text", "")
    contests: List[Dict[str, Any]] = analysis.get("contests", [])

    data_hoje = datetime.now().strftime("%d/%m/%Y")

    if not has_it or len(contests) == 0 or status_text == "Sem novidades relevantes hoje":
        lines = [
            "🔍 <b>RADAR DE CONCURSOS TI — BAHIA & FEIRA DE SANTANA</b>",
            f"📅 <b>Atualização:</b> {data_hoje}\n",
            "ℹ️ <b>Status:</b> <b>Sem novidades relevantes hoje.</b>\n",
            "<i>A varredura automática nos editais de Feira de Santana e Bahia foi concluída com sucesso. "
            "Nenhum edital ativo com vagas diretas de TI ou menção a 'Vários Cargos' em grandes órgãos com indício "
            "de tecnologia foi encontrado no dia de hoje.</i>\n",
            "🔔 <i>Seguimos monitorando os portais oficiais diariamente. Você será avisado assim que surgir qualquer certame relevante!</i>"
        ]
        return "\n".join(lines)

    fsa_items = [c for c in contests if c.get("is_feira_de_santana")]
    other_items = [c for c in contests if not c.get("is_feira_de_santana")]

    lines = [
        "🚨 <b>RADAR DE CONCURSOS TI — BAHIA & FEIRA DE SANTANA</b> 🚨",
        f"📅 <b>Atualização:</b> {data_hoje}",
        f"🎯 Oportunidades identificadas: <b>{len(contests)}</b>",
        f"📍 Feira de Santana: <b>{len(fsa_items)}</b> | 🏛️ Bahia (Demais Municípios): <b>{len(other_items)}</b>\n",
    ]

    if fsa_items:
        lines.append("📍 <b>=== [1] FEIRA DE SANTANA (FOCO LOCAL) ===</b>")
        for idx, item in enumerate(fsa_items, 1):
            salario = item.get("salario") or "Consultar Edital"
            prazo = item.get("data_limite") or "Consultar Edital"
            lines.append(
                f"🌟 <b>{idx}. {item.get('orgao')}</b>\n"
                f"   💼 <b>Cargo:</b> {item.get('cargo')}\n"
                f"   💰 <b>Salário:</b> <code>{salario}</code>\n"
                f"   📅 <b>Inscrições:</b> {prazo}\n"
                f"   📍 <b>Local:</b> {item.get('localidade')}\n"
                f"   🔗 <a href='{item.get('link_oficial')}'>Acessar Edital Oficial</a>\n"
            )

    if other_items:
        lines.append("🏛️ <b>=== [2] BAHIA (DEMAIS MUNICÍPIOS) ===</b>")
        for idx, item in enumerate(other_items, 1):
            salario = item.get("salario") or "Consultar Edital"
            prazo = item.get("data_limite") or "Consultar Edital"
            lines.append(
                f"📌 <b>{idx}. {item.get('orgao')}</b>\n"
                f"   💼 <b>Cargo:</b> {item.get('cargo')}\n"
                f"   💰 <b>Salário:</b> <code>{salario}</code>\n"
                f"   📅 <b>Inscrições:</b> {prazo}\n"
                f"   📍 <b>Local:</b> {item.get('localidade')}\n"
                f"   🔗 <a href='{item.get('link_oficial')}'>Ver Edital Oficial</a>\n"
            )

    lines.append("🤖 <i>Monitoramento comunitário automatizado com GitHub Actions & Google Gemini</i>")
    return "\n".join(lines)


def send_telegram_alert(analysis: Dict[str, Any]) -> bool:
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")

    if not bot_token:
        logger.warning("TELEGRAM_BOT_TOKEN não configurado.")
        return False

    if not chat_id:
        logger.warning("TELEGRAM_CHAT_ID não configurado.")
        return False

    message_text = build_telegram_html(analysis)
    endpoint = f"https://api.telegram.org/bot{bot_token}/sendMessage"

    MAX_CHUNK_LEN = 3800
    if len(message_text) <= MAX_CHUNK_LEN:
        parts = [message_text]
    else:
        parts = []
        paragraphs = message_text.split("\n\n")
        cur_part = ""
        for p in paragraphs:
            if len(cur_part) + len(p) + 2 <= MAX_CHUNK_LEN:
                cur_part = f"{cur_part}\n\n{p}" if cur_part else p
            else:
                if cur_part:
                    parts.append(cur_part)
                cur_part = p
        if cur_part:
            parts.append(cur_part)

    all_ok = True
    for idx, part in enumerate(parts):
        payload = {
            "chat_id": chat_id,
            "text": part,
            "parse_mode": "HTML",
            "disable_web_page_preview": False,
        }

        try:
            logger.info(f"Disparando mensagem para o Telegram (Parte {idx + 1}/{len(parts)})...")
            response = requests.post(endpoint, json=payload, timeout=20)
            data = response.json()

            if response.status_code == 200 and data.get("ok"):
                logger.info(f"Parte {idx + 1} entregue com sucesso!")
            else:
                err_desc = (data.get("description") or "").lower()
                if "parse" in err_desc or "tag" in err_desc or "entity" in err_desc:
                    clean_text = re.sub(r"<[^>]+>", "", part)
                    plain_payload = {
                        "chat_id": chat_id,
                        "text": clean_text,
                        "disable_web_page_preview": False,
                    }
                    plain_res = requests.post(endpoint, json=plain_payload, timeout=20)
                    if plain_res.status_code == 200 and plain_res.json().get("ok"):
                        logger.info(f"Parte {idx + 1} entregue em texto simples!")
                        continue

                logger.error(f"Erro retornado pela API do Telegram: {data}")
                all_ok = False

        except requests.RequestException as exc:
            logger.error(f"Erro de conexão com o Telegram: {exc}")
            all_ok = False

    return all_ok
