# Relatório — Claude — o jogo passa para o Godot (2026-12-04)

Branch: `claude/tender-pasteur-85r9js` · PR: https://github.com/alefe7z/Football/pull/3

## Decisões do dono

- "Esqueça o modelo antigo, vamos transferir tudo para o Godot."
- "Vamos usar o Blender e o Godot no desenvolvimento do jogo continuamente."
- Escolhas: GDScript; pasta `godot/` neste repositório (o jogo em C++ continua
  até o novo alcançá-lo); primeira entrega = partida jogável; o ChatGPT também
  passa para o Godot (menus, liga, carreira, editor).
- Modelo do jogador: personagem gerado pelo dono no Tripo, com rig Mixamo.

## O que foi feito

- **Godot 4.7.2** (a estável mais nova), baixado do GitHub oficial com a soma
  SHA-512 conferida. Roda sem tela e com tela virtual (Vulkan por software,
  lavapipe) para prints.
- **Pipeline Blender → Godot** (`tools/blender/`): jogador (`export_player.py`:
  1,80 m, rig e pesos preservados, textura de 2048, `.glb`), máscara do
  uniforme (`make_kit_mask.py`) e estádio do gerador (`ase_to_glb.py`). Os
  arquivos do Tripo foram abertos no Blender isolado (sem rede, só leitura).
- **Projeto `godot/`**: gramado com as linhas oficiais em shader, gols com rede,
  estádio (Camp Nou de 2012), céu, sol com sombras, SSAO, tonemapping AgX;
  22 jogadores com o modelo do Tripo e o uniforme de cada time por shader
  (troca as cores e mantém as dobras pintadas); bola com física (gravidade,
  arrasto, efeito Magnus com o coeficiente físico, quique, rolagem, traves,
  rede); controles (teclado e controle); IA (conduz, passa sob pressão, chuta
  perto do gol, pressiona e cobre; goleiro posiciona, segura e repõe); regras
  (gol, lateral, escanteio, tiro de meta, intervalo, fim); placar; câmera de TV.
- **Testes**: 33 testes sem tela (`godot/tests/run_tests.gd`) e um job novo no
  CI que instala o Godot e roda os testes; cena de conferência de poses.
- **Colaboração**: `AGENTS.md` e a divisão de trabalho com as áreas no Godot.

## Verificado

- 33/33 testes; partidas automáticas com prints na câmera de TV e de perto
  (regras de lateral e tiro de meta aparecendo; sem erros de script).
- O teste do efeito pegou um coeficiente de Magnus 5 vezes menor que o físico:
  corrigido.

## Limitações

- **Animação provisória**: só as pernas, por código. Os eixos de repouso do
  esqueleto importado não batem com a pose desenhada, então girar ossos à mão
  não serve. Próximo passo: transferir no Blender as 293 animações de captura
  do jogo antigo para o esqueleto Mixamo (por direção dos segmentos) e tocar
  no Godot com AnimationPlayer/AnimationTree.
- Todos os jogadores têm o mesmo rosto e são carecas (o modelo do Tripo).
- A IA é básica (sem impedimento, faltas, cartões, substituições).
- Sem menus: a partida abre direto (área do ChatGPT).
- Licença do modelo do Tripo: depende do plano do dono; confirmar antes de
  distribuir.
