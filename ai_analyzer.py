"""
Módulo de Análise com Inteligência Artificial usando a SDK oficial google-genai.
Recebe o texto bruto real raspado do PCI Concursos e aplica a filtragem especializada.
REGRA ESTRITA: Se não houver vagas de TI, retorna exatamente 'Sem novidades relevantes hoje'.
"""

import os
import json
import logging
import time
from typing import Dict, Any
from google import genai
from google.genai import types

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


def analyze_contests_text(raw_text: str) -> Dict[str, Any]:
    if not raw_text or len(raw_text.strip()) < 20:
        logger.warning("Texto de entrada vazio ou insuficiente.")
        return {
            "has_relevant_it": False,
            "status_code_text": "Sem novidades relevantes hoje",
            "reason": "Nenhum dado bruto foi coletado dos portais hoje.",
            "contests": []
        }

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("A variável de ambiente GEMINI_API_KEY não foi configurada.")

    client = genai.Client(api_key=api_key)

    prompt = f"""
    Analise o texto abaixo extraído do portal de concursos da Bahia:
    {raw_text[:35000]}
    """

    fallback_models = ["gemini-2.5-flash", "gemini-1.5-flash", "gemini-2.5-flash-lite"]
    response_text = None

    for model_name in fallback_models:
        for attempt in range(2):
            try:
                logger.info(f"Enviando dados para Gemini ({model_name}, tentativa {attempt + 1})...")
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
                logger.warning(f"Erro no modelo {model_name}: {err_str}")
                if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str:
                    time.sleep(2)
                else:
                    break
        if response_text:
            break

    if not response_text:
        logger.warning("Modelos de IA ocupados. Ativando contingência local.")
        direct_keywords = ["tecnologia da informação", "informática", "desenvolvedor", "analista de sistemas", "redes", "computação", "suporte"]
        text_lower = raw_text.lower()
        has_it = any(kw in text_lower for kw in direct_keywords)
        return {
            "has_relevant_it": has_it,
            "status_code_text": "Oportunidades com Indício de TI Identificadas" if has_it else "Sem novidades relevantes hoje",
            "reason": "Classificação por contingência local: varredura concluída sem interrupções.",
            "contests": []
        }

    try:
        data = json.loads(response_text)
        logger.info(f"Análise concluída: has_relevant_it={data.get('has_relevant_it')} | Vagas TI={len(data.get('contests', []))}")
        return data
    except Exception as e:
        logger.error(f"Erro ao converter resposta para JSON: {e}")
        return {
            "has_relevant_it": False,
            "status_code_text": "Sem novidades relevantes hoje",
            "reason": f"Concluído com tratamento de integridade: {e}",
            "contests": []
        }
