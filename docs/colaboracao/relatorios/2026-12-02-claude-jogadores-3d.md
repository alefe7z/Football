# Relatório — Claude — modelos 3D dos jogadores (2026-12-02)

Branch: `claude/tender-pasteur-85r9js` · PR: https://github.com/alefe7z/Football/pull/3

## Pedido do dono

Mostrou um jogador de jogo de futebol atual (rosto realista, uniforme com
caimento, mãos) e pediu: "faça todo o necessário para chegar perto".

## Diagnóstico (antes)

- Corpo inteiro com **747 triângulos**, cabeça sem rosto, pele de 16×16 pixels,
  sem mãos.
- Esqueleto de 13 juntas (sem pulso e dedos); pesos guardados nas cores dos
  vértices; deformação no processador.
- O carregamento juntava vértices repetidos comparando todos com todos
  (quadrático): inviável para um corpo detalhado.

## O que foi feito

1. **Carregamento linear** (`src/onthepitch/player/humanoid/vertexdedup.hpp`):
   tabela de hash com a mesma regra da busca antiga (4 testes, incluindo
   300 mil vértices).
2. **`GF_DUMP_SKELETON=1`**: o jogo imprime as juntas da pose de referência
   (`tools/bodytools/skeleton.txt`).
3. **`tools/bodytools/asebody.py`**: lê, confere e grava o corpo com os pesos;
   subdivisão que não abre frestas entre partes.
4. **`tools/bodytools/makehuman_body.py`**: corpo novo a partir do MakeHuman
   oficial (CC0): atleta jovem e musculoso, mãos relaxadas, rosto com olhos,
   encaixado osso a osso no esqueleto do jogo; barras retas de manga, calção e
   meião; gola redonda; camisa e calção alisados e afastados da pele (mais
   folgados na barra); pés viram chuteiras; mapa do uniforme copiado do corpo
   antigo, então os uniformes de todos os times continuam servindo.
5. Pacote "makehuman" do PyPI **recusado** (sem autor, licença nem projeto de
   origem; versões que o projeto oficial nunca lançou). Os dados vieram do
   repositório oficial no GitHub, licença conferida.

## Resultado

| | Antes | Agora |
| --- | --- | --- |
| Triângulos por jogador | 747 | 27.036 |
| Rosto | não | sim (nariz, boca, orelhas, olhos) |
| Mãos | punho fechado sem dedos | mão com dedos, relaxada |
| Arquivo | 0,37 MB | 17,7 MB (2,5 MB comprimido) |
| Partida automática completa | 76 s | 73 s (sem perda de desempenho) |

## Verificado

- 14 testes novos das ferramentas (pesos, corpo instalado, faces para fora,
  subdivisão, mapeamento de ossos, geração completa com os dados do MakeHuman).
- Geração reprodutível: rodar o gerador de novo dá o mesmo arquivo.
- `ctest` e as 24 partidas automáticas do CI com o corpo novo.
- Partidas reais com capturas de perto (comemoração de gol e replay).

## Limitações e próximos passos

- Rosto sem textura (cor lisa da pele): faltam sobrancelhas, barba, lábios.
- Cabelos antigos, feitos para a cabeça antiga: servem, mas sem caimento.
- Proporções seguem o esqueleto do jogo (ombros altos, pescoço curto).
- Uniforme sem dobras; textura do uniforme ainda 1024 px.
- Iluminação do motor sem PBR (próximo passo: pele e tecido).
- Rostos variados por jogador (o MakeHuman permite: etnia, idade, formato).
