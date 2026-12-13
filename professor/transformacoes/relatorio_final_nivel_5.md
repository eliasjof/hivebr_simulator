<!-- hivebr:learning-report -->
<!-- ifmg-header -->

<!-- hivebr:report-identity -->
<table>
  <tr><td style="width:26%;color:#1e4d2e;font-weight:600;">Data</td><td>2026-12-12</td></tr>
  <tr><td style="color:#1e4d2e;font-weight:600;">Professor(a)</td><td>Modelo de resposta do professor</td></tr>
  <tr><td style="color:#1e4d2e;font-weight:600;">Matéria</td><td>Robótica e Automação</td></tr>
  <tr><td style="color:#1e4d2e;font-weight:600;">Turma</td><td>Turma de referência</td></tr>
  <tr><td style="color:#1e4d2e;font-weight:600;">Aluno(a)</td><td>Gabarito do nível 5</td></tr>
</table>
<!-- /hivebr:report-identity -->

# Relatório final — Nível 5 — Transformações e mapas

## 1) Introdução

Este relatório documenta o nível 5 da trilha HiveBr, dedicado às transformações
geométricas que ligam o referencial do robô ao referencial do mundo. O fio
condutor do nível é simples: um sensor nunca entrega coordenadas globais, e sim
medidas no seu próprio referencial. Para usar essas medidas em um mapa, é
preciso girá-las e transladá-las com uma matriz homogênea. A sequência começa
com uma rotação 2D de 36 raios de LiDAR, avança para a transformação homogênea
3D completa com roll, pitch, yaw e translação e termina no desafio de reconstruir
o mapa de uma pose e reapresentá-lo no referencial de outra pose da mesma rota.
O objetivo não é decorar fórmulas, mas entender o significado de cada bloco da
matriz, a ordem das operações e o papel da inversa em uma transformação rígida.

## 2) Desenvolvimento

A primeira atividade parte de uma varredura de 36 raios, cada um com um ângulo
e uma distância. A conversão local transforma `(ângulo, distância)` em
`(d·cos θ, d·sin θ)` e acrescenta a coordenada homogênea 1. A matriz 3x3 reúne
a rotação de 2x2 no canto superior esquerdo e a posição `(x, y)` na terceira
coluna. Multiplicar a matriz pelos pontos locais leva a nuvem ao mundo. A
conferência testa também a origem `(0, 0, 1)`, que precisa cair exatamente na
pose do robô; esse detalhe mostra por que a última linha `(0, 0, 1)` não é
decorativa, ela preserva a translação.

A segunda atividade repete a ideia em três dimensões. A rotação é montada como
`Rz @ Ry @ Rx`, ou seja, o ponto gira primeiro em torno de x, depois de y e por
fim de z, sempre no referencial do sensor. A translação entra na quarta coluna
de uma matriz 4x4 e a coordenada homogênea dos pontos é acrescentada antes da
multiplicação. A ordem importa: trocar `Rz @ Ry @ Rx` por `Rx @ Ry @ Rz` muda o
resultado sempre que mais de um ângulo é diferente de zero. A figura `mapa_3d.png`
mostra a nuvem antes e depois da transformação.

A terceira atividade é o desafio do LiDAR. Primeiro o mapa é montado no mundo
com a pose conhecida do robô A. Depois a mesma nuvem é apresentada no
referencial do robô B, que está mais adiante na rota. Para isso usa-se a inversa
da transformação rígida: a rotação transpõe-se e a translação vira `-Rᵀt`, o que
equivale a desfazer o giro antes de desfazer o deslocamento. A conferência exige
`inv(T_B) @ T_B ≈ I` e compara as duas vistas lado a lado no arquivo
`mapa_remap.png`. Se a inversa for montada como uma inversa genérica de matriz,
o resultado até pode coincidir numericamente, mas perde o significado
geométrico e fica mais caro de calcular.

## 3) Resultados e Discussão

### Atividades concluídas

| Nível | Atividade | Estrelas | XP |
| ---: | --- | ---: | ---: |
| 5 | Transformação 2D com matriz homogênea | 3/3 | 100 XP |
| 5 | Transformação 3D homogênea | 3/3 | 120 XP |
| 5 | Mapa do LiDAR visto de outra pose | 3/3 | 140 XP |

### Resultados por etapa

- **Transformação 2D:** o primeiro ponto da varredura caiu em
  `[2.572, 1.499]` no mundo, coerente com a pose e com o ângulo do raio. A
  origem do robô coincidiu com a pose dentro do erro de ponto flutuante e a
  nuvem formou o contorno esperado do ambiente.
- **Transformação 3D:** o primeiro ponto transformado ficou em
  `[2.363, 0.998, 0.887]`. A parte de rotação permaneceu ortogonal
  (`R @ Rᵀ ≈ I`) e o determinante ficou igual a 1, confirmando que não houve
  reflexão nem escala acidental.
- **Remapeamento:** o centroide da nuvem no referencial do robô B ficou em
  `[-1.042, -2.621]`, como esperado para uma pose à frente na rota. O produto
  `inv(T_B) @ T_B` ficou próximo da identidade e as duas vistas mantiveram a
  mesma geometria, apenas com outra origem e outra orientação.

A comparação entre as etapas mostra que a matriz homogênea é uma forma
compacta de guardar rotação e translação juntas. O erro mais comum foi esquecer
a coordenada 1 nos pontos: sem ela, a translação não é aplicada e a nuvem fica
girando em torno da origem errada. O segundo erro foi inverter a ordem das
rotações. O terceiro foi usar `-R @ t` em vez de `-Rᵀ @ t` na inversa. Cada um
desses erros aparece de forma diferente na figura, o que ajuda a diagnosticar o
problema sem precisar decorar o resultado.

### Figuras e capturas

As figuras `mapa_2d.png`, `mapa_3d.png` e `mapa_remap.png` registram,
respectivamente, a nuvem 2D no mundo, a nuvem 3D girada e transladada e as duas
vistas do mesmo mapa em poses diferentes. Na aba Figuras, cada imagem recebeu
uma legenda própria explicando qual transformação foi aplicada, e a posição da
legenda foi escolhida para não cobrir os eixos. As capturas da simulação
mostram o robô na pose de origem e o mesmo ambiente visto do ponto mais adiante
da rota.

## 4) Conclusão

O nível 5 cumpriu o objetivo de construir a base geométrica que sustenta tanto o
mapeamento quanto a cinemática dos manipuladores. A rotação 2D mostrou o papel
da matriz 3x3; a transformação 3D acrescentou a terceira dimensão e a ordem das
rotações; o remapeamento consolidou a ideia de inversa rígida e de mudança de
referencial. A principal dificuldade foi visualizar que a mesma nuvem pode ser
descrita em dois referenciais sem perder nenhuma informação, e a principal
aprendizagem foi perceber que toda transformação homogênea tem uma leitura
geométrica clara: girar, transladar e, quando necessário, desfazer as duas
operações na ordem inversa.

## 5) Referências

- Material da trilha HiveBr, nível 5: transformações e mapas.
- Documentação do simulador HiveBr sobre LiDAR e poses dos robôs.
- Notas de aula sobre coordenadas homogêneas e transformações rígidas.
- Craig, J. J. Introduction to Robotics: Mechanics and Control. Pearson.
