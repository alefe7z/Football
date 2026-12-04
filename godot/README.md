# Pro Futebol — Godot

O jogo está sendo refeito no **Godot 4.7** (GDScript), com a arte feita e
preparada no **Blender**. O jogo antigo (C++, na raiz do repositório) continua
funcionando até o novo alcançá-lo.

## Abrir e jogar

1. Instale o Godot 4.7.2 (https://godotengine.org, versão padrão, não a .NET).
2. Abra o Godot, clique em **Importar** e escolha `godot/project.godot`.
3. Aperte **F5**.

Pela linha de comando:

```bash
godot --path godot
```

### Controles

| Ação | Teclado | Controle |
| --- | --- | --- |
| Mover | setas | analógico esquerdo |
| Passe | Espaço | A |
| Chute (com a bola) / desarme (sem a bola) | D | B |
| Lançamento | A | X |
| Passe em profundidade | S | Y |
| Correr | Shift | RT |
| Trocar de jogador | Q | LB |

O jogador controlado tem um anel amarelo nos pés.

## O que já tem (primeira entrega)

- Campo com medidas e linhas oficiais (FIFA) desenhadas em shader, grama com
  listras de corte; gols com traves, travessão e rede.
- Estádio vindo do Blender (Camp Nou de 2012, gerado por `tools/stadiumgen`).
- 22 jogadores com o modelo do Tripo (rig Mixamo) e o uniforme de cada time
  aplicado por shader, sem perder as dobras pintadas na textura.
- Bola com física: gravidade, arrasto do ar, efeito (Magnus), quique, rolagem,
  trave, travessão e rede.
- Controle do jogador, passe, profundidade, lançamento, chute, desarme.
- IA: conduz, passa quando pressionada, chuta perto do gol, pressiona e cobre;
  goleiro que se posiciona, segura e repõe.
- Regras: gol, lateral, escanteio, tiro de meta, intervalo com troca de lado,
  fim de jogo; placar e relógio.
- Câmera de TV na lateral (e uma câmera de perto, para conferência).

- 24 animações de captura de movimento (as do jogo antigo), transferidas no
  Blender para o rig do modelo: parado, trote, sprint, condução, passe curto,
  passe, lançamento, chute parado e correndo, domínio, peito, cabeceio (com e
  sem salto), carrinho, lateral, goleiro (segurar, bola alta, mergulho baixo e
  alto), levantar, comemorações e tristeza. O ritmo da corrida acompanha a
  velocidade do jogador.

## Pastas

| Pasta | O que tem |
| --- | --- |
| `scenes/` | cenas (`match.tscn` é a partida) |
| `scripts/core/` | controles e ferramentas de teste (autoloads) |
| `scripts/match/` | partida, bola, jogador, time, cenário, câmera |
| `shaders/` | gramado, rede, uniforme do jogador |
| `art/` | arte pronta para o Godot (`.glb`, texturas), exportada pelo Blender |
| `tests/` | testes sem tela e a cena de conferência das poses |

As fontes da arte ficam em `art/` na raiz do repositório; os scripts que levam
a arte do Blender para o Godot ficam em `tools/blender/`.

## Blender → Godot

Jogador (FBX/GLB/`.blend` com rig Mixamo) para o Godot, com 1,80 m:

```bash
blender -b --factory-startup -P tools/blender/export_player.py -- modelo.fbx godot/art/players/player_01.glb 1.80
```

Máscara do uniforme (onde entram as cores do time):

```bash
python3 tools/blender/make_kit_mask.py textura.jpg godot/art/players/player_01_kit_mask.png 1024
```

Animações (as de `data/media/animations`, listadas em
`tools/blender/animations.json`) no rig do jogador:

```bash
python3 tools/blender/game_anims.py tools/blender/animations.json data/media/animations /tmp/anims
blender -b --factory-startup -P tools/blender/retarget_anims.py -- godot/art/players/player_01.glb /tmp/anims godot/art/players/player_01.glb
```

Para acrescentar uma animação, ponha uma linha no `animations.json` (nome,
arquivo `.anim`, se repete) e rode os dois comandos. Animações novas feitas à
mão no Blender também servem: cada ação do esqueleto vira uma animação no
Godot com o mesmo nome.

Estádio do gerador (`tools/stadiumgen`) para o Godot:

```bash
blender -b --factory-startup -P tools/blender/ase_to_glb.py -- data/media/objects/stadiums/camp_nou_2012/stadium.ase godot/art/stadiums/camp_nou_2012.glb
```

Arquivos recebidos de fora (como os do Tripo) passam primeiro pelo Blender
isolado (sem rede, só leitura): veja `tools/animconvert/run_sandboxed.sh`.

## Testes

```bash
godot --headless --path godot --import
godot --headless --path godot -s res://tests/run_tests.gd
```

Partida automática com prints (a IA joga pelos dois times):

```bash
GF_AUTOPLAY=1 GF_CAPTURE_DIR=/tmp/prints GF_CAPTURE_INTERVAL=2 GF_QUIT_AFTER=60 godot --path godot
```

`GF_CAMERA=close` usa a câmera de perto. Conferência das poses:
`godot --path godot res://tests/pose_test.tscn` (com `GF_POSE_OUT=arquivo.png`;
`GF_POSES="shot:0.2,header:0.3"` escolhe animação e instante).
