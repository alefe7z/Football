# Relatório — Claude — estádios ilimitados (2026-12-02)

Branch: `claude/tender-pasteur-85r9js` · PR: https://github.com/alefe7z/Football/pull/3

## Pedido do dono

"Teria como adicionarmos estádios ao jogo? … deixe o número de estádios
infinito, quantos eu quiser, assim como ligas, clubes, países, seleções, tudo
ilimitado, sempre sendo possível criar ou adicionar mais."

## O que mudou

### Estádios sem limite
- Antes: a partida carregava sempre o mesmo arquivo
  (`media/objects/stadiums/test/test.object`). Um estádio só.
- Agora: `src/onthepitch/stadiumcatalog.hpp` lista **toda pasta** em
  `media/objects/stadiums/` que tenha um `stadium.object`. Sem lista fixa, sem
  número máximo (teste com 500 estádios). O nome vem de `name.txt`.
- A partida (`Match`) escolhe o estádio pela opção `match_stadium`: um id, ou
  `random`. Estádio apagado ou inexistente → volta para o estádio original;
  pasta vazia → o arquivo antigo, então o jogo nunca fica sem estádio.
- Menu **Opções da Partida → Estádio**: Aleatório e todos os estádios
  encontrados; a escolha é salva. Traduções em en, pt, es, fr, de.
- Ids de pasta só com letras, números, `_` e `-`; nomes limpos de caracteres de
  controle e cortados sem quebrar acentos.

### Gerador de estádios (`tools/stadiumgen/`)
- Python só com biblioteca padrão. Parâmetros: fileiras, anéis (1–3), lados com
  arquibancada, cantos, cobertura, refletores, cor do clube, aleatório com
  semente. Gera arquibancadas em degraus com torcida, muretas na cor do clube,
  cobertura com pilares, torres de luz, chão e placas de publicidade (que o
  jogo já troca por anúncios).
- Quatro estádios novos já no jogo: Estádio Vila do Povo (~4,5 mil),
  Arena Central (~15 mil), Arena Azul (~35 mil), Colosso do Norte (~54 mil).
  Cada um tem entre 178 e 1.362 triângulos (o original tem ~13 mil vértices),
  então não pesam no desempenho.

## Verificado

- Build Release sem erros; `ctest`: 357/357.
- `stadium_catalog_test` (7 testes): ordem, sem limite, nomes inseguros,
  limpeza de nomes, escolha/aleatório/estádio removido, dados do jogo.
- Testes do gerador (11): contagens exigidas pelo leitor `.ase`, texturas,
  placas/arquibancadas/muretas viradas para o campo, tamanhos, entradas
  inválidas, nunca sobrescreve sem `--force`, aleatório repetível.
- Partidas reais com cada um dos 4 estádios (capturas de tela): arquibancadas,
  torcida, cores e placas aparecem. A primeira versão tinha as placas viradas
  para fora; corrigido e coberto por teste.
- Novo smoke no CI: partida rápida no Colosso do Norte (`menu_smoke_stadium.config`).
- Auditoria de layout do menu Opções da Partida em en, pt e de: passou.

## Ligas, clubes, países e seleções (área do ChatGPT)

Levantamento do que limita hoje (o banco de dados em si não tem limite):

| Onde | Limite |
| --- | --- |
| `src/league/leaguesetup.cpp` | Modo Liga cria sempre 4 ligas × 8 times, com nomes, siglas e cores fixos no código. |
| `players.nationalteam_id` | Existe no banco, mas nada usa: não há seleções. A opção "National teams" da escolha de times está comentada. |
| `careerpages.cpp` (liga personalizada) | A criação força 2 divisões. |
| Editores | Não há como criar país, liga ou seleção dentro do jogo; o PR #2 traz um editor de clubes/uniformes em Python. |
| Clube → estádio | Clubes não têm estádio próprio; a partida usa a opção global. |

Viraram tarefas no `tools/collab/issues_iniciais.json` (etiqueta `chatgpt`).
A interface para ligar clube a estádio está em
[DIVISAO-DE-TRABALHO.md](../DIVISAO-DE-TRABALHO.md#pontos-de-contato-entre-as-áreas).

## Limitações

- Estádios gerados são simples (blocos em degraus, sem fachada, telão ou
  túnel); o estádio original continua o mais detalhado.
- A luz e a sombra são as mesmas do estádio original; não há iluminação
  própria por estádio.
- Formato só `.ase`. Ler `.glTF`/`.obj` (exportados direto do Blender) é o
  próximo passo natural.
- O jogo só procura estádios ao lado do executável (`media/`); não há pasta de
  usuário para mods.

## Adendo: Mineirão (estádio da vida real)

Pedido do dono: "teria como recriarmos um estádio da vida real". Escolhido o
Mineirão, com o nome real.

- O gerador ganhou o modo oval (`tools/stadiumgen/bowl.py`), descrito por uma
  ficha JSON. A primeira ficha é `tools/stadiumgen/reais/mineirao.json`; outros
  estádios reais são só fichas novas.
- Medidas usadas: planta elíptica com 88 pórticos radiais e 7,5 m de vão entre
  eles (Wikipédia); ~62 mil lugares, ~39 mil em cima e ~23 mil embaixo (GOAL);
  reforma de 2010–2013 mantendo os pórticos, a laje da cobertura e o anel
  superior (Vitruvius). Não há planta técnica pública: altura, inclinação e
  distância do campo são estimadas.
- Resultado: ~61 mil lugares, 243 × 199 m, perímetro externo de 702 m,
  cobertura a 33,6 m, 23 mil triângulos (o estádio original tem ~13 mil
  vértices). O `.ase` tem 11,6 MB, ~1 MB comprimido no git.
- Verificado: partida real no Mineirão (capturas), smoke de partida rápida,
  4 testes novos (medidas perto das reais, arquibancadas viradas para o campo,
  fichas inválidas recusadas) e vistas renderizadas no Blender
  (`tools/stadiumgen/preview.py`).
- Limitações: sem fachada com rampas entre os pórticos, sem placares
  eletrônicos, sem as cores reais das cadeiras (a torcida cobre tudo); o campo
  do jogo é 110 × 72 m, maior que o real (105 × 68 m). Nome real para uso
  pessoal; se o jogo for publicado, revisar se precisa de licença.

## Adendo: Camp Nou (2012)

Pedido do dono: "o estádio do Barcelona, Camp Nou 2012" (antes da reforma do
Espai Barça).

- Ficha `tools/stadiumgen/reais/camp_nou_2012.json`. O modo oval ganhou
  cobertura parcial (`roof.sectors`) e refletores no alto do anel
  (`rim_lights`).
- Medidas: 99.354 lugares, três anéis em volta do campo inteiro (terceiro anel
  completo desde 1982), cobertura só sobre a tribuna principal (StadiumDB,
  Wikipédia, site do clube). Tamanho (~250 × 220 m) e altura (~48 m) são
  estimativas: a busca não confirmou esses números.
- Resultado: ~99 mil lugares (assentos de 45 cm), 264 × 228 m (o campo do jogo
  é maior que o real), ~47 m até o alto da arquibancada, faixas grená,
  cobertura do lado da câmera, como na TV. 31,7 mil triângulos; `.ase` de
  16 MB (~1,4 MB comprimido).
- Verificado: partida real (capturas), smoke de partida rápida, 2 testes novos
  (capacidade, altura, cobertura só na tribuna; setores inválidos recusados),
  vistas no Blender, que agora usam as cores da ficha.
- Limitações: sem o letreiro "MÉS QUE UN CLUB" nas cadeiras (a torcida cobre
  as cadeiras; é também marca do clube), sem fachada, sem placares. Nome real
  para uso pessoal; revisar licença se o jogo for publicado.

## Adendo: cadeiras e letreiros do Camp Nou

Pedido do dono: "coloque MÉS QUE UN CLUB nas cadeiras e pinte elas com as cores
do estádio real".

- `tools/stadiumgen/seats.py`: texturas de cadeira na cor do estádio, com parte
  dos lugares vazios (`occupancy`), e letreiros escritos com cadeiras (fonte de
  pixels própria, com acentos de português, catalão e espanhol). Só biblioteca
  padrão (lê e grava PNG).
- A textura de torcida do jogo tem uma faixa transparente: o céu e a névoa
  apareciam por ela e desbotavam as arquibancadas. As texturas novas são
  opacas; nelas aparece o encosto da fileira de trás.
- Cores reais: grená no 1º e no 3º anel, azul no 2º (StadiumDB). MÉS QUE UN
  CLUB em amarelo sobre o azul da arquibancada leste, a lateral oposta à
  tribuna (Football Ground Guide; LEGO 10284). FC BARCELONA nas cadeiras da
  tribuna oeste; anel, fileiras e cor desse letreiro são aproximados.
- **Correção:** a câmera do jogo fica do lado −y. Na versão anterior a
  cobertura estava no +y, a lateral que a câmera mostra, e não sobre a
  tribuna. Agora a cobertura e o FC BARCELONA estão no −y (tribuna, lado da
  câmera) e o MÉS QUE UN CLUB no +y, como na TV.
- Verificado: no jogo, as cores aparecem na partida, na comemoração e no
  replay. Um teste local (não incluído) com o letreiro no 1º anel mostrou o
  texto legível, de pé e não espelhado. O 2º anel aparece pouco na câmera de
  jogo (ela mira o gramado) e a névoa de distância do motor o apaga em parte;
  as vistas `east` e `west` do `preview.py` mostram os letreiros. 6 testes
  novos (PNG, fonte, cadeiras opacas, sentido de leitura, fichas inválidas,
  letreiros do Camp Nou).
