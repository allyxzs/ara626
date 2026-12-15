# ARA 626 — Migração de Contas

![Demonstração da Migração de Contas](assets/demo.gif)

<img src="assets/logo.svg" width="96" align="left" alt="Logo do ARA 626">

**Troque de serviço levando seus dados, mala a mala.**

Mudar de provedor assusta porque ninguém sabe exatamente o que tem na
conta antiga nem o que o destino aceita. O ARA 626 lê as **exportações
que você já baixou** (contatos `.vcf`, agenda `.ics`, CSV, JSON, favoritos
HTML, e-mails `.mbox`), monta o inventário, aponta duplicados e conflitos
e carimba o **plano de mudança**: o que embarca direto, o que precisa
converter, o que só vai à mão e o que o destino não recebe.

> **Nada sai da sua máquina.** Não há login, token nem conexão com serviço
> algum — nem na demo, nem nos testes. A mudança de verdade continua sendo
> exportar de um lado e importar do outro; aqui você confere tudo antes.
> Senhas, quando aparecem numa exportação, só são mostradas mascaradas
> (`••••1234`) e nunca entram no pacote gerado.

![Estação de embarque do ARA 626](assets/print.png)

## O que ele faz

- **Inventário real** de 6 formatos de exportação, com categoria, título,
  detalhe, tamanho e SHA-256 de cada item.
- **Duplicados** (mesmo conteúdo) e **conflitos** (mesmo nome, conteúdo
  diferente — ex.: dois “João Pereira” com e-mails distintos).
- **Plano por mala**: para cada categoria, `direto`, `converter`,
  `manual` (senhas) ou `sem-suporte` no destino, com a nota do porquê.
- **Catálogo de destinos**: Google, Proton, Microsoft 365, iCloud,
  Nextcloud e arquivo local — e o que cada um importa, em qual formato.
- **Pacote da mudança**: manifesto JSON determinístico (sem carimbo de
  tempo, segredos mascarados) para conferir a importação item a item.
- **Estimativa honesta** de transferência: 0,2 s por item + 5 MB/s.

## Exemplos reais (demo offline, valores conferidos)

Embarque de demonstração **Google → Proton**, com exportações embutidas:

- Inventário: **17 itens, 16 únicos, 1 duplicado** (Maria Silva),
  **2 em conflito** (João Pereira), **1.055 bytes**.
- Malas: contatos 4 (vcf → **direto**), agenda 3 (ics → **direto**),
  favoritos 4 (html → **sem-suporte**), notas 3 (json → **sem-suporte**),
  senhas 2 (**manual**, mascaradas `••••9876` e `••••5432`).
- Plano: **7 direto · 2 manual · 7 sem-suporte**, ~**3,2 s** de
  transferência estimada.
- Contatos em CSV para o Proton viram **converter** (ele só importa vcf) —
  é o tipo de surpresa que o plano mostra antes da mudança.

![Gráfico das malas da demo](assets/grafico.svg)

## Como rodar

Só Python 3.10+ da biblioteca padrão — nenhuma dependência.

```bash
./bin/ara626 demo                                   # embarque de demonstração
./bin/ara626 servicos                               # destinos e formatos aceitos
./bin/ara626 inventario exemplo/contatos.vcf exemplo/agenda.ics
./bin/ara626 plano --de google --para proton exemplo/contatos.vcf exemplo/agenda.ics exemplo/favoritos.html
./bin/ara626 empacotar --de google --para nextcloud --saida pacote.json exemplo/notas.json
./bin/ara626 grafico                                # regrava assets/grafico.svg
./bin/ara626 serve                                  # http://127.0.0.1:6260
```

Sem arquivos, `plano`/`empacotar` usam o inventário da demo (simulação
local, rotulada como tal).

## Interface web

Em `http://127.0.0.1:6260` (só localhost) fica a **estação de embarque**:
quadro de partidas com a rota e o resumo, trilho, e as malas etiquetadas
por categoria na plataforma — clicar numa mala abre o bilhete com os itens
e a nota do plano. Embaixo, escolha origem/destino e carimbe um novo plano.

## API JSON

| Rota | O que faz |
|---|---|
| `GET /api/health` | saúde do agente |
| `GET /api/demo` | demo offline determinística |
| `GET /api/servicos` | catálogo de destinos |
| `POST /api/plano` `{"de":"google","para":"proton"}` | plano (demo ou `arquivos:[{nome,conteudo}]`) |
| `POST /api/inventario` `{"arquivos":[{nome,conteudo}]}` | inventário das exportações |

Respostas 200/400/404/405 conforme o caso.

## Testes

```bash
make test   # ou: python3 -m unittest discover -s tests -v
```

19 testes, todos offline: os 6 parsers, mascaramento (o segredo não aparece
em nenhuma saída), duplicados/conflitos, plano direto/converter/manual/
sem-suporte, pacote determinístico, gráfico byte a byte e o servidor HTTP
real (200/400/404). O CI roda em ubuntu-24.04 e confere o `grafico.svg`
byte a byte.

## Estrutura

```
bin/ara626               lançador
src/migracao/
  core.py                parsers, inventário, plano, pacote, demo, gráfico
  server.py              HTTP só em 127.0.0.1:6260
  web.py                 a estação de embarque (HTML/CSS/JS à mão)
  cli.py                 demo/servicos/inventario/plano/empacotar/grafico/serve
exemplo/                 exportações de exemplo (vcf/ics/csv/json/html/mbox)
tests/                   testes offline
tools/make_assets.py     gera print.png e demo.gif da demo real
assets/                  logo, demo.gif, print.png, grafico.svg
```

## Limitações honestas

- Ele **não** entra nas suas contas nem transfere nada: prepara inventário,
  plano e pacote; exportar/importar é com você, nos serviços.
- O catálogo de formatos aceitos é um retrato simplificado e pode mudar —
  confira a página de importação do destino antes de apagar a origem.
- Arquivos acima de 2 MB por exportação são recusados no inventário.

## Licença

MIT — veja [LICENSE](LICENSE). Copyright (c) 2026 allyxzs.
