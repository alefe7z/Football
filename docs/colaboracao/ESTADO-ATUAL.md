# Estado atual do jogo

Atualizado em: **2026-11-27** por Claude.
Base: `master` em `7ca7adf` + branch `claude/tender-pasteur-85r9js`.

## Resumo

O jogo é o **League-Soccer / Gameplay Football**: um motor 3D próprio em C++17
(SDL2 + OpenGL + OpenAL + SQLite), com partida completa contra a CPU, árbitro,
física de bola, IA tática, replay, modo liga e modo carreira em cinco idiomas.
Ele compila e roda no Linux, macOS e Windows, com CI no GitHub.

## Números (medidos nesta sessão, Linux, build Release)

| Item | Valor |
| --- | --- |
| Código-fonte | 496 arquivos, ~89 mil linhas em `src/` |
| Compilação completa | ~2 min 45 s com 4 núcleos |
| Testes automáticos | **336 de 336 passando** (eram 324; 12 novos nesta sessão) |
| Partida completa automática (5 min de jogo, 6x mais rápida) | ~90 s, passa |
| Partida que termina em disputa de pênaltis | passa (ex.: Arsenal 0-0 Man. United, Arsenal vence nos pênaltis) |
| Avisos de compilação | 3, todos antigos (nenhum novo) |
| Idiomas | en, pt, es, fr, de, todos com todas as chaves |

## O que funciona

- **Partida 3D:** 11 contra 11, chute, passe, cruzamento, drible básico,
  carrinho, faltas com vantagem, impedimento, cartões, acréscimos, intervalo,
  replay de gols, comemorações, radar, painel de estatísticas e HUD de fôlego.
- **Mata-mata (novo):** no Quick Match, "Empate decidido por: Não / Pênaltis /
  Prorrogação + pênaltis". A disputa segue a regra da IFAB: 5 cobranças
  alternadas, fim antecipado quando um time não alcança mais o outro, morte
  súbita, melhores batedores primeiro e o goleiro por último, só cobrador e
  goleiro na área e os demais no círculo central. O placar mostra "PEN 4-3" e a
  tela final mostra quem venceu nos pênaltis.
- **Estatísticas (novo):** escanteios, impedimentos e cartões (amarelos e
  vermelhos) contados na partida e mostrados na tela de fim de jogo. Cobranças
  da disputa não contam como chutes.
- **Modos:** Quick Match, Liga, Carreira (Dono/Diretor, Técnico, Jogador),
  liga personalizada, histórico de partidas, controles remapeáveis (teclado e
  controle).

## O que falta (principais)

Lista completa e detalhada: [docs/gap-list.md](../gap-list.md). O mais importante:

| Prioridade | Falta | Área |
| --- | --- | --- |
| Alta | Substituições durante a partida (o banco existe, mas não é usado) | Partida |
| Alta | Lesões que duram a partida (hoje somem na próxima bola parada) | Partida |
| Alta | Calendário real, copas, acesso e rebaixamento na carreira e na liga | Carreira / liga |
| Alta | Bola parada com mira, força e efeito; cobrador escolhido | Partida |
| Média | Goleiro controlável; dribles (o drible lateral está desligado) | Partida |
| Média | Defesas do goleiro nas estatísticas; estatísticas novas no histórico | Partida / banco |
| Média | Chuva e vento visíveis; narração | Gráficos / áudio |

## Limitações conhecidas da disputa de pênaltis

- As cobranças alternam de gol (cada time chuta no gol do adversário), em vez
  de todas no mesmo gol como na regra oficial. Funciona e é justo, mas a câmera
  troca de lado a cada cobrança.
- Ainda não há uma competição de liga ou carreira que use a disputa: hoje só o
  Quick Match tem a opção.
- O jogador humano cobra com os controles normais de chute; ainda não existe
  uma mira específica para pênalti.

## Bugs conhecidos abertos nesta rodada

- Queda rara (1 em ~25 execuções) ao abrir a tela da partida, com duas
  instâncias do jogo rodando juntas; não reproduzida depois. Detalhes em
  [relatorios/2026-11-27-claude-goleiro.md](relatorios/2026-11-27-claude-goleiro.md).

## Goleiro (novo)

O goleiro mergulha nos pênaltis: fica em cima da linha, escolhe um lado no
momento do chute (lendo o batedor, chutando um lado ou ficando no meio) e
defende quando acerta. Medido em 34 cobranças: 74% gols, 18% defesas, 9% para
fora, perto do futebol real. Na tela aparece "Defendeu!". O jogo tem poucas
animações de goleiro (~20), então ainda não há soco na bola, espalmada por cima
do travessão ou saída nos pés do atacante.

## Animações (novo, 2026-12-02)

`tools/animconvert` converte captura de movimento (BVH; FBX e glTF pelo
Blender isolado) para o formato do jogo e exporta as animações do jogo para
BVH. Precisão medida: 0,1 mm nas 293 animações do jogo, 0,4 cm via FBX. Uma
comemoração nova do artilheiro já está no jogo. Falta testar com arquivos reais
de mocap, que precisam ser baixados fora deste ambiente.

**Atenção:** em ~15 partidas automáticas CPU contra CPU, nenhuma teve gol.

## Chapéu / lençol (novo, 2026-12-02)

Com a bola, **LB + passe alto** (Q + A no teclado) levanta a bola por cima do
adversário (cerca de 2,5 m de altura, caindo 4,6 m à frente) para o jogador
correr e dominar. A precisão depende do drible, do controle de bola e da
agilidade. Medido contra a IA: 73% de posse mantida em 15 tentativas. Usa a
animação de passe alto (não há uma própria) e a CPU ainda não faz o lance.
Detalhes: [relatorios/2026-12-02-claude-chapeu.md](relatorios/2026-12-02-claude-chapeu.md).

## Estádios (novo, 2026-12-02)

Estádios ilimitados: cada pasta em `data/media/objects/stadiums/` com um
`stadium.object` é um estádio, escolhido em **Opções da Partida → Estádio**
(ou aleatório). São 7 hoje: o original, 4 criados com `tools/stadiumgen/`
(Vila do Povo, Arena Central, Arena Azul, Colosso do Norte) e dois recriados da
vida real a partir de fichas em `tools/stadiumgen/reais/`: **Mineirão** e
**Camp Nou (2012)**. Para criar mais:
`python3 tools/stadiumgen/stadiumgen.py --id <id> --name "<nome>" --preset large`.
Ligas, clubes, países e seleções ainda têm limites no código (Modo Liga fixo em
4 × 8, sem seleções) — tarefas do ChatGPT.
Detalhes: [relatorios/2026-12-02-claude-estadios.md](relatorios/2026-12-02-claude-estadios.md).

## Integração com o ChatGPT (verificada em 2026-12-02)

- `master` sem mudanças desde a última sessão; nada novo para trazer.
- O ChatGPT abriu uma cadeia de PRs, cada um sobre o anterior: #2
  (`feature/editor-de-conteudo`) ← #4 (Barcelona na escolha de times) ← #5
  (importar uniformes) ← #6 (capa Pro Futebol). Para juntar, o dono precisa
  aceitar na ordem #2, #4, #5, #6 (ou juntar só o #6, que inclui todos).
- Merge de teste do PR #3 (Claude) com a ponta da cadeia (#6): um único
  conflito, no `.gitignore` (cada lado acrescentou uma linha; manter as duas).
  A versão combinada compila, passa nos 357 testes e nas partidas automáticas
  de partida rápida, estádio gerado, Camp Nou e pênaltis.
- A cadeia do ChatGPT acrescenta 5,7 MB de imagens, vídeo e um `.zip` em
  `docs/` (incluindo testes com o rosto de uma pessoa real) e altera o banco
  `database.sqlite`. Vale revisar antes de juntar.
- O Codex enviou 2 commits para o branch do Claude (`claude/tender-pasteur-85r9js`):
  uma regra nova no `CLAUDE.md` em nome do dono (liberdade total de
  personalização no perfil; licença só para distribuir) e uma entrada no diário.
  O dono confirmou a regra em 2026-12-02. `tools/collab/resumo.sh` agora avisa quando um
  agente faz commit no branch de outro.

## Jogadores 3D (novo, 2026-12-02)

Corpo novo para jogadores e árbitros: 27 mil triângulos (antes 747), com rosto,
olhos, mãos e chuteiras, gerado do MakeHuman oficial (CC0) por
`tools/bodytools/makehuman_body.py`. Os uniformes de todos os times continuam
servindo (o mapa do uniforme foi copiado do corpo antigo). Sem perda de
desempenho numa partida automática. Faltam: textura de rosto, cabelos novos,
iluminação PBR e rostos variados.
Detalhes: [relatorios/2026-12-02-claude-jogadores-3d.md](relatorios/2026-12-02-claude-jogadores-3d.md).

## Godot (novo, 2026-12-04)

Decisão do dono: o jogo está sendo refeito no **Godot 4.7** (GDScript), com a
arte feita no **Blender**. O projeto fica em `godot/` (veja `godot/README.md`);
o jogo em C++ continua funcionando até o novo alcançá-lo. Primeira entrega:
partida jogável (campo, estádio, 22 jogadores do Tripo com uniforme por shader,
bola com física, controles, IA, regras, placar). Falta: animações de captura
(retarget no Blender), rostos variados, impedimento e faltas, menus (ChatGPT).
Detalhes: [relatorios/2026-12-04-claude-godot.md](relatorios/2026-12-04-claude-godot.md).

