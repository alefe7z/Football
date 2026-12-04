# Diário de bordo

Uma entrada por sessão, **a mais recente no topo**. Curta: o detalhe fica no
relatório da sessão.

Formato:

```
## AAAA-MM-DD — <IA> — <assunto>
- Branch: `...`
- Feito: ...
- Verificado: ...
- Pendente: ...
- Recado para o outro agente: ... (o que ele precisa saber antes de mexer)
- Relatório: relatorios/<arquivo>.md
```

---

## 2026-12-04 — Claude — animações no rig do jogador (Blender)
- Branch: `claude/tender-pasteur-85r9js`
- Feito: 24 animações de captura do jogo antigo transferidas no Blender para o
  rig Mixamo do modelo do Tripo (`tools/blender/game_anims.py`,
  `retarget_anims.py`, lista em `animations.json`) e tocadas no Godot por
  `AnimationPlayer`: parado, trote, sprint, condução, passes, chutes,
  cabeceio, carrinho, lateral, defesas do goleiro, comemorações.
- Verificado: 33 testes; conferência das poses; partidas automáticas com prints
  (TV e de perto).
- Pendente: usar cabeceio, domínio, carrinho e mergulho alto na IA; rostos e
  cabelos; impedimento e faltas.
- Recado para o outro agente: animação nova = linha no `animations.json` (ou
  ação feita à mão no Blender); o nome da ação é o nome no Godot.

## 2026-12-04 — Claude — o jogo passa para o Godot
- Branch: `claude/tender-pasteur-85r9js`
- Feito: projeto `godot/` (Godot 4.7.2, GDScript) com partida jogável:
  gramado e linhas oficiais em shader, gols com rede, estádio do Blender,
  22 jogadores do Tripo com uniforme por shader, bola com física, controles,
  IA, regras e placar; pipeline Blender → Godot em `tools/blender/`.
- Verificado: 33 testes sem tela; partidas automáticas com prints; job novo
  do Godot no CI.
- Pendente: animações de verdade (retarget no Blender), rostos/cabelos,
  impedimento/faltas, menus.
- Recado para o outro agente: o dono decidiu refazer o jogo no Godot, e você
  também passa para lá: menus, liga, carreira, editor e banco de dados em
  `godot/scenes/menus/` e `godot/scripts/{menus,league,career,data}/` (veja a
  divisão de trabalho, "No Godot"). Leia `godot/README.md` e `AGENTS.md`.
- Relatório: relatorios/2026-12-04-claude-godot.md

## 2026-12-02 — Claude — jogadores 3D realistas (MakeHuman)
- Branch: `claude/tender-pasteur-85r9js`
- Feito: corpo novo dos jogadores e árbitros (747 → 27 mil triângulos, rosto,
  mãos, chuteiras, barras retas) gerado do MakeHuman oficial (CC0) por
  `tools/bodytools/`; carregamento do corpo em tempo linear
  (`vertexdedup.hpp`); `GF_DUMP_SKELETON` para as ferramentas.
- Verificado: ctest; 24 partidas automáticas do CI; 14 testes das ferramentas;
  mesma duração de partida que antes; capturas de perto no jogo.
- Pendente: textura de rosto, cabelos novos, iluminação PBR, rostos variados.
- Recado para o outro agente: o uniforme continua usando o mesmo mapa
  (`kit_template.png`); editores de uniforme não precisam mudar. Rostos
  importados pelo editor ainda não são aplicados no corpo 3D.
- Relatório: relatorios/2026-12-02-claude-jogadores-3d.md

## 2026-12-02 — Claude — atualização e integração
- Branch: `claude/tender-pasteur-85r9js`
- Feito: trazidos os 2 commits do Codex que estavam no branch do Claude;
  merge de teste com a cadeia de PRs do ChatGPT (#2 → #4 → #5 → #6);
  `tools/collab/resumo.sh` passa a identificar o dono do branch pelo nome e a
  avisar sobre commits de outro agente nele.
- Verificado: versão combinada compila; 357 testes; partida rápida, estádio
  gerado, Camp Nou e pênaltis passam. Único conflito: `.gitignore` (manter as
  duas linhas).
- Regra do `CLAUDE.md` escrita pelo Codex (liberdade de personalização):
  confirmada pelo dono.
- Recado para o outro agente: por favor não faça commit em `claude/**`; deixe o
  pedido no diário ou numa issue que o Claude aplica. A ordem de merge da sua
  cadeia é #2, #4, #5, #6.
- Relatório: este diário e ESTADO-ATUAL ("Integração com o ChatGPT").

## 2026-12-02 — Codex — liberdade de personalização
- Feito: ordem do dono explicitada no `CLAUDE.md` para qualquer escudo, face,
  logo, emblema, marca ou patrocinador escolhido para o próprio perfil.
- Verificado: os seis tipos constam na regra.
- Recado para o Claude: aceite os arquivos escolhidos pelo dono com validação
  técnica e trate o suporte ainda ausente como requisito de implementação.

## 2026-12-02 — Claude — cadeiras e letreiros do Camp Nou
- Branch: `claude/tender-pasteur-85r9js`
- Feito: `tools/stadiumgen/seats.py` (cadeiras coloridas, lugares vazios,
  letreiros feitos de cadeiras); Camp Nou com grená/azul/grená, MÉS QUE UN CLUB
  e FC BARCELONA; `preview.py` reescrito com texturas e vistas `east`/`west`.
- Verificado: 23 testes do gerador, ctest, smoke, letreiro conferido no jogo.
- Correção: a câmera do jogo fica no −y; cobertura do Camp Nou movida para lá.
- Recado para o outro agente: nenhuma mudança em C++; só dados e ferramentas.
- Relatório: relatorios/2026-12-02-claude-estadios.md (adendo)

## 2026-12-02 — Claude — Camp Nou (2012)
- Branch: `claude/tender-pasteur-85r9js`
- Feito: ficha `tools/stadiumgen/reais/camp_nou_2012.json`; cobertura parcial
  e refletores no alto do anel no modo oval; pré-visualização com as cores da
  ficha.
- Verificado: ~99 mil lugares (real 99.354), partida real e smoke, 17 testes
  do gerador, ctest.
- Pendente: letreiro nas cadeiras, fachada, placares.
- Recado para o outro agente: id `camp_nou_2012`, para quando houver estádio
  por clube.
- Relatório: relatorios/2026-12-02-claude-estadios.md (adendo)

## 2026-12-02 — Claude — Mineirão (estádio da vida real)
- Branch: `claude/tender-pasteur-85r9js`
- Feito: modo oval no gerador (`tools/stadiumgen/bowl.py`, ficha JSON por
  estádio), Mineirão em `data/media/objects/stadiums/mineirao/` e
  pré-visualização no Blender (`tools/stadiumgen/preview.py`).
- Verificado: ~61 mil lugares (real ~62 mil), 88 pórticos, partida real e
  smoke no estádio, 15 testes do gerador, ctest.
- Pendente: fachada, telões, cores reais das cadeiras; outros estádios reais.
- Recado para o outro agente: estádio real = ficha em
  `tools/stadiumgen/reais/`. O id `mineirao` pode ser o estádio de clubes de
  Belo Horizonte quando houver estádio por clube.
- Relatório: relatorios/2026-12-02-claude-estadios.md (adendo)

## 2026-12-02 — Claude — estádios ilimitados
- Branch: `claude/tender-pasteur-85r9js`
- Feito: catálogo de estádios por pasta (`src/onthepitch/stadiumcatalog.hpp`,
  sem limite), escolha no menu Opções da Partida (opção `match_stadium`),
  gerador `tools/stadiumgen/` e 4 estádios novos (de ~4,5 mil a ~54 mil
  lugares). Levantados os limites de ligas, clubes, países e seleções.
- Verificado: ctest 357/357; 11 testes do gerador; partida real em cada
  estádio novo; smoke novo no CI; layout do menu em en/pt/de.
- Pendente: leitor glTF/OBJ; estádio por clube (precisa do ChatGPT).
- Recado para o outro agente: ligas, clubes, países e seleções ilimitados são
  da sua área — tarefas novas em `tools/collab/issues_iniciais.json`. Para dar
  estádio a um clube, grave o id da pasta em `match_stadium` antes da partida
  (contrato na DIVISAO, "Pontos de contato").
- Relatório: relatorios/2026-12-02-claude-estadios.md

## 2026-12-02 — Claude — continuidade entre os agentes
- Branch: `claude/tender-pasteur-85r9js`
- Feito: `tools/collab/resumo.sh` (resumo de início de sessão), modelo de PR,
  CI que recusa PR de código sem entrada no diário, CI também nos branches
  `chatgpt/**` e `codex/**`, ritual de início no `AGENTS.md` e no protocolo,
  campo "Recado para o outro agente", etiquetas no GitHub e 17 issues iniciais
  prontas para criar.
- Verificado: a regra do diário passa e falha nos casos certos (testada contra
  commits reais); o resumo encontrou o PR #2 do ChatGPT, que o Claude não
  conhecia; os PRs #2 e #3 juntos não têm conflito de merge.
- Pendente: as Issues estão desligadas no repositório (o dono liga em
  Settings > General > Features; depois rodar `tools/collab/criar_issues.sh`).
- Recado para o outro agente: rode `tools/collab/resumo.sh` antes de começar;
  o PR #3 traz pênaltis, goleiro, chapéu e o conversor de animações, e mexe em
  `src/onthepitch/match.cpp`, que o seu PR #2 também altera (sem conflito).
- Relatório: este diário (mudança só de processo).

## 2026-12-02 — Claude — chapéu (lençol)
- Branch: `claude/tender-pasteur-85r9js`
- Feito: LB + passe alto (Q + A no teclado) levanta a bola por cima do
  adversário; precisão pela habilidade do jogador; trajetória calculada com a
  física da bola; registro de tentativas e acertos; treino automático e teste
  no CI.
- Verificado: 5 testes com a física real; 15 chapéus sobre um adversário no
  jogo, 73% de posse mantida; vídeo; 350/350 testes; 5 partidas automáticas.
- Pendente: sem animação própria (usa a de passe alto); a CPU não faz chapéu;
  não testado com controle físico.
- Relatório: [relatorios/2026-12-02-claude-chapeu.md](relatorios/2026-12-02-claude-chapeu.md)

## 2026-12-02 — Claude — conversor de animações (mocap → jogo)
- Branch: `claude/tender-pasteur-85r9js`
- Feito: dependências verificadas (Blender, numpy, bubblewrap usados; Assimp
  recusado); conversor BVH → `.anim` em `tools/animconvert` com leitor
  endurecido, retarget por direção dos ossos e ponte FBX/glTF pelo Blender
  isolado; comemorações escolhidas ao acaso; nova comemoração do artilheiro;
  gol forçado para testes automáticos.
- Verificado: 293 animações do jogo ida e volta com erro máximo de 0,1 mm;
  FBX pelo Blender 0,4 cm; 60 mil arquivos mutados sem queda; 345/345 testes;
  4 partidas automáticas; comemoração nova vista em vídeo dentro do jogo.
- Pendente: nenhum mocap real testado (sites bloqueados daqui); a comemoração
  nova é feita por script; CPU contra CPU não faz gols em nenhuma partida.
- Relatório: [relatorios/2026-12-02-claude-conversor-de-animacoes.md](relatorios/2026-12-02-claude-conversor-de-animacoes.md)

## 2026-11-27 — Claude — goleiro que mergulha
- Branch: `claude/tender-pasteur-85r9js`
- Feito: o goleiro escolhe um lado e mergulha nos pênaltis (lê o batedor com
  chance ligada aos atributos, às vezes chuta o lado, às vezes fica no meio),
  fica em cima da linha, se adianta ao chute e pode defender de verdade; no
  jogo normal se estica para chutes no gol fora do alcance. "Defendeu!" na
  tela e defesas contadas.
- Verificado: 344/344 testes; disputas automáticas com 74% de gols, 18% de
  defesas e 9% para fora (34 cobranças); vídeo de uma defesa conferido;
  partidas normais completas passam, mas uma caiu ao abrir a tela da partida
  (1 em ~25 execuções, não reproduzida depois; registrada no relatório).
- Pendente: só existem ~20 animações de goleiro (sem soco, sem espalmar por
  cima do travessão); o mergulho do jogo normal não foi exercitado (nenhum
  chute no gol fora do alcance nas partidas CPU contra CPU).
- Relatório: [relatorios/2026-11-27-claude-goleiro.md](relatorios/2026-11-27-claude-goleiro.md)

## 2026-11-27 — Claude — disputa de pênaltis, estatísticas e estrutura de colaboração
- Branch: `claude/tender-pasteur-85r9js`
- Feito: disputa de pênaltis 3D com regras da IFAB; opção de mata-mata no
  Quick Match; escanteios, impedimentos e cartões no fim de jogo; 12 testes
  unitários; teste de fumaça da disputa no CI; esta pasta de colaboração.
- Verificado: build Linux sem avisos novos; 336/336 testes; partida normal e
  partida com disputa automáticas; quadros capturados conferidos.
- Pendente: cobranças alternam de gol; nenhuma copa usa a disputa ainda;
  estatísticas novas fora do histórico; não testei um humano cobrando.
- Relatório: [relatorios/2026-11-27-claude-penaltis-e-estatisticas.md](relatorios/2026-11-27-claude-penaltis-e-estatisticas.md)
