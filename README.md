# 🚀 Radar Automático de Concursos de TI — Exclusivo Feira de Santana (BA)

> **Projeto Comunitário 100% Gratuito (Custo Zero / R$ 0,00)**  
> Varredura diária nos portais de editais de **Feira de Santana (BA)** (PMFS, UEFS, IFBA Campus Feira, Diário Oficial e PCI Concursos), análise inteligente com **Google Gemini** e alertas automáticos via **Telegram** em padrão minimalista.

---

## 📌 Padrão Minimalista das Notificações no Telegram

As mensagens são entregues de forma enxuta e direta:

```text
📌 Câmara de Feira de Santana (BA)
• Vagas/Cargo: 28 vagas (Vários Cargos / TI)
• Salário / Status: R$ 2.025,20 • Suspenso
🔗 Ver Edital Completo

🤖 Monitoramento Automático • Feira de Santana (BA)
```

---

## 🔑 Onde Obter a Chave Gratuita do Gemini (GEMINI_API_KEY)
1. Acesse: **https://aistudio.google.com/app/apikey**
2. Faça login com sua Conta Google.
3. Clique no botão azul **"Create API key"** (Criar chave de API).
4. Copie a chave gerada (iniciada por `AIzaSy...`). É 100% gratuita, sem necessidade de cartão de crédito.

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

Adicione os 3 segredos:
1. `GEMINI_API_KEY`: Sua chave gratuita de https://aistudio.google.com/app/apikey
2. `TELEGRAM_BOT_TOKEN`: O token que você recebeu do `@BotFather`.
3. `TELEGRAM_CHAT_ID`: O ID do seu chat pessoal (`6848657150`) ou o `@nome_do_canal` público.

### 3. Pronto! O Workflow Rodará Sozinho
O arquivo `.github/workflows/daily_radar.yml` está configurado com o agendamento:
```yaml
schedule:
  - cron: '0 10 * * *' # 10:00 UTC = 07:00 da manhã (Horário de Brasília/Bahia)
```
Você também pode disparar manualmente a qualquer momento na aba **Actions** > **Radar Diário de Concursos TI - Exclusivo Feira de Santana (BA)** > **Run workflow**.
