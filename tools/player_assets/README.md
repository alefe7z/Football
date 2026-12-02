# Corpo-base para produção de atletas

`athlete-base.obj` contém a superfície principal hm08 do MakeHuman
com pescoço, mãos e dedos. A versão incorporada tem 13.380 vértices e
13.378 faces. A conversão remove os objetos auxiliares, preserva os
quadriláteros e as coordenadas UV, e coloca a malha em metros, com
Z para cima, −Y para a frente e as solas na altura zero.

Na raiz do repositório, gere uma cena editável com o corpo-base e a malha
do Football lado a lado. A cena preserva os UVs do uniforme para usá-los
como referência durante o ajuste e a modelagem das roupas.

```sh
blender --background --factory-startup --python-exit-code 1 \
  --python tools/player_assets/prepare_scene.py -- /tmp/football-malhas
```

A pasta de saída contém `comparacao-malhas.blend` e
`comparacao-malhas.png`. A malha-base é um recurso de produção.
Para substituir um jogador em campo, ainda é preciso ajustar a pose de
referência, transferir os pesos do esqueleto, modelar o uniforme e adaptar
seus UVs ao molde atual. O OBJ conserva o UV anatômico do MakeHuman.

## Origem

A superfície vem do grupo `body` da malha MakeHuman hm08, publicada
sob CC0 1.0. O SHA-256 do OBJ original é
`8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c`.
A revisão usada é `a8bc2d54ff0ac92e78ff71431b1023eda42bf482`.
[Malha original](https://github.com/makehumancommunity/makehuman/blob/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/makehuman/data/3dobjs/base.obj) ·
[Licença e créditos](../face_assets/README.md)
