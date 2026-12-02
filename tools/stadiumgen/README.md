# stadiumgen — gerador de estádios

Cria um estádio novo para o jogo a partir de poucos parâmetros. Cada execução
gera uma pasta em `data/media/objects/stadiums/<id>/`, e o jogo passa a listar
o estádio sozinho (veja `src/onthepitch/stadiumcatalog.hpp`). **Não há limite**
de estádios: cada pasta com um `stadium.object` é um estádio.

Só usa a biblioteca padrão do Python 3.

## Exemplos

```bash
python3 tools/stadiumgen/stadiumgen.py --id arena_azul --name "Arena Azul" --preset large --color "#1e50c8"
```

```bash
python3 tools/stadiumgen/stadiumgen.py --id meu_estadio --name "Meu Estádio" --rows 18 --tiers 2 --sides NSEW --roof NS --lights --color "#7b1fa2"
```

```bash
python3 tools/stadiumgen/stadiumgen.py --id da_sorte --name "Estádio da Sorte" --random --seed 42
```

Depois, recompile (o build copia `data/media` para ao lado do executável) ou
copie a pasta para `build/media/objects/stadiums/`. O estádio aparece em
**Opções da Partida → Estádio**.

## Parâmetros

| Opção | O que faz |
| --- | --- |
| `--id` | Nome da pasta: letras, números, `_` e `-` (até 64). |
| `--name` | Nome mostrado no menu (vai para `name.txt`; nomes longos são cortados). |
| `--preset` | `small` (~4,5 mil lugares), `medium` (~15 mil), `large` (~35 mil), `huge` (~54 mil). |
| `--rows` | Fileiras por anel (4 a 40). |
| `--tiers` | Anéis de arquibancada (1 a 3). |
| `--sides` | Lados com arquibancada: `N`, `S` (laterais), `E`, `W` (atrás dos gols). |
| `--corners` | Fecha os cantos. |
| `--roof` | Lados com cobertura, ex.: `NS`. |
| `--lights` | Quatro torres de refletores. |
| `--color` | Cor do clube (`#rrggbb`): muretas, beiral da cobertura. |
| `--random` / `--seed` | Estádio ao acaso, repetível com a mesma semente. |
| `--out` | Pasta de saída (padrão `data/media/objects/stadiums`). |
| `--force` | Substitui uma pasta que já existe (sem isso, recusa). |

## Estádios que vêm com o jogo

| id | Nome | Tamanho |
| --- | --- | --- |
| `test` | Estádio Clássico | o estádio original |
| `vila_do_povo` | Estádio Vila do Povo | small, vermelho |
| `arena_central` | Arena Central | medium, verde |
| `arena_azul` | Arena Azul | large, azul |
| `colosso_do_norte` | Colosso do Norte | huge, amarelo |
| `mineirao` | Mineirão | real: ~61 mil lugares, 243 × 199 m, 88 pórticos |
| `camp_nou_2012` | Camp Nou (2012) | real: ~99 mil lugares, três anéis, cobertura só na tribuna, cadeiras grená/azul, MÉS QUE UN CLUB e FC BARCELONA nas cadeiras |

## Estádios da vida real (formato oval)

Estádios reais são descritos numa ficha JSON em `tools/stadiumgen/reais/`
(planta em superelipse, anéis de arquibancada, camarotes, cobertura em anel,
pórticos externos). O primeiro é o **Mineirão**:

```bash
python3 tools/stadiumgen/stadiumgen.py --id mineirao --spec tools/stadiumgen/reais/mineirao.json --force
```

Para outro estádio, copie `mineirao.json` e ajuste:

| Campo | O que é |
| --- | --- |
| `plan.a`, `plan.b` | Semieixos da borda interna da arquibancada (m). O campo do jogo é 110 × 72 m. |
| `plan.n_inner`, `plan.n_outer` | Forma: 2 = elipse; maior = mais retangular. Muda de dentro para fora. |
| `plan.segments` | Quantas fatias em volta (o Mineirão tem 88, uma por pórtico). |
| `tiers` | Anéis, de baixo para cima: `rows`, `depth` e `rise` de cada fileira (m), `front_wall`, `walkway` (corredor antes do anel) e `boxes_height` (faixa de camarotes). |
| `roof` | `inner_offset`: onde a cobertura começa (m a partir da borda interna); `height`; `lights`; `sectors`: só parte do anel, em graus (0 = atrás do gol +x, 90 = lateral +y, a que a câmera do jogo mostra, 270 = lateral −y, onde fica a câmera). Sem `sectors`, o anel todo. |
| `rim_lights` | Refletores em volta do alto da arquibancada (como no Camp Nou). |
| `portals` | Pilares externos: `count`, `width`, `radial` (m). |
| `colors` | `wall`, `boxes`, `roof` (`#rrggbb`). |
| `seat_width` | Largura do lugar (m) para a conta de capacidade; 0,5 padrão, 0,45 em bancos estreitos. |
| `seats` | Cor das cadeiras: `colors` (lista para todos os anéis, alternando em faixas de `band_segments` fatias) ou `tiers` (uma lista por anel); `occupancy` = fração de lugares ocupados (0 a 1; com 1 a torcida cobre as cores). Sem `seats`, a torcida padrão do jogo. |
| `banners` | Até 4 letreiros feitos com cadeiras: `text` (até 40 letras; A–Z, 0–9, acentos do português, catalão e espanhol, Ç, Ñ), `tier` (anel), `rows` ([primeira, última] fileira, contando da frente), `sectors` ([de, até] graus), `color`, `background`, `occupancy`. O texto se lê da esquerda para a direita olhando do campo. |
| `about`, `sources` | De onde vieram as medidas. |

O gerador recusa números fora dos limites e plantas que cortariam o campo, e
mostra lugares, tamanho, perímetro e altura para comparar com o estádio real.

Ver o estádio sem abrir o jogo (Blender instalado):

```bash
blender -b -P tools/stadiumgen/preview.py -- data/media/objects/stadiums/mineirao/stadium.ase mineirao.png aerial
```

Vistas: `aerial`, `inside`, `side`, `east` (a lateral que a câmera do jogo mostra) e `west` (a lateral da câmera). A imagem usa as texturas do estádio (cadeiras, letreiros, cores).

## Estádio feito à mão (Blender etc.)

Qualquer pasta com estes arquivos vira um estádio:

- `stadium.object` — descreve o estádio (copie o de uma pasta gerada e troque
  os caminhos);
- o modelo em `.ase` (3ds Max ASCII) — o formato que `src/loaders/aseloader.cpp`
  lê: um material por objeto, vértices em metros no espaço do mundo, Z para
  cima, o campo de x −55 a 55 e y −36 a 36;
- `name.txt` (opcional) — o nome no menu.

Placas de publicidade: texturas cujo nome começa com `ad_placeholder` são
trocadas por anúncios aleatórios durante a partida.

## Testes

```bash
python3 -B -m unittest discover -s tools/stadiumgen/tests
```

Conferem que o `.ase` tem as contagens que o leitor do jogo exige, que as
texturas existem, que placas, arquibancadas e muretas estão viradas para o
campo, que os tamanhos crescem com o preset e que entradas inválidas são
recusadas.
