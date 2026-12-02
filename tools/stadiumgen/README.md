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
