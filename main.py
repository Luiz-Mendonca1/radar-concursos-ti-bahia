#!/usr/bin/env python3
"""Daily monitor for validated IT public-service opportunities near Feira de Santana."""

import logging
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from dotenv import load_dotenv

from ai_analyzer import analyze_contests_text, get_api_keys
from notifier import send_telegram_alert
from scraper import Contest, scrape_contests

PROJECT_ROOT = Path(__file__).resolve().parent
DATABASE_DEFAULT = PROJECT_ROOT / "data" / "radar.sqlite3"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ConcursosTIBot")


def build_candidate_text(contests: List[Contest]) -> str:
    lines = []
    for contest in contests:
        roles = ", ".join(contest.roles)
        link = contest.official_urls[0] if contest.official_urls else contest.source_urls[0]
        lines.append(
            f"ÓRGÃO: {contest.title} | "
            f"VAGAS_CARGO: {roles} | "
            "SALÁRIO: Consultar Edital | "
            f"STATUS: Prazo de inscrição até {contest.deadline.strftime('%d/%m/%Y')} | "
            f"DETALHES: Vaga de TI em {contest.municipality} | "
            f"LINK: {link}"
        )
    return "\n".join(lines)


def build_notification_analysis(contests: List[Contest]) -> Dict[str, object]:
    if not contests:
        return {
            "has_relevant_it": False,
            "status_code_text": "Sem novidades relevantes hoje",
            "reason": "Nenhum concurso válido de TI encontrado na região.",
            "contests": [],
        }

    raw_analysis = analyze_contests_text(build_candidate_text(contests))
    allowed_links = {
        link
        for contest in contests
        for link in contest.source_urls + contest.official_urls
    }

    # Gemini may help classify the already validated records, but cannot create
    # a notification or change the source-confirmed details.
    accepted_links = set()
    for item in raw_analysis.get("contests", []):
        if not isinstance(item, dict):
            continue
        link = item.get("link_oficial") or item.get("link")
        if isinstance(link, str) and link in allowed_links:
            accepted_links.add(link)
    selected = [
        contest
        for contest in contests
        if any(link in accepted_links for link in contest.source_urls + contest.official_urls)
    ]
    if not selected:
        selected = contests

    notification_items = []
    for contest in selected:
        official_link = contest.official_urls[0] if contest.official_urls else contest.source_urls[0]
        notification_items.append(
            {
                "orgao": contest.title,
                "vagas_cargo": ", ".join(contest.roles),
                "salario": "Consultar Edital",
                "status": f"Prazo de inscrição até {contest.deadline.strftime('%d/%m/%Y')}",
                "link_oficial": official_link,
                "localidade": f"{contest.municipality} - BA",
            }
        )

    return {
        "has_relevant_it": True,
        "status_code_text": f"Oportunidades de TI na região ({len(notification_items)})",
        "reason": "Oportunidades verificadas nas fontes de concursos.",
        "contests": notification_items,
    }


def open_database(database_path: Path) -> sqlite3.Connection:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS sent_contests (
            contest_key TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            municipality TEXT NOT NULL,
            deadline TEXT NOT NULL,
            sent_at TEXT NOT NULL
        )
        """
    )
    connection.commit()
    return connection


def was_sent(connection: sqlite3.Connection, contest_key: str) -> bool:
    return connection.execute(
        "SELECT 1 FROM sent_contests WHERE contest_key = ?",
        (contest_key,),
    ).fetchone() is not None


def record_sent(connection: sqlite3.Connection, contest: Contest) -> None:
    connection.execute(
        """
        INSERT INTO sent_contests (contest_key, title, municipality, deadline, sent_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            contest.key,
            contest.title,
            contest.municipality,
            contest.deadline.isoformat(),
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    connection.commit()


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")
    api_keys = get_api_keys()
    logger.info(
        "Chaves Gemini configuradas: %d",
        len(api_keys),
    )

    database_path = Path(os.getenv("DATABASE_PATH", str(DATABASE_DEFAULT)))
    if not database_path.is_absolute():
        database_path = PROJECT_ROOT / database_path

    contests = scrape_contests()
    logger.info("O coletor validou %d oportunidade(s) na região.", len(contests))
    if not contests:
        logger.info("Nenhum alerta enviado: não há concurso válido de TI para notificar.")
        return

    connection = open_database(database_path)
    try:
        new_contests = [
            contest for contest in contests
            if not was_sent(connection, contest.key)
        ]
        if not new_contests:
            logger.info("Nenhuma oportunidade nova; todos os alertas já foram enviados.")
            return

        analysis = build_notification_analysis(new_contests)
        if send_telegram_alert(analysis):
            for contest in new_contests:
                record_sent(connection, contest)
            logger.info("Alerta enviado para %d oportunidade(s).", len(new_contests))
        else:
            raise RuntimeError("O Telegram não confirmou o envio do alerta.")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
