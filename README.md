# 🚀 Radar Automático de Concursos de TI — Feira de Santana e Região (BA)

> **Projeto Comunitário 100% Gratuito (Custo Zero / R$ 0,00)**  
> Varredura diária nos portais de concursos da Bahia, com foco em **Feira de Santana e municípios próximos**, análise opcional com **Google Gemini** e alertas automáticos via **Telegram** em padrão minimalista.

---

## 📌 Padrão Minimalista das Notificações no Telegram

As mensagens são entregues de forma enxuta e direta:

```text
📌 Câmara de Feira de Santana (BA)
• Vagas/Cargo: 28 vagas (Vários Cargos / TI)
• Salário / Status: R$ 2.025,20 • Suspenso
🔗 Ver Edital Completo

🤖 Monitoramento Automático • Feira de Santana e Região (BA)
```

---

## 🔑 Chaves do Google Gemini
1. Acesse: **https://aistudio.google.com/app/apikey**
2. Faça login com sua Conta Google.
3. Clique no botão azul **"Create API key"** (Criar chave de API).
4. Copie a chave gerada (iniciada por `AIzaSy...`). O projeto aceita várias chaves separadas por vírgula em `API_KEYS` ou `GEMINI_API_KEYS`; também mantém compatibilidade com `GEMINI_API_KEY`. Ao usar várias, tenta a próxima quando uma falha. Sem chave Gemini, aplica o filtro local.

Para executar localmente, copie `.env.example` para `.env` e preencha `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID`. Preserve o banco `data/radar.sqlite3` entre execuções para evitar alertas repetidos.

---

## 💡 Como Funciona o "Custo Zero" (R$ 0,00) Para Uso Comunitário

Este projeto foi desenhado para operar **eternamente sem gerar nenhuma fatura ou custo de hospedagem**:

| Componente | Ferramenta Utilizada | Custo | Limite Gratuito |
| :--- | :--- | :---: | :--- |
| **Execução Automática (Cron)** | **GitHub Actions** | **R$ 0,00** | Ilimitado para repositórios públicos (ou 2.000 min/mês em privados; este robô gasta ~30 min/mês) |
| **Inteligência Artificial** | **Google Gemini (AI Studio)** | **R$ 0,00** | Até 1.500 requisições/dia gratuitas (o robô consome apenas 1 a 2 requisições/dia) |
| **Distribuição Comunitária** | **Telegram Public Channel** | **R$ 0,00** | Sem limite de inscritos! Milhares de pessoas recebem o alerta simultâneo |
| **Código & Licença** | **MIT Open-Source** | **R$ 0,00** | Livre para uso pessoal, público, acadêmico e governamental |

---

## 🛠️ Passo a Passo para Ativar no GitHub Actions (3 Minutos)

### 1. Criar o Repositório no GitHub
Envie estes arquivos para um novo repositório no seu GitHub (pode ser Público ou Privado).

### 2. Cadastrar as Credenciais (GitHub Secrets)
No seu repositório no GitHub, acesse:
**Settings** > **Secrets and variables** > **Actions** > **New repository secret**

Adicione os segredos:
1. `API_KEYS`: Uma ou mais chaves gratuitas separadas por vírgula. `GEMINI_API_KEYS` e `GEMINI_API_KEY` também são aceitas.
2. `TELEGRAM_BOT_TOKEN`: O token que você recebeu do `@BotFather`.
3. `TELEGRAM_CHAT_ID`: O ID do seu chat pessoal (`6848657150`) ou o `@nome_do_canal` público.

### 3. Pronto! O Workflow Rodará Sozinho
O arquivo `.github/workflows/daily_radar.yml` está configurado com o agendamento:
```yaml
schedule:
  - cron: '0 10 * * *' # 10:00 UTC = 07:00 da manhã (Horário de Brasília/Bahia)
```
O coletor notifica somente cargos explicitamente relacionados a TI, em Feira de Santana e municípios cujas sedes ficam a aproximadamente 50 km em linha reta, com prazo futuro confirmado. Não envia mensagens nos dias sem oportunidades válidas e persiste os concursos já enviados no cache do workflow.

Você também pode disparar manualmente a qualquer momento na aba **Actions** > **Radar Diário de Concursos TI - Exclusivo Feira de Santana (BA)** > **Run workflow**.
