"""
Módulo de Web Scraping Real para Concursos na Bahia e Feira de Santana.
Coleta dados reais e dinâmicos do PCI Concursos Bahia e Feira de Santana.
"""

import logging
import re
import requests
from bs4 import BeautifulSoup
from typing import Dict, List, Optional
from urllib.parse import urljoin

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ScraperPCI")

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://www.google.com/",
}

PCI_URLS = [
    "https://www.pciconcursos.com.br/concursos/ba/feira-de-santana",
    "https://www.pciconcursos.com.br/concursos/ba/",
    "https://www.pciconcursos.com.br/concursos/nordeste/ba/",
    "https://www.pciconcursos.com.br/concursos/nordeste/",
]


def extract_salary(text: str) -> Optional[str]:
    patterns = [
        r"R$\s*[\d\.,]+\s*(?:a|até|-)\s*R$\s*[\d\.,]+",
        r"R$\s*[\d\.,]+\s*(?:a|até|-)\s*[\d\.,]+",
        r"(?:até|de)\s*R$\s*[\d\.,]+",
        r"(?:salário|remuneração|vencimento(?:s)?|bolsa|ganhos)\s*(?:de|até|inicial)?\s*(?:R$\s*[\d\.,]+(?:\s*(?:a|até|-)\s*R$\s*[\d\.,]+)?)",
        r"R$\s*[\d\.,]+",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0).strip()
    return None


def scrape_pci_real_url(url: str, timeout: int = 15) -> List[Dict[str, str]]:
    logger.info(f"Conectando à URL do PCI Concursos: {url}")
    items = []

    try:
        response = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        if response.status_code == 404:
            logger.warning(f"URL retornou 404: {url}")
            return items

        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        ca_elements = soup.select(".ca")
        cd_elements = soup.select(".cd")

        logger.info(f"Elementos em {url}: {len(ca_elements)} títulos (.ca), {len(cd_elements)} detalhes (.cd)")

        limit = min(len(ca_elements), len(cd_elements))
        for i in range(limit):
            ca_tag = ca_elements[i]
            cd_tag = cd_elements[i]

            orgao_title = ca_tag.get_text(separator=" ", strip=True)
            detalhes = cd_tag.get_text(separator=" ", strip=True)

            link_tag = ca_tag.find("a") or cd_tag.find("a")
            href = link_tag.get("href", "") if link_tag else ""
            full_link = urljoin(url, href) if href else url

            if orgao_title and len(detalhes) > 5:
                is_fsa = (
                    "feira-de-santana" in url
                    or "feira de santana" in orgao_title.lower()
                    or "feira de santana" in detalhes.lower()
                    or "uefs" in orgao_title.lower()
                    or "pmfs" in orgao_title.lower()
                )
                salario_identificado = extract_salary(detalhes)
                items.append({
                    "orgao": orgao_title,
                    "detalhes": detalhes,
                    "salario": salario_identificado or "Consultar Edital",
                    "link": full_link,
                    "is_fsa": is_fsa,
                    "localidade": "Feira de Santana - BA" if is_fsa else "Bahia (Demais Municípios)",
                    "fonte_url": url,
                })

    except requests.exceptions.Timeout:
        logger.error(f"Timeout de rede ({timeout}s) ao acessar {url}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Falha na requisição HTTP para {url}: {e}")
    except Exception as e:
        logger.error(f"Erro inesperado no parsing HTML de {url}: {e}")

    return items


def collect_real_contests_text() -> str:
    logger.info("=== INICIANDO COLETA NO PCI CONCURSOS ===")
    all_extracted = []

    for url in PCI_URLS:
        try:
            results = scrape_pci_real_url(url)
            if results:
                all_extracted.extend(results)
                logger.info(f"Coletados {len(results)} editais de {url}")
        except Exception as err:
            logger.error(f"Erro ao processar URL {url}: {err}")

    if not all_extracted:
        logger.warning("Nenhum edital bruto pôde ser raspado do PCI Concursos.")
        return ""

    seen = set()
    unique_items = []
    for item in all_extracted:
        key = (item["orgao"], item["detalhes"][:40])
        if key not in seen:
            seen.add(key)
            unique_items.append(item)

    logger.info(f"Total consolidado após deduplicação: {len(unique_items)} editais.")

    fsa_lines = []
    ba_lines = []

    for item in unique_items:
        entry_text = (
            f"ÓRGÃO: {item['orgao']} | DETALHES: {item['detalhes']} | "
            f"SALÁRIO IDENTIFICADO: {item.get('salario', 'Consultar Edital')} | "
            f"LINK: {item['link']}"
        )
        if item.get("is_fsa"):
            fsa_lines.append(f"[LOCALIDADE: FEIRA DE SANTANA - FOCO LOCAL] {entry_text}")
        else:
            ba_lines.append(f"[LOCALIDADE: BAHIA - DEMAIS MUNICÍPIOS] {entry_text}")

    full_text = "\n".join(fsa_lines + ba_lines)
    return full_text
