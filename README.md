# Radar Automático de Concursos de TI — Bahia & Feira de Santana

> **Projeto Comunitário 100% Gratuito (Custo Zero / R$ 0,00)**  
> Varredura diária nos portais de editais (PCI Concursos Bahia, Feira de Santana e Diário Oficial), análise inteligente com **Google Gemini** e alertas automáticos via **Telegram**.

---

## Como Funciona o "Custo Zero" (R$ 0,00) Para Uso Comunitário

Este projeto foi desenhado para operar **eternamente sem gerar nenhuma fatura ou custo de hospedagem**:

| Componente | Ferramenta Utilizada | Custo | Limite Gratuito |
| :--- | :--- | :---: | :--- |
| **Execução Automática (Cron)** | **GitHub Actions** | **R$ 0,00** | Ilimitado para repositórios públicos (ou 2.000 min/mês em privados; este robô gasta ~30 min/mês) |
| **Inteligência Artificial** | **Google Gemini (AI Studio)** | **R$ 0,00** | Até 1.500 requisições/dia gratuitas (o robô consome apenas 1 a 2 requisições/dia) |
| **Distribuição Comunitária** | **Telegram Public Channel** | **R$ 0,00** | Sem limite de inscritos! Milhares de pessoas recebem o alerta simultâneo |
| **Código & Licença** | **MIT Open-Source** | **R$ 0,00** | Livre para uso pessoal, público, acadêmico e governamental |

---

## Como Compartilhar com a Comunidade (Canal Público no Telegram)

Para que qualquer pessoa em Feira de Santana e na Bahia possa receber os alertas sem que você precise cadastrar um por um:

1. **Crie um Canal Público no Telegram:**
   - No app do Telegram, clique em **Novo Canal** (ex: `Concursos TI - Bahia`).
   - Defina um link público (ex: `t.me/concursosti_bahia`).
2. **Adicione o Bot como Administrador:**
   - Adicione o seu bot (`@seu_bot_aqui`) como **Administrador** do canal com permissão de "Postar Mensagens".
3. **Configure o Chat ID do Canal:**
   - No GitHub Actions, defina o segredo `TELEGRAM_CHAT_ID` com o arroba do canal (ex: `@concursosti_bahia`).
4. **Divulgue o link:**
   - Qualquer estudante, grupo de faculdade (UEFS, IFBA, etc.) ou cidadão pode entrar no canal pelo link e receber os alertas todos os dias às 07:00 da manhã!
