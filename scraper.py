"""Collect and validate IT public-service opportunities near Feira de Santana."""

from __future__ import annotations

import hashlib
import logging
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup, Tag

PCI_BAHIA_URL = "https://www.pciconcursos.com.br/concursos/nordeste/"
CONCURSOS_BAHIA_URL = "https://concursosnobrasil.com/concursos/ba/"
PCI_RECENT_URL = "https://www.pciconcursos.com.br/ultimas/"
REQUEST_TIMEOUT = 20
RECENT_PUBLICATION_DAYS = 30
CLOSED_REGISTRATION_PATTERNS = (
    re.compile(r"\binscricoes\s+(?:ja\s+)?(?:foram\s+|estao\s+)?encerrad\w*\b"),
    re.compile(r"\binscricoes\s+(?:ja\s+)?(?:foram\s+)?finalizad\w*\b"),
    re.compile(r"\bperiodo\s+de\s+inscricoes\s+(?:ja\s+)?(?:foi\s+)?encerrad\w*\b"),
    re.compile(r"\bprazo\s+(?:para\s+)?inscricao\s+(?:ja\s+)?(?:foi\s+)?encerrad\w*\b"),
)

NEARBY_MUNICIPALITIES = (
    "Feira de Santana",
    "Água Fria",
    "Amélia Rodrigues",
    "Anguera",
    "Antônio Cardoso",
    "Cabaceiras do Paraguaçu",
    "Cachoeira",
    "Conceição da Feira",
    "Conceição do Jacuípe",
    "Coração de Maria",
    "Cruz das Almas",
    "Governador Mangabeira",
    "Ipecaetá",
    "Irará",
    "Muritiba",
    "Ouriçangas",
    "Pedrão",
    "Santa Bárbara",
    "Santanópolis",
    "Santo Amaro",
    "São Félix",
    "São Gonçalo dos Campos",
    "Santo Estêvão",
    "Serra Preta",
    "Tanquinho",
    "Teodoro Sampaio",
    "Terra Nova",
)

IT_ROLE_PATTERNS = (
    re.compile(r"\btecnologia da informacao\b"),
    re.compile(r"\b(?:analista|tecnico)\b.{0,35}\b(?:sistemas|informatica|redes|suporte|infraestrutura|tecnologia da informacao)\b"),
    re.compile(r"\b(?:desenvolvedor|programador)\b"),
    re.compile(r"\b(?:engenheiro|engenheira)\b.{0,25}\b(?:software|computacao)\b"),
    re.compile(r"\b(?:redes de computadores|administrador de redes|banco de dados|seguranca da informacao)\b"),
    re.compile(r"\b(?:ciencia da computacao|sistemas de informacao|analise e desenvolvimento de sistemas)\b"),
    re.compile(r"\b(?:professor|instrutor)\b.{0,25}\binformatica\b"),
    re.compile(r"\b(?:auxiliar|operador)\b.{0,25}\b(?:informatica|computador|sistemas)\b"),
    re.compile(r"\bti\b"),
)

MONTHS = {
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}

NUMERIC_DATE = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")
NUMERIC_DATE_RANGE = re.compile(r"(?<!\d)(\d{1,2})\s+a\s+(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")
LONG_DATE = re.compile(
    r"(?:(\d{1,2})\s+a\s+)?(\d{1,2})\s+de\s+"
    r"(janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|"
    r"setembro|outubro|novembro|dezembro)(?:\s+de\s+(\d{4}))?"
)
WEEKDAY_PUBLISHED_DATE = re.compile(
    r"\b(?:segunda|terca|quarta|quinta|sexta|sabado|domingo)\s+feira\s+"
    r"(\d{1,2})\s+de\s+(janeiro|fevereiro|marco|abril|maio|junho|julho|"
    r"agosto|setembro|outubro|novembro|dezembro)\s+de\s+(\d{4})\b"
)


@dataclass(frozen=True)
class ListingCandidate:
    organization: str
    municipality: str
    article_url: str
    source_name: str
    listed_deadline: date | None = None
    recent_publication_allowed: bool = False


@dataclass(frozen=True)
class Contest:
    key: str
    title: str
    municipality: str
    roles: tuple[str, ...]
    deadline: date
    source_urls: tuple[str, ...]
    official_urls: tuple[str, ...]


class SourceLayoutError(RuntimeError):
    """Raised when a source changes enough that its listings cannot be read."""


def normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    ascii_text = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", ascii_text).strip()


def find_municipality(text: str, url: str = "") -> str | None:
    normalized = f" {normalize_text(text)} {normalize_text(url)} "
    for municipality in NEARBY_MUNICIPALITIES:
        normalized_name = normalize_text(municipality)
        if f" {normalized_name} " in normalized:
            return municipality
    return None


def parse_date_values(text: str, default_year: int | None = None) -> tuple[date, ...]:
    """Parse numeric and Portuguese month-name dates, including compact ranges."""
    parsed: set[date] = set()

    def add_date(day: int, month: int, year: int | None) -> None:
        if year is None:
            return
        try:
            parsed.add(date(year, month, day))
        except ValueError:
            return

    for match in NUMERIC_DATE_RANGE.finditer(text):
        first_day, last_day, month, year = (int(value) for value in match.groups())
        add_date(first_day, month, year)
        add_date(last_day, month, year)

    for match in NUMERIC_DATE.finditer(text):
        day, month, year = (int(value) for value in match.groups())
        add_date(day, month, year)

    normalized = normalize_text(text)
    for match in LONG_DATE.finditer(normalized):
        first_day, last_day, month_name, year_text = match.groups()
        month = MONTHS[month_name]
        year = int(year_text) if year_text else default_year
        if first_day:
            add_date(int(first_day), month, year)
        add_date(int(last_day), month, year)

    return tuple(sorted(parsed))


def is_it_role(text: str) -> bool:
    normalized = normalize_text(text)
    if "conhecimentos de informatica" in normalized or "nocoes de informatica" in normalized:
        return False
    return any(pattern.search(normalized) for pattern in IT_ROLE_PATTERNS)


def _article_body(soup: BeautifulSoup) -> Tag:
    return soup.find("article") or soup.find("main") or soup.body or soup


def _text_lines(container: Tag) -> list[str]:
    lines: list[str] = []
    for element in container.find_all(("p", "li")):
        text = " ".join(element.get_text(" ", strip=True).split())
        if not text:
            continue
        link_text = " ".join(
            " ".join(link.get_text(" ", strip=True).split())
            for link in element.find_all("a")
        )
        if link_text and normalize_text(text) == normalize_text(link_text):
            continue
        lines.append(text)
    return lines


def _job_section_lines(body: Tag) -> list[str]:
    for heading in body.find_all(("h2", "h3")):
        heading_text = normalize_text(heading.get_text(" ", strip=True))
        if not any(word in heading_text for word in ("vaga", "cargo", "oportunidade")):
            continue

        section_lines: list[str] = []
        for sibling in heading.find_next_siblings():
            if sibling.name in ("h1", "h2", "h3"):
                break
            if sibling.name in ("p", "li"):
                section_lines.extend(_text_lines(sibling))
            else:
                section_lines.extend(_text_lines(sibling))
        if section_lines:
            return section_lines
    return _text_lines(body)


def _it_role_lines(body: Tag) -> tuple[str, ...]:
    roles: list[str] = []
    for line in _job_section_lines(body):
        if is_it_role(line) and line not in roles:
            roles.append(line)
    return tuple(roles[:8])


def _registration_sentences(body: Tag) -> tuple[str, ...]:
    sentences: list[str] = []
    for line in _text_lines(body):
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            normalized = normalize_text(sentence)
            if not any(term in normalized for term in ("inscri", "inscrever")):
                continue
            if any(term in normalized for term in ("taxa de inscricao", "pagamento", "isencao")):
                continue
            if sentence not in sentences:
                sentences.append(sentence)
    return tuple(sentences)


def _registration_starts_later(sentences: tuple[str, ...]) -> bool:
    text = normalize_text(" ".join(sentences))
    return bool(
        re.search(
            r"\b(?:a partir de|comecam em|comecam no dia|terao inicio|se iniciam em|abrem em)\b",
            text,
        )
    )


def _article_year(soup: BeautifulSoup, article_url: str, today: date) -> int | None:
    published = _published_date(soup, article_url)
    return published.year if published and published <= today else None


def _published_date(soup: BeautifulSoup, article_url: str) -> date | None:
    for selector in (
        'time[datetime]',
        'meta[property="article:published_time"]',
        'meta[itemprop="datePublished"]',
    ):
        element = soup.select_one(selector)
        if element is None:
            continue
        raw_value = element.get("datetime") or element.get("content")
        if not raw_value:
            continue
        try:
            return datetime.fromisoformat(raw_value.replace("Z", "+00:00")).date()
        except ValueError:
            logging.warning("Data de publicação inválida no artigo %s", article_url)

    path_date = re.search(r"/(20\d{2})/(\d{1,2})/(\d{1,2})/", urlparse(article_url).path)
    if path_date:
        try:
            return date(*(int(value) for value in path_date.groups()))
        except ValueError:
            logging.warning("Data inválida no endereço do artigo %s", article_url)

    body = _article_body(soup)
    normalized_body = normalize_text(body.get_text(" ", strip=True))
    match = WEEKDAY_PUBLISHED_DATE.search(normalized_body)
    if match:
        day, month_name, year_text = match.groups()
        try:
            return date(int(year_text), MONTHS[month_name], int(day))
        except ValueError:
            logging.warning("Data de publicação inválida no artigo %s", article_url)

    match = LONG_DATE.search(normalized_body)
    if match:
        _, day, month_name, year_text = match.groups()
        if year_text:
            try:
                return date(int(year_text), MONTHS[month_name], int(day))
            except ValueError:
                logging.warning("Data de publicação inválida no artigo %s", article_url)
    return None


def _official_links(body: Tag, article_url: str) -> tuple[str, ...]:
    article_host = urlparse(article_url).hostname or ""
    links: list[str] = []
    for anchor in body.find_all("a", href=True):
        label = normalize_text(anchor.get_text(" ", strip=True))
        href = urljoin(article_url, anchor["href"].strip())
        parsed_url = urlparse(href)
        host = parsed_url.hostname or ""
        if parsed_url.scheme not in ("http", "https") or not host:
            continue
        if host == article_host or host.endswith(".pciconcursos.com.br") or host.endswith(".concursosnobrasil.com"):
            continue
        if not any(term in label for term in ("edital", "inscricao", "inscrever", "banca", "organizador")):
            continue
        if href not in links:
            links.append(href)
    return tuple(links[:5])


def _contest_key(organization: str, municipality: str, deadline: date) -> str:
    normalized_organization = normalize_text(organization)
    normalized_organization = re.sub(r"\bmunicipal\b", "", normalized_organization)
    identity = "|".join((normalized_organization.strip(), normalize_text(municipality), deadline.isoformat()))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def parse_article(
    candidate: ListingCandidate,
    html: bytes,
    today: date | None = None,
) -> Contest | None:
    current_day = today or date.today()
    soup = BeautifulSoup(html, "html.parser")
    body = _article_body(soup)
    heading = body.find("h1") or soup.find("h1")
    title = heading.get_text(" ", strip=True) if heading else candidate.organization

    municipality = find_municipality(
        f"{candidate.organization} {title}",
        candidate.article_url,
    )
    if municipality is None:
        return None

    roles = _it_role_lines(body)
    if not roles:
        return None

    article_text = normalize_text(f"{title} {body.get_text(' ', strip=True)}")
    if re.search(r"\b(?:cancelad\w*|suspens\w*)\b", article_text) or any(
        pattern.search(article_text) for pattern in CLOSED_REGISTRATION_PATTERNS
    ):
        return None

    registration_sentences = _registration_sentences(body)
    registration_dates = parse_date_values(
        " ".join(registration_sentences),
        default_year=_article_year(soup, candidate.article_url, current_day),
    )
    if registration_dates:
        if len(registration_dates) == 1 and _registration_starts_later(registration_sentences):
            registration_start = registration_dates[0]
            deadline = candidate.listed_deadline
        else:
            registration_start = (
                min(registration_dates) if len(registration_dates) > 1 else None
            )
            deadline = max(registration_dates)
    else:
        registration_start = None
        deadline = candidate.listed_deadline

    if deadline is None or deadline <= current_day:
        return None
    if registration_start is not None and registration_start > current_day:
        published = _published_date(soup, candidate.article_url)
        recent_cutoff = current_day - timedelta(days=RECENT_PUBLICATION_DAYS)
        if (
            not candidate.recent_publication_allowed
            or published is None
            or published < recent_cutoff
            or published > current_day
        ):
            return None

    return Contest(
        key=_contest_key(candidate.organization, municipality, deadline),
        title=title,
        municipality=municipality,
        roles=roles,
        deadline=deadline,
        source_urls=(candidate.article_url,),
        official_urls=_official_links(body, candidate.article_url),
    )


def _fetch_soup(session: requests.Session, url: str) -> BeautifulSoup:
    response = session.get(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; ConcursoTIBot/1.0)"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return BeautifulSoup(response.content, "html.parser")


def _pci_candidates(session: requests.Session, today: date) -> list[ListingCandidate]:
    soup = _fetch_soup(session, PCI_BAHIA_URL)
    section = soup.find(id="BA")
    if section is None or not isinstance(section.parent, Tag):
        raise SourceLayoutError("A seção da Bahia não foi encontrada no PCI Concursos.")

    candidates: list[ListingCandidate] = []
    for sibling in section.find_next_siblings():
        classes = sibling.get("class", [])
        if "ua" in classes:
            break
        if not any(card_class in classes for card_class in ("na", "da", "ea")):
            continue
        link = sibling.find("a", href=True)
        deadline_element = sibling.select_one(".ce")
        if link is None or deadline_element is None:
            continue
        organization = link.get_text(" ", strip=True)
        municipality = find_municipality(organization, link["href"])
        deadlines = parse_date_values(deadline_element.get_text(" ", strip=True), today.year)
        if municipality is None or not deadlines:
            continue
        deadline = max(deadlines)
        if deadline <= today:
            continue
        candidates.append(
            ListingCandidate(
                organization=organization,
                municipality=municipality,
                article_url=urljoin(PCI_BAHIA_URL, link["href"]),
                source_name="PCI Concursos",
                listed_deadline=deadline,
            )
        )
    return candidates


def _pci_recent_candidates(
    session: requests.Session,
    today: date,
) -> list[ListingCandidate]:
    soup = _fetch_soup(session, PCI_RECENT_URL)
    has_recent_heading = any(
        "ultimas atualizacoes" in normalize_text(heading.get_text(" ", strip=True))
        for heading in soup.find_all(("h1", "h2", "h3"))
    )
    if not has_recent_heading:
        raise SourceLayoutError("A lista de últimas atualizações do PCI não foi encontrada.")

    candidates: list[ListingCandidate] = []
    for card in soup.select(".na, .da, .ea"):
        link = card.find("a", href=True)
        deadline_element = card.select_one(".ce")
        if link is None or deadline_element is None:
            continue
        organization = link.get_text(" ", strip=True)
        municipality = find_municipality(organization, link["href"])
        deadlines = parse_date_values(deadline_element.get_text(" ", strip=True), today.year)
        if municipality is None or not deadlines:
            continue
        deadline = max(deadlines)
        if deadline <= today:
            continue
        candidates.append(
            ListingCandidate(
                organization=organization,
                municipality=municipality,
                article_url=urljoin(PCI_RECENT_URL, link["href"]),
                source_name="PCI Concursos - últimas atualizações",
                listed_deadline=deadline,
                recent_publication_allowed=True,
            )
        )
    return candidates


def _concursosnobrasil_candidates(
    session: requests.Session,
) -> list[ListingCandidate]:
    soup = _fetch_soup(session, CONCURSOS_BAHIA_URL)
    heading = next(
        (
            element
            for element in soup.find_all(("h1", "h2", "h3"))
            if "concursos publicos abertos bahia" in normalize_text(element.get_text(" ", strip=True))
        ),
        None,
    )
    table = heading.find_next("table") if heading else None
    if table is None:
        raise SourceLayoutError("A tabela de concursos abertos da Bahia não foi encontrada.")

    candidates: list[ListingCandidate] = []
    for row in table.find_all("tr"):
        link = row.find("a", href=True)
        if link is None:
            continue
        row_text = row.get_text(" ", strip=True)
        if "previsto" in normalize_text(row_text):
            continue
        organization = link.get_text(" ", strip=True)
        municipality = find_municipality(organization, link["href"])
        if municipality is None:
            continue
        candidates.append(
            ListingCandidate(
                organization=organization,
                municipality=municipality,
                article_url=urljoin(CONCURSOS_BAHIA_URL, link["href"]),
                source_name="Concursos no Brasil",
                recent_publication_allowed=True,
            )
        )
    return candidates


def _merge_contests(first: Contest, second: Contest) -> Contest:
    return Contest(
        key=first.key,
        title=first.title,
        municipality=first.municipality,
        roles=tuple(dict.fromkeys(first.roles + second.roles)),
        deadline=max(first.deadline, second.deadline),
        source_urls=tuple(dict.fromkeys(first.source_urls + second.source_urls)),
        official_urls=tuple(dict.fromkeys(first.official_urls + second.official_urls)),
    )


def _merge_candidates(first: ListingCandidate, second: ListingCandidate) -> ListingCandidate:
    deadlines = tuple(
        deadline
        for deadline in (first.listed_deadline, second.listed_deadline)
        if deadline is not None
    )
    return ListingCandidate(
        organization=first.organization,
        municipality=first.municipality,
        article_url=first.article_url,
        source_name=first.source_name,
        listed_deadline=max(deadlines) if deadlines else None,
        recent_publication_allowed=(
            first.recent_publication_allowed or second.recent_publication_allowed
        ),
    )


def scrape_contests(today: date | None = None) -> list[Contest]:
    current_day = today or date.today()
    sources = (
        ("PCI Concursos", lambda session: _pci_candidates(session, current_day)),
        (
            "PCI Concursos - últimas atualizações",
            lambda session: _pci_recent_candidates(session, current_day),
        ),
        ("Concursos no Brasil", _concursosnobrasil_candidates),
    )
    candidates: list[ListingCandidate] = []
    available_sources = 0

    with requests.Session() as session:
        for source_name, collect in sources:
            try:
                candidates.extend(collect(session))
            except (requests.RequestException, SourceLayoutError) as error:
                logging.error("Falha ao consultar %s: %s", source_name, error)
                continue
            available_sources += 1

        if available_sources == 0:
            raise RuntimeError("Nenhuma fonte de concursos pôde ser consultada.")

        candidates_by_url: dict[str, ListingCandidate] = {}
        for candidate in candidates:
            existing_candidate = candidates_by_url.get(candidate.article_url)
            candidates_by_url[candidate.article_url] = (
                _merge_candidates(existing_candidate, candidate)
                if existing_candidate
                else candidate
            )

        contests_by_key: dict[str, Contest] = {}
        for candidate in candidates_by_url.values():
            try:
                response = session.get(
                    candidate.article_url,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; ConcursoTIBot/1.0)"},
                    timeout=REQUEST_TIMEOUT,
                )
                response.raise_for_status()
            except requests.RequestException as error:
                logging.warning(
                    "Não foi possível verificar o artigo %s (%s): %s",
                    candidate.article_url,
                    candidate.source_name,
                    error,
                )
                continue

            contest = parse_article(candidate, response.content, current_day)
            if contest is None:
                continue
            existing = contests_by_key.get(contest.key)
            contests_by_key[contest.key] = (
                _merge_contests(existing, contest) if existing else contest
            )

    return list(contests_by_key.values())