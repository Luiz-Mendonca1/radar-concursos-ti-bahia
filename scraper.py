"""
Módulo de Web Scraping Real para Concursos - Exclusivo Feira de Santana (BA).
Coleta dados reais e dinâmicos do PCI Concursos com filtragem estrita:
1. Somente município de Feira de Santana (BA).
2. Somente editais ATUAIS e VÁLIDOS (ignora concursos expirados ou de anos anteriores).
"""

import logging
import re
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from typing import Dict, List, Optional, Tuple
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
            val = match.group(0).strip()
            val = re.sub(r"^(?:até|de)\s*", "", val, flags=re.I).strip()
            return val
    return None


def extract_vacancies(text: str) -> str:
    m = re.search(r"(\d+\s*vagas?(?:\s*\+\s*\d+\s*CR)?|\d+\s*CR|\bCR\b|cadastro\s+reserva)", text, re.IGNORECASE)
    return m.group(0).strip() if m else "Vagas a definir"


def parse_pci_status_and_validity(date_text: str, detalhes_text: str) -> Tuple[bool, str]:
    raw_status = (date_text or "").strip()
    status_lower = raw_status.lower()
    detalhes_lower = (detalhes_text or "").lower()

    if any(k in status_lower or k in detalhes_lower for k in ["cancelado", "encerrado", "anulado", "finalizado"]):
        return False, "Cancelado / Encerrado"

    if "suspenso" in status_lower or "suspende" in status_lower or "suspenso" in detalhes_lower:
        return False, "Suspenso"

    if any(k in status_lower or k in detalhes_lower for k in ["previsto", "autorizado", "comissão"]):
        return False, "Previsto"

    is_prorrogado = "prorrogado" in status_lower or "prorroga" in detalhes_lower

    date_match = re.search(r"(\d{2})/(\d{2})/(\d{4})", raw_status) or re.search(r"(\d{2})/(\d{2})/(\d{4})", detalhes_text)
    if date_match:
        d, m, y = int(date_match.group(1)), int(date_match.group(2)), int(date_match.group(3))
        if y >= 2026:
            prefix = "Prorrogado até " if is_prorrogado else "Inscrições até "
            return True, f"{prefix}{date_match.group(0)}"
        else:
            return False, f"Expirado em {date_match.group(0)}"

    if is_prorrogado:
        return True, "Prorrogado"

    return False, "Data expirada ou não informada"


def is_feira_de_santana_contest(url: str, orgao: str, detalhes: str) -> bool:
    url_lower = url.lower()
    orgao_lower = orgao.lower()
    detalhes_lower = detalhes.lower()

    if "feira-de-santana" in url_lower:
        return True
    if "feira de santana" in orgao_lower or "feira de santana" in detalhes_lower:
        return True
    if "uefs" in orgao_lower:
        return True
    if "pmfs" in orgao_lower:
        return True
    if "câmara de feira" in orgao_lower or "camara de feira" in orgao_lower:
        return True
    if "ifba" in orgao_lower and ("feira" in detalhes_lower or "campus feira" in detalhes_lower):
        return True

    return False


def clean_orgao_name(orgao: str) -> str:
    clean = re.sub(r"\s*-\s*BA\b", "", orgao, flags=re.I).strip()
    return clean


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

        html_text = response.text
        if "nordeste" in url and 'id="BA"' in html_text:
            ba_idx = html_text.find('id="BA"')
            ce_idx = html_text.find('id="CE"')
            ba_part = html_text[ba_idx:ce_idx] if ba_idx != -1 and ce_idx != -1 else html_text[ba_idx:]
            soup = BeautifulSoup(ba_part, "html.parser")

        ca_elements = soup.select(".ca")
        cd_elements = soup.select(".cd")
        ce_elements = soup.select(".ce")

        logger.info(f"Elementos em {url}: {len(ca_elements)} títulos (.ca), {len(cd_elements)} detalhes (.cd), {len(ce_elements)} status (.ce)")

        limit = min(len(ca_elements), len(cd_elements))
        for i in range(limit):
            ca_tag = ca_elements[i]
            cd_tag = cd_elements[i]
            ce_tag = ce_elements[i] if i < len(ce_elements) else None

            orgao_title = ca_tag.get_text(separator=" ", strip=True)
            detalhes = cd_tag.get_text(separator=" ", strip=True)
            date_status_raw = ce_tag.get_text(separator=" ", strip=True) if ce_tag else ""

            link_tag = ca_tag.find("a") or cd_tag.find("a")
            href = link_tag.get("href", "") if link_tag else ""
            full_link = urljoin(url, href) if href else url

            if orgao_title and len(detalhes) > 5:
                is_fsa = is_feira_de_santana_contest(url, orgao_title, detalhes)
                if not is_fsa:
                    continue

                is_current, status_desc = parse_pci_status_and_validity(date_status_raw, detalhes)
                if not is_current:
                    continue

                salario_identificado = extract_salary(detalhes)
                vagas = extract_vacancies(detalhes)
                clean_orgao = clean_orgao_name(orgao_title)

                is_ti = any(k in detalhes.lower() or k in orgao_title.lower() for k in [
                    "informática", "ti", "computação", "sistemas", "tecnologia", "desenvolvedor", "redes", "suporte", "dados", "software"
                ])
                has_varios_cargos = "vários cargos" in detalhes.lower() or "diversos cargos" in detalhes.lower()

                if not (is_ti or has_varios_cargos):
                    continue

                if has_varios_cargos:
                    vagas_cargo = f"{vagas} (Vários Cargos / TI)"
                else:
                    vagas_cargo = f"{vagas} (Tecnologia da Informação)"

                items.append({
                    "orgao": clean_orgao,
                    "detalhes": detalhes,
                    "vagas_cargo": vagas_cargo,
                    "salario": salario_identificado or "Consultar Edital",
                    "status": status_desc,
                    "link": full_link,
                    "is_fsa": True,
                    "localidade": "Feira de Santana - BA",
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
    logger.info("=== INICIANDO COLETA NO PCI CONCURSOS (FEIRA DE SANTANA - VAGAS ATUAIS) ===")
    all_extracted = []

    for url in PCI_URLS:
        try:
            results = scrape_pci_real_url(url)
            if results:
                all_extracted.extend(results)
                logger.info(f"Coletados {len(results)} editais válidos/atuais de {url}")
        except Exception as err:
            logger.error(f"Erro ao processar URL {url}: {err}")

    if not all_extracted:
        logger.info("Nenhum edital ativo/atual de Feira de Santana aberto no momento.")
        return ""

    seen = set()
    unique_items = []
    for item in all_extracted:
        key = (item["orgao"], item["status"], item["link"])
        if key not in seen:
            seen.add(key)
            unique_items.append(item)

    logger.info(f"Total de certames atuais/válidos em Feira de Santana: {len(unique_items)}")

    fsa_lines = []
    for item in unique_items:
        entry_text = (
            f"ÓRGÃO: {item['orgao']} | "
            f"VAGAS_CARGO: {item['vagas_cargo']} | "
            f"SALÁRIO: {item['salario']} | "
            f"STATUS: {item['status']} | "
            f"DETALHES: {item['detalhes']} | "
            f"LINK: {item['link']}"
        )
        fsa_lines.append(entry_text)

    full_text = "\n".join(fsa_lines)
    return full_text
