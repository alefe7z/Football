# Relatório de sessão — AAAA-MM-DD — <IA> — <assunto>

**Branch:** `<ia>/<assunto>` · **Commits:** `<hash curto>`, ...
**Base:** `master` em `<hash>`

## 1. Objetivo

O que foi pedido, em uma ou duas frases.

## 2. O que mudou

| Mudança | Arquivos | Por quê |
| --- | --- | --- |
| | | |

### Arquivos fora da minha área

Lista de arquivos da área da outra IA que precisei tocar, com o motivo. Escreva
"Nenhum" se não houver.

## 3. Verificação

| Verificação | Comando | Resultado |
| --- | --- | --- |
| Compilação | `cmake --build build -j4` | |
| Testes | `cd build && ctest -j4` | X de Y passando |
| Teste de fumaça | `../tests/run_menu_smoke.sh ...` | |
| Verificação visual | quadros com `GF_CAPTURE_DIRECTORY` | |

**Não verificado:** o que ficou sem teste e por quê.

## 4. Pendências e riscos

- Bugs conhecidos que ficaram.
- Decisões que o dono precisa tomar.

## 5. Interfaces novas ou alteradas

Funções, campos ou chaves de configuração que a outra IA pode usar (atualize
também a tabela de "Pontos de contato" em `DIVISAO-DE-TRABALHO.md`).

## 6. Recado para o outro agente

O que o próximo agente (o outro, ou você mesmo numa sessão nova, sem memória
desta) precisa saber antes de mexer: interfaces novas, decisões tomadas e o
porquê, armadilhas encontradas, o que você deixaria para ele fazer.

## 7. Próximo passo sugerido

Uma ou duas tarefas concretas.
