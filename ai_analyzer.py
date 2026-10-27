"""
Módulo de Análise com Inteligência Artificial usando a SDK oficial google-genai.
Recebe o texto bruto real raspado do PCI Concursos e aplica a filtragem especializada.
FOCO 100% EXCLUSIVO: Feira de Santana (BA) • Vagas Atuais e Disponíveis.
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
Seu foco é 100% EXCLUSIVO no município de FEIRA DE SANTANA (BA).

DIRETRIZES ESTRITAS:
1. APENAS INFORMAÇÕES ATUAIS COM INSCRIÇÃO ABERTA:
   - Descarte qualquer concurso com inscrições encerradas ou expiradas em datas/anos anteriores (2024, 2025).
   - Descarte certames suspensos (ex: Câmara de Feira de Santana está suspensa, logo não possui inscrição aberta).
   - Aceite APENAS certames que estejam atualmente abertos e recebendo inscrições na área de Tecnologia da Informação em Feira de Santana.

2. ESCOPO MUNICIPAL EXCLUSIVO:
   - Extraia apenas certames de Feira de Santana (BA) (ex: Prefeitura Municipal de Feira de Santana - PMFS, FESF-SUS em Feira, UEFS, IFBA Campus Feira).
   - Descarte sumariamente qualquer concurso de outros municípios.

3. ESTRUTURA DOS DADOS (PADRÃO MINIMALISTA):
   Para cada edital válido com inscrição aberta, retorne:
   - orgao: Nome do órgão com '(BA)' (ex: 'FESF-SUS - Fundação Estatal Saúde da Família (BA)')
   - vagas_cargo: Resumo no formato '{vagas} ({cargo})' (ex: '1 vaga (Operador de Sistemas / TI)')
   - salario: Valor exato identificado (ex: 'até R$ 12.010,20')
   - status: Situação da inscrição (ex: 'Inscrições até 03/03/2026', 'Prorrogado até 02/02/2026')
   - link_oficial: Link direto do edital no PCI Concursos ou portal oficial

4. Se não houver absolutamente nenhuma oportunidade de TI com inscrição aberta em Feira de Santana no momento, retorne has_relevant_it: false e status_code_text: "Sem novidades relevantes hoje".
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

        line_lower = line_clean.lower()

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

        is_fsa = (
            "feira de santana" in line_lower
            or "uefs" in line_lower
            or "pmfs" in line_lower
            or "câmara" in line_lower
            or "camara" in line_lower
            or "feira" in line_lower
        )
        if not is_fsa:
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

    raw_key = os.environ.get("GEMINI_API_KEY", "")
    api_key = raw_key.strip().strip('"').strip("'")

    if not api_key:
        logger.info("Executando análise com o filtro heurístico de contingência local.")
        return analyze_with_local_heuristics(raw_text)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)

        prompt = f"""
        Você é um assistente especializado em recrutamento de TI e análise de editais de concursos públicos.
        Seu foco é 100% EXCLUSIVO no município de FEIRA DE SANTANA (BA).
        
        DIRETRIZES:
        1. Analise APENAS editais ATUAIS e VÁLIDOS em Feira de Santana (Câmara de Feira de Santana, UEFS, PMFS, IFBA Campus Feira).
        2. Descarte qualquer certame de outros municípios da Bahia ou concursos com prazo já expirado no passado.
        3. Para cada edital válido, extraia no padrão minimalista:
           - orgao: Nome com (BA) (ex: 'Câmara de Feira de Santana (BA)')
           - vagas_cargo: ex: '28 vagas (Vários Cargos / TI)'
           - salario: ex: 'R$ 2.025,20'
           - status: ex: 'Suspenso', 'Inscrições até DD/MM/AAAA', 'Previsto'
           - link_oficial: link direto do edital
        
        Texto raspado:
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
                    logger.warning(f"Aviso no modelo {model_name}: {err_str}")
                    if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str:
                        time.sleep(2)
                    else:
                        break
            if response_text:
                break

        if response_text:
            data = json.loads(response_text)
            filtered_contests = data.get("contests", [])
            data["contests"] = filtered_contests
            data["has_relevant_it"] = len(filtered_contests) > 0
            logger.info(f"Análise Gemini concluída para Feira de Santana: has_relevant_it={data.get('has_relevant_it')} | Vagas={len(filtered_contests)}")
            return data

    except Exception as exc:
        logger.error(f"Erro na chamada do Gemini: {exc}. Recorrendo à contingência local.")

    return analyze_with_local_heuristics(raw_text)
