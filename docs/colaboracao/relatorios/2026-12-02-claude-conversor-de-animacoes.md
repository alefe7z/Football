# Relatório de sessão — 2026-12-02 — Claude — conversor de animações

**Branch:** `claude/tender-pasteur-85r9js`

## 1. Objetivo

O dono pediu para instalar e verificar o que funciona melhor para gerar
animações no projeto, com verificação de fontes e pacotes e auditoria de
segurança.

## 2. Verificação das dependências (02/12/2026, 12:00 UTC)

**Acesso deste ambiente:** apt (Ubuntu) e PyPI funcionam. GitHub, OSV.dev,
o rastreador de segurança do Ubuntu, o banco de mocap da CMU, o Mixamo e o
site do Blender estão bloqueados. Advisories só puderam ser vistos pelo
changelog oficial dos pacotes (changelogs.ubuntu.com).

| Pacote (Ubuntu 24.04) | Licença (lida no pacote) | Achado | Decisão |
| --- | --- | --- | --- |
| `blender` 4.0.2 | GPL (ferramenta externa, não entra no jogo) | Pacote de *universe* (manutenção da comunidade) | 🟡 Usado só dentro do sandbox, para FBX/glTF |
| `python3-numpy` 1.26.4 | BSD | Exigido pelos importadores FBX e glTF do Blender | 🟢 Instalado |
| `bubblewrap` 0.9.0 | LGPL | [Primário] o changelog de set/2026 reverteu a correção do CVE-2026-87766 por regressão | 🟡 Usado como isolamento, sem tratá-lo como barreira absoluta |
| `libassimp-dev` 5.3.1 | BSD-3 | [Primário] última correção de segurança em mar/2024; lê dezenas de formatos binários e tem histórico de falhas de memória | 🔴 Não usado no projeto (o Blender cobre a importação) |
| `libglm-dev` 0.9.9.8 | MIT | Sem problema, mas desnecessário (a matemática ficou em Python) | Não usado |
| `bvhio`, `pygltflib` (PyPI) | MIT | Um mantenedor cada | Não instalados: o leitor de BVH próprio é menor e auditado |

Assimp e GLM ficaram instalados neste contêiner temporário, mas **não entram
no projeto** (nada no CMake ou no código os usa).

## 3. O que foi feito

| Mudança | Arquivos |
| --- | --- |
| Leitor de BVH tratando o arquivo como não confiável: limites de tamanho (64 MB), articulações (512), profundidade (64), quadros (200 mil) e valores; só a gramática BVH; números finitos; sem recursão | `tools/animconvert/bvh.py` |
| Retarget para o esqueleto de 13 articulações do jogo por direção dos ossos (independe de pose de repouso, proporções, unidades, eixo e nomes); altura do corpo pelos pés; detecção automática do eixo vertical; correção da inclinação de repouso dos ossos do jogo | `tools/animconvert/retarget.py` |
| Leitura e escrita do `.anim`, reamostragem para 100 quadros/s com interpolação, exportação de `.anim` para BVH (abrir no Blender) | `tools/animconvert/gameanim.py`, `animconvert.py` |
| Ponte FBX/glTF → BVH com o Blender dentro do bubblewrap: sem rede, ambiente vazio, sistema somente leitura, escrita só numa pasta nova ou vazia, limites de tempo, memória e processos | `tools/animconvert/blender_to_bvh.py`, `run_sandboxed.sh` |
| 16 testes, incluindo arquivos hostis e fuzz por mutação; ligados ao CTest (`AnimConvert.PythonSuite`) | `tools/animconvert/tests/` |
| Comemorações escolhidas ao acaso quando várias servem (antes era sempre a primeira) | `src/onthepitch/player/humanoid/humanoid.cpp` |
| Opção de teste `menu_smoke_force_goal_ms` (força um gol numa partida automática) e teste de fumaça no CI | `src/onthepitch/match.*`, `data/menu_smoke_celebration.config`, `.github/workflows/ci.yml` |
| Nova comemoração do artilheiro (dois pulos com os braços para cima e soco no ar), gerada por um script de teste e convertida | `data/media/animations/celebration/happy_extreme/001_jump_arms_up.anim`, `tools/animconvert/examples/` |

## 4. Verificação

| Verificação | Resultado |
| --- | --- |
| 293 animações do jogo → BVH → jogo | 0 falhas; erro máximo de 0,1 mm por articulação |
| Mesma animação pelo Blender (BVH) e por FBX no sandbox | 0,0 cm e 0,4 cm |
| Fuzz do leitor: 60 mil arquivos mutados | 778 lidos, 59.222 rejeitados com erro controlado, 0 quedas |
| Fuzz do retarget: 4 mil arquivos válidos e absurdos | 0 exceções inesperadas, 0 números inválidos na saída |
| Guardas do `run_sandboxed.sh` | Recusa pasta de saída ocupada, tipo de arquivo errado e nome com caracteres perigosos |
| `ctest` | 345 de 345 |
| Partidas automáticas (normal, rápida, pênaltis, comemoração) | Passam; na comemoração, Arsenal 1-0 |
| Animação nova dentro do jogo | Vista em vídeo: o artilheiro (Özil) agacha, pula duas vezes com os braços para cima e termina com o soco no ar |

**Não verificado:**
- Nenhum arquivo real de captura de movimento (CMU, Mixamo) foi testado: os
  sites estão bloqueados daqui. Os testes usam animações do jogo exportadas e
  um esqueleto sintético diferente (pose em T, articulações extras, centímetros,
  eixo Y).
- A animação nova foi **feita por script**, não capturada de uma pessoa; serve
  para provar o caminho. Os pés escorregam alguns centímetros nela porque o
  script não trava os pés no chão.
- Windows e macOS: a suíte Python entra no CTest, mas só rodou no Linux.

## 5. Revisão de segurança (modo orientação, sem auditoria completa)

Fronteira de confiança: arquivos de animação baixados da internet → ferramentas
do desenvolvedor. O jogo em si não lê BVH, FBX nem glTF; só lê o `.anim` que o
conversor escreve, que contém apenas números e variáveis validadas por
expressão regular.

- **Nenhuma falha confirmada** no código novo. Reforços feitos durante a
  revisão: pasta de saída do Blender nova ou vazia; validação do nome do
  arquivo de entrada; variáveis do `.anim` com lista permitida de caracteres;
  recusa de sobrescrever arquivos sem `--force`.
- **Risco residual:** um FBX ou glTF malicioso que explore o código nativo do
  Blender. Mitigado pelo sandbox. A versão do Blender do Ubuntu é a 4.0.2, de
  *universe*, e a do bubblewrap teve uma correção revertida. Usar arquivos de
  fontes conhecidas.
- **Precisa de validação (fora do código novo):** o leitor de `.anim` do jogo
  (`src/utils/animation.cpp`) não valida o arquivo (usa `atof` e `.at()` sem
  tratar erro). Hoje isso não é fronteira de confiança, porque as animações
  são do próprio projeto. Se um dia o jogo aceitar pacotes de animação de
  terceiros (mods), esse leitor precisa de limites como os do `bvh.py`.

## 6. Achado de jogabilidade

Em ~15 partidas CPU contra CPU desta semana (5 e 20 minutos), **nenhuma teve
gol** (todas 0-0). Isso não foi investigado aqui, mas indica que a IA quase não
finaliza ou não converte, e deve entrar na lista de prioridades.

## 7. Próximo passo sugerido

- O dono baixa alguns arquivos BVH da CMU (ou FBX do Mixamo, conferindo os
  termos) no próprio computador e envia; eu converto e ajusto.
- Investigar por que CPU contra CPU não faz gols.
- IK dos pés (pés presos no chão) no motor, que melhora todas as animações.
