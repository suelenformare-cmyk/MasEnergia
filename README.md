# Minha rotina

Lembretes de dieta, suplementos, remédios e treino para o iPhone, e um app de acompanhamento.

- `scripts/gerar.py`: lê `dados/rotina.json` e gera `dist/minha-rotina.ics` (lembretes para o app Calendário) e `dist/index.html` (o app).
- `app/template.html`: o app (checklist do dia, água, peso, cargas do treino, cardápio, substituições).
- `dados/` e `dist/` ficam fora do Git enquanto o repositório for público, porque contêm dados de saúde.

Para atualizar depois de mudar o plano: edite `dados/rotina.json` e rode `python3 scripts/gerar.py`.
