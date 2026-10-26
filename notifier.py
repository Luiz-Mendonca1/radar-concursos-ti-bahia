"""
Módulo de Notificação para Telegram Bot API.
Dispara alertas para chat pessoal, grupo ou canal público (@canal) do Telegram.
"""

import os
import re
import logging
import requests
from datetime import datetime
from typing import Dict, Any, List

logger = logging.getLogger("NotifierTelegram")


def sanitize_telegram_params(bot_token: str, chat_id: str) -> tuple[str, str]:
    token = (bot_token or "").strip().strip('"').strip("'")
    target_chat = (chat_id or "").strip().strip('"').strip("'")

    if "t.me/" in target_chat:
        parts = target_chat.split("t.me/")
        clean_name = parts[-1].strip().split("/")[0].split("?")[0]
        if clean_name and not clean_name.startswith("@"):
            target_chat = f"@{clean_name}"
        elif clean_name:
            target_chat = clean_name

    return token, target_chat


def resolve_chat_id_from_updates(bot_token: str) -> str | None:
    try:
        url = f"https://api.telegram.org/bot{bot_token}/getUpdates?offset=-10"
        res = requests.get(url, timeout=12).json()
        if res.get("ok") and res.get("result"):
            for upd in reversed(res["result"]):
                msg = upd.get("message") or upd.get("channel_post") or upd.get("my_chat_member")
                if msg and msg.get("chat"):
                    found_id = str(msg["chat"]["id"])
                    chat_type = msg["chat"].get("type", "chat")
                    name = msg.get("from", {}).get("first_name") or msg["chat"].get("title", "Telegram")
                    logger.info(f"Chat ID auto-detectado do Telegram ({chat_type} de {name}): {found_id}")
                    return found_id
    except Exception as exc:
        logger.warning(f"Não foi possível consultar getUpdates do Telegram: {exc}")
    return None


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
            "🔔 <i>Seguimos monitorando os portais oficiais diariamente. Você será avisado assim que surgir qualquer certame relevante!</i>",
            "\n🤖 <i>Automação GitHub Actions • Uso Comunitário Gratuito</i>"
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
    raw_bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    raw_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")

    bot_token, chat_id = sanitize_telegram_params(raw_bot_token, raw_chat_id)

    if not bot_token:
        logger.error("❌ ERRO FATAL: TELEGRAM_BOT_TOKEN não foi configurado nos Secrets do GitHub Actions!")
        logger.error("➡️ Como resolver: Repositório > Settings > Secrets and variables > Actions > Novo Secret 'TELEGRAM_BOT_TOKEN'.")
        return False

    if not chat_id or chat_id.lower().endswith("_bot") or "bot" in chat_id.lower() and not chat_id.startswith("-100"):
        if chat_id and chat_id.lower().endswith("_bot"):
            logger.warning(f"⚠️ AVISO: TELEGRAM_CHAT_ID está configurado como '{chat_id}', que é o próprio bot!")
            logger.warning("Um robô do Telegram não pode enviar mensagens para si mesmo. Tentando auto-detectar o Chat ID real...")

        detected = resolve_chat_id_from_updates(bot_token)
        if detected:
            chat_id = detected
            logger.info(f"✅ Utilizando Chat ID detectado automaticamente: {chat_id}")
        else:
            logger.error("❌ ERRO: TELEGRAM_CHAT_ID não definido e nenhum /start detectado recentemente no bot.")
            logger.error("➡️ Como resolver:")
            logger.error("1. Abra o seu bot no Telegram e envie o comando /start.")
            logger.error("2. OU cadastre o seu Chat ID numérico (ex: 6848657150) no Secret TELEGRAM_CHAT_ID.")
            logger.error("3. OU crie um canal público e coloque o arroba dele (ex: @concursosti_bahia).")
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
            logger.info(f"Disparando mensagem para o Telegram (Destinatário: {chat_id} | Parte {idx + 1}/{len(parts)})...")
            response = requests.post(endpoint, json=payload, timeout=25)
            data = response.json()

            if response.status_code == 200 and data.get("ok"):
                logger.info(f"✅ Alerta do Telegram (Parte {idx + 1}) entregue com sucesso!")
            else:
                status_code = response.status_code
                err_desc = (data.get("description") or "").lower()
                logger.warning(f"Telegram API retornou HTTP {status_code}: {data.get('description')}")

                if "chat not found" in err_desc:
                    logger.error("❌ ERRO NO TELEGRAM: Chat não encontrado ('chat not found').")
                    logger.error("➡️ Causa provável: Se for chat pessoal, envie /start no bot. Se for canal, adicione o bot como Administrador.")
                elif "unauthorized" in err_desc:
                    logger.error("❌ ERRO NO TELEGRAM: Token não autorizado ('Unauthorized'). Verifique o token do @BotFather.")
                elif "parse" in err_desc or "tag" in err_desc or "entity" in err_desc:
                    logger.warning("Aviso de tags HTML. Enviando em texto simples...")
                    clean_text = re.sub(r"<[^>]+>", "", part)
                    plain_payload = {
                        "chat_id": chat_id,
                        "text": clean_text,
                        "disable_web_page_preview": False,
                    }
                    plain_res = requests.post(endpoint, json=plain_payload, timeout=25)
                    if plain_res.status_code == 200 and plain_res.json().get("ok"):
                        logger.info(f"✅ Parte {idx + 1} entregue em texto simples!")
                        continue

                all_ok = False

        except requests.RequestException as exc:
            logger.error(f"❌ Erro de conexão de rede ao comunicar com o Telegram: {exc}")
            all_ok = False

    return all_ok
