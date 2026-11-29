"""
Módulo de Análise com Inteligência Artificial usando a SDK oficial google-genai.
Recebe o texto bruto real raspado do PCI Concursos e aplica a filtragem especializada.
FOCO 100% EXCLUSIVO: Feira de Santana (BA) • Vagas Atuais e Disponíveis.
REGRA ESTRITA:
- Aceita GEMINI_API_KEYS/API_KEYS com várias chaves ou GEMINI_API_KEY para compatibilidade.
- Sem chave configurada, ativa a contingência local (regex e palavras-chave)
  sem lançar exceção ou quebrar o fluxo do Telegram no GitHub Actions!
"""

import os
import re
import json
import logging
import time
import unicodedata
from typing import Dict, Any, List

logger = logging.getLogger("AiAnalyzer")

SYSTEM_INSTRUCTION = """
Você é um assistente especializado em recrutamento de TI e análise de editais de concursos públicos.
Seu foco é 100% EXCLUSIVO no município de FEIRA DE SANTANA (BA).

DIRETRIZES ESTRITAS:
1. Considere apenas oportunidades de TI validadas pelo coletor, com inscrição em andamento
   ou edital publicado nos últimos 30 dias e prazo futuro claramente informado.
2. Aceite Feira de Santana e cidades próximas indicadas nos dados recebidos; não invente
   cidades, cargos, prazos, salários nem editais.

3. ESTRUTURA DOS DADOS (PADRÃO MINIMALISTA):
   Para cada edital válido com inscrição aberta, retorne:
   - orgao: Nome do órgão com '(BA)' (ex: 'FESF-SUS - Fundação Estatal Saúde da Família (BA)')
   - vagas_cargo: Resumo no formato '{vagas} ({cargo})' (ex: '1 vaga (Operador de Sistemas / TI)')
   - salario: Valor exato identificado (ex: 'até R$ 12.010,20')
   - status: Situação da inscrição (ex: 'Inscrições até 03/03/2026', 'Prorrogado até 02/02/2026')
   - link_oficial: Link direto do edital no PCI Concursos ou portal oficial

4. Se não houver oportunidade válida nos dados, retorne has_relevant_it: false.
"""

IT_KEYWORDS = [
    "tecnologia da informação", "informática", "ciência da computação",
    "sistemas de informação", "desenvolvedor", "programador",
    "analista de sistemas", "suporte técnico", "redes de computadores",
    "infraestrutura", "banco de dados", "segurança da informação",
    "engenharia de software", "analista de ti", "técnico em informática",
    "técnico de ti", "devops",
]

FSA_ORGANS = [
    "uefs", "feira de santana", "pmfs",
    "prefeitura de feira", "câmara de feira", "camara de feira", "ifba",
]

NEARBY_MUNICIPALITIES = (
    "feira de santana", "agua fria", "amelia rodrigues", "anguera",
    "antonio cardoso", "aramari", "cabaceiras do paraguacu", "cachoeira",
    "conceicao da feira", "conceicao do jacuipe", "coracao de maria",
    "cruz das almas", "governador mangabeira", "ipecaeta", "irara",
    "muritiba", "ouricangas", "pedrao", "saubara", "santa barbara",
    "santanopolis", "santo amaro", "sao felix", "sao goncalo dos campos",
    "sao sebastiao do passe", "sapeacu", "tanquinho", "teodoro sampaio",
    "terra nova",
)


def get_api_keys() -> List[str]:
    keys: List[str] = []
    for variable in ("GEMINI_API_KEYS", "API_KEYS", "GEMINI_API_KEY"):
        configured = os.environ.get(variable, "")
        for value in re.split(r"[,;\n]", configured):
            key = value.strip().strip('"').strip("'")
            if key and key not in keys:
                keys.append(key)
    return keys


def normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def analyze_with_local_heuristics(raw_text: str) -> Dict[str, Any]:
    logger.info("Executando análise de contingência local (Filtro Heurístico Exclusivo Feira de Santana)...")

    if not raw_text:
        return {
            "has_relevant_it": False,
            "status_code_text": "Sem novidades relevantes hoje",
            "reason": "Nenhum edital ativo de Feira de Santana encontrado nas páginas monitoradas.",
            "contests": []
        }

    lines = raw_text.split("\n")
    found_contests: List[Dict[str, Any]] = []

    for line in lines:
        line_clean = line.strip()
        if not line_clean:
            continue

        line_lower = normalize_text(line_clean)

        orgao_m = re.search(r"ÓRGÃO:\s*([^|]+)", line_clean)
        vagas_cargo_m = re.search(r"VAGAS_CARGO:\s*([^|]+)", line_clean)
        salario_m = re.search(r"SALÁRIO:\s*([^|]+)", line_clean)
        status_m = re.search(r"STATUS:\s*([^|]+)", line_clean)
        detalhes_m = re.search(r"DETALHES:\s*([^|]+)", line_clean)
        link_m = re.search(r"LINK:\s*(https?://[^\s|]+)", line_clean)

        orgao_val = orgao_m.group(1).strip() if orgao_m else "Câmara de Feira de Santana"
        vagas_cargo_val = vagas_cargo_m.group(1).strip() if vagas_cargo_m else "Vagas em TI"
        salario_val = salario_m.group(1).strip() if salario_m else "Consultar Edital"
        status_val = status_m.group(1).strip() if status_m else "Inscrições Abertas"
        detalhes_val = detalhes_m.group(1).strip() if detalhes_m else line_clean
        link_val = link_m.group(1).strip() if link_m else "https://www.pciconcursos.com.br/concursos/ba/feira-de-santana"

        if not any(city in line_lower for city in NEARBY_MUNICIPALITIES):
            continue

        status_l = status_val.lower()
        if any(x in status_l for x in ["suspenso", "cancelado", "encerrado", "expirado"]):
            continue

        has_direct_it = any(kw in line_lower for kw in IT_KEYWORDS)
        has_varios_cargos = (
            ("vários cargos" in line_lower or "diversos cargos" in line_lower or "cadastro reserva" in line_lower)
            and any(org in line_lower for org in FSA_ORGANS)
        )

        if has_direct_it or has_varios_cargos:
            if not orgao_val.endswith("(BA)"):
                orgao_formatado = f"{orgao_val} (BA)"
            else:
                orgao_formatado = orgao_val

            found_contests.append({
                "orgao": orgao_formatado,
                "vagas_cargo": vagas_cargo_val,
                "cargo": vagas_cargo_val,
                "salario": salario_val,
                "status": status_val,
                "data_limite": status_val,
                "link_oficial": link_val,
                "detalhes": detalhes_val[:150],
                "localidade": "Feira de Santana - BA",
                "is_feira_de_santana": True,
            })

    has_it = len(found_contests) > 0
    return {
        "has_relevant_it": has_it,
        "status_code_text": f"Oportunidades em Feira de Santana ({len(found_contests)})" if has_it else "Sem novidades relevantes hoje",
        "reason": (
            f"Identificado(s) {len(found_contests)} certame(s) ativo(s) com oportunidades em Feira de Santana."
            if has_it else
            "Varredura concluída. Nenhum edital ativo de TI em Feira de Santana (BA) foi identificado no momento."
        ),
        "contests": found_contests
    }


def analyze_contests_text(raw_text: str) -> Dict[str, Any]:
    if not raw_text or len(raw_text.strip()) < 15:
        logger.info("Nenhum edital ativo de Feira de Santana presente para análise.")
        return {
            "has_relevant_it": False,
            "status_code_text": "Sem novidades relevantes hoje",
            "reason": "Nenhum edital ativo de Feira de Santana foi localizado nos portais hoje.",
            "contests": []
        }

    api_keys = get_api_keys()

    if not api_keys:
        logger.info("Executando análise com o filtro heurístico de contingência local.")
        return analyze_with_local_heuristics(raw_text)

    try:
        from google import genai
        from google.genai import types

        prompt = f"""
        Você é um assistente especializado em recrutamento de TI e análise de editais de concursos públicos.
        Considere Feira de Santana e as cidades próximas mencionadas explicitamente nos dados.
        
        DIRETRIZES:
        1. Os dados já foram filtrados pelo coletor. Não acrescente oportunidades nem altere
           municípios, cargos, prazos ou links fornecidos.
        2. Descarte apenas oportunidades explicitamente suspensas, canceladas ou vencidas.
        3. Para cada edital válido, extraia no padrão minimalista:
           - orgao: Nome com (BA) (ex: 'Câmara de Feira de Santana (BA)')
           - vagas_cargo: ex: '28 vagas (Vários Cargos / TI)'
           - salario: ex: 'R$ 2.025,20'
           - status: preserve o prazo de inscrição recebido
           - link_oficial: preserve exatamente a URL recebida
        
        Texto raspado:
        {raw_text[:35000]}
        """

        candidate_models = ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-2.0-flash-lite"]
        response_text = None

        for key_index, api_key in enumerate(api_keys, start=1):
            client = genai.Client(api_key=api_key)
            for model_name in candidate_models:
                for attempt in range(2):
                    try:
                        logger.info(
                            "Consultando Google Gemini (chave %d/%d, modelo %s, tentativa %d)...",
                            key_index,
                            len(api_keys),
                            model_name,
                            attempt + 1,
                        )
                        response = client.models.generate_content(
                            model=model_name,
                            contents=prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=SYSTEM_INSTRUCTION,
                                temperature=0.1,
                                response_mime_type="application/json",
                                response_schema={
                                    "type": "OBJECT",
                                    "properties": {
                                        "has_relevant_it": {"type": "BOOLEAN"},
                                        "status_code_text": {"type": "STRING"},
                                        "reason": {"type": "STRING"},
                                        "contests": {
                                            "type": "ARRAY",
                                            "items": {
                                                "type": "OBJECT",
                                                "properties": {
                                                    "orgao": {"type": "STRING"},
                                                    "vagas_cargo": {"type": "STRING"},
                                                    "salario": {"type": "STRING"},
                                                    "status": {"type": "STRING"},
                                                    "link_oficial": {"type": "STRING"}
                                                },
                                                "required": ["orgao", "vagas_cargo", "salario", "status", "link_oficial"]
                                            }
                                        }
                                    },
                                    "required": ["has_relevant_it", "status_code_text", "contests"]
                                }
                            ),
                        )
                        if response and response.text:
                            response_text = response.text
                            break
                    except Exception as err:
                        err_str = str(err)
                        logger.warning("Aviso no modelo %s: %s", model_name, err_str)
                        if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str:
                            time.sleep(2)
                        else:
                            break
                if response_text:
                    break
            if response_text:
                break

        if response_text:
            data = json.loads(response_text)
            filtered_contests = data.get("contests", [])
            data["contests"] = filtered_contests
            data["has_relevant_it"] = len(filtered_contests) > 0
            logger.info("Análise Gemini concluída: has_relevant_it=%s | Vagas=%d", data.get("has_relevant_it"), len(filtered_contests))
            return data

    except Exception as exc:
        logger.error(f"Erro na chamada do Gemini: {exc}. Recorrendo à contingência local.")

    return analyze_with_local_heuristics(raw_text)
