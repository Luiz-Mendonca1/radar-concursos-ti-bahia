import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from ai_analyzer import analyze_with_local_heuristics, get_api_keys
from main import build_notification_analysis, open_database, record_sent, was_sent
from scraper import (
    Contest,
    ListingCandidate,
    find_municipality,
    is_it_role,
    parse_article,
    parse_date_values,
)


class ScraperValidationTests(unittest.TestCase):
    def test_parses_portuguese_and_numeric_registration_ranges(self):
        long_dates = parse_date_values(
            "Inscrições de 25 de novembro de 2026 a 10 de dezembro de 2026",
            default_year=2026,
        )
        numeric_dates = parse_date_values("01 a 15/12/2026")

        self.assertEqual(long_dates, (date(2026, 11, 25), date(2026, 12, 10)))
        self.assertEqual(numeric_dates, (date(2026, 12, 1), date(2026, 12, 15)))

    def test_matches_nearby_city_and_excludes_similar_unconfigured_city(self):
        self.assertEqual(
            find_municipality("Prefeitura de São Gonçalo dos Campos"),
            "São Gonçalo dos Campos",
        )
        self.assertIsNone(find_municipality("Prefeitura de Serrinha"))

    def test_does_not_accept_generic_computer_knowledge_as_it_job(self):
        self.assertFalse(is_it_role("Conhecimentos de informática"))
        self.assertTrue(is_it_role("Técnico em Informática"))

    def test_discards_expired_and_accepts_open_regional_it_opportunities(self):
        candidate = ListingCandidate(
            organization="Prefeitura de Conceição do Jacuípe",
            municipality="Conceição do Jacuípe",
            article_url="https://concursosnobrasil.com/concursos/ba/2026/11/20/edital/",
            source_name="Concursos no Brasil",
        )
        valid_html = b"""
        <article>
          <h1>Prefeitura de Conceicao do Jacuipe: Analista de Sistemas</h1>
          <h2>Sobre as vagas</h2>
          <p>Vaga para Analista de Sistemas.</p>
          <h2>As inscricoes</h2>
          <p>Inscricoes de 25 de novembro de 2026 a 10 de dezembro de 2026.</p>
        </article>
        """
        expired_html = b"""
        <article>
          <h1>Prefeitura de Conceicao do Jacuipe: Analista de Sistemas</h1>
          <h2>Sobre as vagas</h2>
          <p>Vaga para Analista de Sistemas.</p>
          <p>Inscricoes ate 10 de outubro de 2026.</p>
        </article>
        """

        contest = parse_article(candidate, valid_html, today=date(2026, 11, 29))

        self.assertIsNotNone(contest)
        assert contest is not None
        self.assertEqual(contest.municipality, "Conceição do Jacuípe")
        self.assertEqual(contest.deadline, date(2026, 12, 10))
        self.assertIsNone(parse_article(candidate, expired_html, today=date(2026, 11, 29)))


class ApiKeyConfigurationTests(unittest.TestCase):
    def test_reads_multiple_comma_separated_gemini_keys(self):
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEYS": '"first-key", second-key', "GEMINI_API_KEY": "legacy-key"},
            clear=True,
        ):
            self.assertEqual(
                get_api_keys(),
                ["first-key", "second-key", "legacy-key"],
            )

    def test_combines_api_key_variables_without_duplicates(self):
        with patch.dict(
            os.environ,
            {
                "API_KEYS": "first-key;second-key",
                "GEMINI_API_KEYS": "second-key,third-key",
                "GEMINI_API_KEY": "legacy-key",
            },
            clear=True,
        ):
            self.assertEqual(
                get_api_keys(),
                ["second-key", "third-key", "first-key", "legacy-key"],
            )

    def test_supports_legacy_single_key_and_api_keys_alias(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "legacy-key"}, clear=True):
            self.assertEqual(get_api_keys(), ["legacy-key"])
        with patch.dict(os.environ, {"API_KEYS": "one;two"}, clear=True):
            self.assertEqual(get_api_keys(), ["one", "two"])

    def test_local_filter_accepts_nearby_city_only_for_it_roles(self):
        valid = analyze_with_local_heuristics(
            "ÓRGÃO: Prefeitura de Conceição do Jacuípe | "
            "VAGAS_CARGO: Analista de Sistemas | SALÁRIO: Consultar Edital | "
            "STATUS: Prazo de inscrição até 10/12/2026 | "
            "DETALHES: Vaga de TI em Conceição do Jacuípe | "
            "LINK: https://example.com/edital"
        )
        invalid = analyze_with_local_heuristics(
            "ÓRGÃO: Prefeitura de Serrinha | VAGAS_CARGO: Analista de Sistemas | "
            "STATUS: Prazo de inscrição até 10/12/2026 | LINK: https://example.com/edital"
        )

        self.assertTrue(valid["has_relevant_it"])
        self.assertFalse(invalid["has_relevant_it"])


class AlertHistoryTests(unittest.TestCase):
    def test_notification_uses_only_validated_source_links_and_details(self):
        contest = Contest(
            key="stable-key",
            title="Concurso de TI",
            municipality="Feira de Santana",
            roles=("Analista de Sistemas",),
            deadline=date(2026, 12, 10),
            source_urls=("https://example.com/news",),
            official_urls=("https://example.com/edital",),
        )
        fake_model_result = {
            "contests": [
                {
                    "link_oficial": "https://attacker.example/fake",
                    "orgao": "Certame inventado",
                }
            ]
        }

        with patch("main.analyze_contests_text", return_value=fake_model_result):
            analysis = build_notification_analysis([contest])

        self.assertTrue(analysis["has_relevant_it"])
        self.assertEqual(len(analysis["contests"]), 1)
        alert = analysis["contests"][0]
        self.assertEqual(alert["orgao"], contest.title)
        self.assertEqual(alert["link_oficial"], "https://example.com/edital")
        self.assertEqual(alert["status"], "Prazo de inscrição até 10/12/2026")

    def test_sent_contest_remains_registered_after_database_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "alerts.sqlite3"
            contest = Contest(
                key="stable-key",
                title="Concurso de TI",
                municipality="Feira de Santana",
                roles=("Analista de Sistemas",),
                deadline=date(2026, 12, 10),
                source_urls=("https://example.com/news",),
                official_urls=("https://example.com/edital",),
            )

            connection = open_database(database_path)
            self.assertFalse(was_sent(connection, contest.key))
            record_sent(connection, contest)
            connection.close()

            reopened = open_database(database_path)
            try:
                self.assertTrue(was_sent(reopened, contest.key))
            finally:
                reopened.close()


if __name__ == "__main__":
    unittest.main()
