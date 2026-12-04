# bodytools — o corpo dos jogadores

Ferramentas para o modelo 3D dos jogadores (e dos árbitros):
`data/media/objects/players/models/fullbody.ase`.

## Como o jogo usa o corpo

- Um único arquivo `.ase` com várias partes: camisa e calção (`body`), braços,
  cabeça, joelhos, meiões, chuteiras, solas e olhos.
- O corpo é modelado na **pose de referência** do esqueleto (joelhos e cotovelos
  um pouco dobrados, tronco inclinado para a frente). As animações partem dela.
- O esqueleto que deforma o corpo tem **13 juntas**: quadril, tronco, pescoço,
  ombros, cotovelos, coxas, joelhos e tornozelos (não há pulso nem dedos).
- Os pesos de cada vértice vão nas **cores dos vértices**: cada canal × 255 =
  `junta × 10 + peso em nonos`, até 3 juntas. O jogo procura o peso pela
  posição do vértice.
- As texturas `kit_template.png` (uniforme do time) e `skin.jpg` (cor da pele
  do jogador) são trocadas pelo jogo; as outras ficam fixas.
- A deformação é feita no processador. Testado: 27 mil triângulos por jogador
  sem diferença no tempo de uma partida automática.

## Ferramentas

| Arquivo | O que faz |
| --- | --- |
| `asebody.py` | Lê, confere e grava o `fullbody.ase` com os pesos; subdivisão (Loop) que mantém UVs, pesos e bordas entre partes. |
| `makehuman_body.py` | Gera o corpo a partir do MakeHuman (CC0). Precisa de numpy. |
| `skeleton.txt` | As 13 juntas na pose de referência, impressas pelo próprio jogo. |
| `fullbody_original.ase` | O corpo original (747 triângulos): fonte do mapa do uniforme. |
| `tests/` | Testes (`python3 -B -m unittest discover -s tools/bodytools/tests`). |

## Gerar o corpo a partir do MakeHuman

1. Baixe o MakeHuman oficial (só a pasta de dados basta):

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/makehumancommunity/makehuman.git mh
```

```bash
cd mh && git sparse-checkout set makehuman/data/3dobjs makehuman/data/rigs makehuman/data/targets/macrodetails
```

2. Gere o corpo:

```bash
python3 tools/bodytools/makehuman_body.py --makehuman mh/makehuman/data --skeleton tools/bodytools/skeleton.txt --out data/media/objects/players/models/fullbody.ase
```

O mapa do uniforme (UV) e as partes vêm do corpo original do jogo, guardado em
`tools/bodytools/fullbody_original.ase` (`--old` escolhe outro).
`--muscle` e `--weight` (0 a 1) mudam o biotipo.

O que o gerador faz:

1. Monta um atleta com os alvos do MakeHuman (masculino, jovem, musculoso,
   magro, mistura de etnias).
2. Curva os dedos (mão relaxada).
3. Junta os 163 ossos do MakeHuman nas 13 juntas do jogo e encaixa o corpo na
   pose de referência, osso por osso.
4. Corta manga, calção, joelho, meião e chuteira em linhas retas ao longo dos
   ossos (os vértices da barra são alinhados no plano do corte) e a gola numa
   curva medida na anatomia do MakeHuman.
5. Alisa camisa e calção (tecido, não músculos), afasta o uniforme da pele
   (mais folgado na barra) e dá aos pés a forma da chuteira antiga, lisa.
6. Mapa do uniforme: cada vértice pega o ponto mais próximo do corpo antigo,
   dentro da mesma "ilha" da textura (painel da frente, das costas, manga...),
   escolhida pela proximidade e pela direção da face. Assim golas, frisos e
   escudos de todos os uniformes continuam no lugar.
7. Inclui os olhos, com a textura `players/textures/eye.png`.

A opção `--standing arquivo.ase` grava também o corpo em pé (pose do
MakeHuman), só para imagens; o jogo usa o corpo encaixado.

Se o esqueleto do jogo mudar, gere um `skeleton.txt` novo:

```bash
GF_DUMP_SKELETON=1 ./gameplayfootball | grep -o "\[skeleton\] .*"
```

## Licença do MakeHuman

A malha base, os alvos, o esqueleto e os pesos do MakeHuman são **CC0**
(domínio público; uso livre, inclusive comercial):
https://github.com/makehumancommunity/makehuman (`LICENSE.ASSETS.md`).
O corpo gerado (`fullbody.ase`) é derivado desses arquivos. Não usamos o pacote
"makehuman" do PyPI: ele não tem autor, licença nem projeto de origem.

## Limitações

- Rosto liso, com a cor de pele do jogador: sem sobrancelhas, barba nem textura
  de pele.
- Os cabelos são os antigos, feitos para a cabeça antiga.
- Uniforme sem dobras de tecido (a textura do uniforme não mudou).
- O esqueleto do jogo não tem pulso nem dedos: as mãos não se mexem.
