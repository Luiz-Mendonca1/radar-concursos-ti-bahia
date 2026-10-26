"""
Módulo de Análise com Inteligência Artificial usando a SDK oficial google-genai.
Recebe o texto bruto real raspado do PCI Concursos e aplica a filtragem especializada.
REGRA ESTRITA:
- Se GEMINI_API_KEY estiver configurada: utiliza os modelos mais recentes do Gemini com structured JSON.
- Se GEMINI_API_KEY NÃO estiver configurada: ativa automaticamente a contingência local (regex e palavras-chave)
  sem lançar exceção ou quebrar o fluxo do Telegram no GitHub Actions!
"""

import os
import re
import json
import logging
import time
from typing import Dict, Any, List

logger = logging.getLogger("AiAnalyzer")

SYSTEM_INSTRUCTION = """
Você é um assistente especializado em recrutamento de TI e análise de editais de concursos públicos.
Analise o texto abaixo extraído do portal de concursos da Bahia com foco prioritário em Feira de Santana e Bahia.

ATENÇÃO ESPECIAL AOS REQUISITOS:
1. SEPARAÇÃO RIGOROSA: Separe os editais entre "Feira de Santana" (is_feira_de_santana: true) e "Bahia" (demais municípios, is_feira_de_santana: false).
2. IDENTIFICAÇÃO DO SALÁRIO: Se o anúncio ou detalhes mencionarem cifras monetárias (ex: "R$ 1.412,00 a R$ 4.500,00", "até R$ 8.940,00"), preencha o campo "salario" com o valor monetário exato encontrado.
3. EDITAIS "VÁRIOS CARGOS": Editais em Universidades ou Prefeituras frequentemente contêm vagas de TI escondidas. Não descarte levianamente.
4. Identifique oportunidades na Bahia em Tecnologia da Informação (TI, Suporte, Infraestrutura, Redes, Desenvolvimento, Dados).

Para cada vaga encontrada, retorne:
- Órgão, Cargo, Requisitos, Salário, Data Limite, Link oficial, Localidade, is_feira_de_santana (boolean).

Se não houver absolutamente nenhuma vaga ou indício relevante de TI, responda apenas: "Sem novidades relevantes hoje."
"""

IT_KEYWORDS = [
    "tecnologia da informação", "informática", "ciência da computação",
    "sistemas de informação", "desenvolvedor", "programador",
    "analista de sistemas", "suporte técnico", "redes de computadores",
    "infraestrutura", "banco de dados", "segurança da informação",
    "engenharia de software", "analista de ti", "técnico em informática",
    "técnico de ti", "devops",
]

BIG_ORGANS = [
    "uefs", "ufba", "ufrb", "uneb", "ifba", "ifbaiano",
    "feira de santana", "prefeitura", "saeb", "tjba", "mpba",
    "dpeb", "embasa", "prodeb",
]


def analyze_with_local_heuristics(raw_text: str) -> Dict[str, Any]:
    logger.info("Executando análise de contingência local (Filtro Heurístico por Palavras-Chave)...")

    if not raw_text:
        return {
            "has_relevant_it": False,
            "status_code_text": "Sem novidades relevantes hoje",
            "reason": "Nenhum edital ativo encontrado nas páginas monitoradas.",
            "contests": []
        }

    lines = raw_text.split("\n")
    found_contests: List[Dict[str, Any]] = []

    for line in lines:
        line_clean = line.strip()
        if not line_clean:
            continue

        line_lower = line_clean.lower()
        has_direct_it = any(kw in line_lower for kw in IT_KEYWORDS)
        has_varios_cargos = (
            ("vários cargos" in line_lower or "diversos cargos" in line_lower or "cadastro reserva" in line_lower)
            and any(org in line_lower for org in BIG_ORGANS)
        )

        if has_direct_it or has_varios_cargos:
            is_fsa = "feira de santana" in line_lower or "uefs" in line_lower or "pmfs" in line_lower

            orgao_m = re.search(r"ÓRGÃO:\s*([^|]+)", line_clean)
            detalhes_m = re.search(r"DETALHES:\s*([^|]+)", line_clean)
            salario_m = re.search(r"SALÁRIO IDENTIFICADO:\s*([^|]+)", line_clean)
            link_m = re.search(r"LINK:\s*(https?://[^\s|]+)", line_clean)

            orgao = orgao_m.group(1).strip() if orgao_m else "Órgão Oficial"
            detalhes = detalhes_m.group(1).strip() if detalhes_m else line_clean
            salario = salario_m.group(1).strip() if salario_m else "Consultar Edital"
            link = link_m.group(1).strip() if link_m else "https://www.pciconcursos.com.br/concursos/ba/"

            cargo = "Oportunidade de TI / Informática" if has_direct_it else "Edital Vários Cargos (Verificar Anexos de TI)"

            found_contests.append({
                "orgao": orgao,
                "cargo": cargo,
                "requisitos": detalhes[:150],
                "salario": salario,
                "data_limite": "Consultar Edital",
                "link_oficial": link,
                "localidade": "Feira de Santana - BA" if is_fsa else "Bahia (Demais Municípios)",
                "is_feira_de_santana": is_fsa,
                "is_varios_cargos_lead": has_varios_cargos and not has_direct_it
            })

    has_it = len(found_contests) > 0
    return {
        "has_relevant_it": has_it,
        "status_code_text": f"Oportunidades Identificadas ({len(found_contests)})" if has_it else "Sem novidades relevantes hoje",
        "reason": (
            f"Filtro local identificou {len(found_contests)} certame(s) com termos de TI."
            if has_it else
            "Varredura concluída. Nenhum edital ativo de TI ou de grande porte com indício foi identificado."
        ),
        "contests": found_contests
    }


def analyze_contests_text(raw_text: str) -> Dict[str, Any]:
    if not raw_text or len(raw_text.strip()) < 20:
        logger.warning("Texto de entrada vazio ou insuficiente.")
        return {
            "has_relevant_it": False,
            "status_code_text": "Sem novidades relevantes hoje",
            "reason": "Nenhum dado bruto foi coletado dos portais hoje.",
            "contests": []
        }

    raw_key = os.environ.get("GEMINI_API_KEY", "")
    api_key = raw_key.strip().strip('"').strip("'")

    if not api_key:
        logger.warning("⚠️ GEMINI_API_KEY não foi configurada nos Secrets do GitHub.")
        logger.info("Ativando análise inteligente de contingência local para que o Telegram receba a notificação normalmente.")
        return analyze_with_local_heuristics(raw_text)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)

        prompt = f"""
        Você é um assistente especializado em recrutamento de TI e análise de editais de concursos públicos.
        Analise o texto abaixo extraído do portal de concursos da Bahia:
        {raw_text[:35000]}
        """

        candidate_models = ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-2.0-flash-lite"]
        response_text = None

        for model_name in candidate_models:
            for attempt in range(2):
                try:
                    logger.info(f"Consultando Google Gemini ({model_name}, tentativa {attempt + 1})...")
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
                                                "cargo": {"type": "STRING"},
                                                "requisitos": {"type": "STRING"},
                                                "salario": {"type": "STRING"},
                                                "data_limite": {"type": "STRING"},
                                                "link_oficial": {"type": "STRING"},
                                                "localidade": {"type": "STRING"},
                                                "is_feira_de_santana": {"type": "BOOLEAN"},
                                                "is_varios_cargos_lead": {"type": "BOOLEAN"}
                                            },
                                            "required": ["orgao", "cargo", "salario", "link_oficial", "localidade", "is_feira_de_santana"]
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
                    logger.warning(f"Aviso no modelo {model_name}: {err_str}")
                    if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str:
                        time.sleep(2)
                    else:
                        break
            if response_text:
                break

        if response_text:
            data = json.loads(response_text)
            logger.info(f"Análise Gemini concluída: has_relevant_it={data.get('has_relevant_it')} | Vagas={len(data.get('contests', []))}")
            return data

    except Exception as exc:
        logger.error(f"Erro na chamada do Gemini: {exc}. Recorrendo à contingência local.")

    return analyze_with_local_heuristics(raw_text)
