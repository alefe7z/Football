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
