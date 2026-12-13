
-- é possível acrescentar um example para utilizar a biblioteca ompl junto com o simulador?

- exemplo com pure pursuit

- colocar a identificação das caixa 1, 2, 3 na parede lateral da caixa. adicione o referencial da base {0}. — concluído (numeração depois removida a pedido)
- verificar botaão para gravação das capturas e gerar video — concluído
-
- ainda há um erro no momemnto de colapsar e retornar a aba de relatórios, corrija. — concluído
- 
- coloque como padrão a tela da simulação para em torno de 7.5m x 5m para visualizar melhor os robôs, dessa forma diminua o grid. No final o espaço que tenho para os robôs é pequeno em torno de 15cm. ajuste para ficar melhor.
continue o que estava sendo feito


- é neessário no modo aluno do aprender bloquear o usuário clicar com o botão direito do mouse (pois aparece a opção de copiar, colar e enviar para a IA)
---

# Plano: organização dos exemplos + gamificação educacional

## Objetivo

Organizar a galeria de exemplos por categoria e criar uma trilha de aprendizagem
gamificada, com níveis, atividades, objetivos verificáveis, XP, medalhas e
progresso persistente. A sequência pedagógica vai do ensino técnico à graduação.

A avaliação de viabilidade é positiva: o catálogo já é um módulo de dados, a
galeria já tem busca/filtros, o runner devolve `ok`/`stopped`/`error`/`files`,
os frames trazem `line_error`, `lap_count`, `best_lap`, `finished` e
`collisions_total`, e o `localStorage` já é usado com chaves versionadas.

Limitação principal: não há backend. O progresso fica no navegador do aluno.
Para uso em sala, a solução é exportar/importar JSON; para nota oficial, será
necessário um backend ou assinatura de submissão.

## Decisão de arquitetura

- O **catálogo** continua sendo a lista de exemplos (`web/src/examples/catalog.js`).
- O **currículo** fica separado em `web/src/learning/`, referenciando exemplos por `id`.
- A **validação** é feita por comportamento (frames/telemetria/arquivos), não por
  texto do código.
- O **progresso** usa `localStorage` com a chave versionada
  `hivebr.web.learning.v1`, seguindo o padrão de `hivebr.web.prefs.v1`.
- A sequência é **recomendada, não bloqueante**: todos os níveis ficam visíveis,
  com o próximo passo em destaque. Bloqueio rígido só nos desafios de conclusão,
  se for desejado depois.

## Fase 1 — Organização por categoria

Status: concluída nesta rodada.

- [x] Adicionar `category`, `level` e `order` a cada entrada do catálogo.
- [x] Exportar `CATEGORY_IDS` e `LEVEL_IDS` em `catalog.js`.
- [x] Devolver os novos campos em `getCatalog()`.
- [x] Adicionar filtros de categoria e nível na galeria (`ExamplesModal.vue`).
- [x] Agrupar os cards por categoria, ordenando por nível e ordem.
- [x] Mostrar selo de nível em cada card.
- [x] Criar rótulos de categoria/nível em `pt-BR.js` e `en.js`.
- [x] Testar que todo exemplo tem categoria, nível e ordem válidos.

### Taxonomia adotada

| Categoria | Exemplos | Nível |
|---|---|---|
| Fundamentos | `demonstracao`, `inicio_rapido`, `importando_modulo` | 1 |
| Percepção e obstáculos | `lidar_desvio` | 2 |
| Seguidores de linha | `seguidor_de_linha`, `line_follower`, `multi_line_follower`, `run_hexagonal_holonomic_line_follower` | 2–4 |
| Locomoção e cinemática | `holonomico`, `run_hexagonal_holonomic` | 3 |
| Controle e navegação | `controle_robodiferencial`, `run_holonomic` | 3 |
| Enxame e multi-robô | `swarm_descentralizado`, `swarm_centralizado`, `decentralized_swarm`, `multi_robot_differential`, `decentralized_multiprocess` | 2–4 |

## Fase 2 — Estrutura de progresso e gamificação

Status: estrutura concluída nesta rodada; conteúdo completo fica para a Fase 3.

- [x] Criar `web/src/learning/curriculum.js` com níveis, trilhas e atividades.
- [x] Criar `web/src/learning/progress.js` com XP, medalhas, atividade ativa,
      persistência, reset e exportar/importar JSON.
- [x] Criar `web/src/learning/validate.js` com checagens puras por objetivo.
- [x] Acumular evidências de execução no `store.js` (frames + `finished`).
- [x] Avaliar a atividade ativa durante a telemetria e ao final da execução.
- [x] Criar `LearningModal.vue` com trilha por nível, progresso, atividades e medalhas.
- [x] Adicionar entrada “Aprender” na barra de ferramentas.
- [x] Registrar `store.modals.learning`.
- [x] Criar testes unitários de validação e de integridade do currículo.

### Modelo de dados do progresso

```js
// localStorage: hivebr.web.learning.v1
{
  v: 1,
  xp: 0,
  activeId: null,
  activities: {
    'linha-chegada': {
      done: true,
      stars: 3,
      at: 1699999999999,
      evidence: { laps: 1, bestLap: 18.4, maxLineError: 0.03, collisions: 0 }
    }
  },
  badges: ['primeiro-passo', 'piloto-de-linha'],
  updatedAt: 1699999999999
}
```

### Objetivos suportados hoje

| Objetivo | Fonte |
|---|---|
| `run_ok` | `finished.ok` |
| `finish_lap` | `lap_count` dos frames |
| `lap_time_max` | `best_lap` |
| `line_error_max` | `line_error` acumulado |
| `no_collision` | `collisions_total` |
| `file_exists` | `finished.files` |
| `figure_min` | `store.figures` |
| `report_saved` | `store.reports` |
| `capture_saved` | `store.captures` |
| `console_has` | linhas do console |
| `visit_points` | trilha passa pelos pontos na ordem |
| `points_covered` | trilhas da frota cobrem todos os pontos |
| `robot_reach` | robô `i` atinge `targets[i]` |
| `coverage_min` | fração mínima de células cobertas |
| `report_rubric` | relatório final com marcador, seções e prosa |

## Fase 3 — Propostas de atividades (para aprovação)

Status: **concluída**. As ondas 3.1–3.4 foram aprovadas e implementadas juntas:
15 templates novos em PT/EN, 19 atividades no currículo, medalhas e conquistas
com emoji. A seção “Status de implementação” abaixo registra os detalhes e a
validação.

### Princípio: toda atividade exige mudar o código

Cada atividade segue o mesmo contrato:

1. Carrega um template com cabeçalho de atividade, um alvo explícito e blocos
   `# TODO` (ou `# COMPLETE`).
2. O aluno **edita o código** para cumprir o alvo; executar o exemplo original
   não basta.
3. A validação olha o **comportamento** (frames, trilha, telemetria, arquivos,
   figuras, console), não o texto do código.
4. A entrega é uma evidência concreta: trajetória, figura, arquivo ou saída.
5. A conclusão dá XP, estrelas e medalha.

Nas atividades de Python, o próprio template traz testes (`assert`) e imprime
`TUDO CERTO` quando o aluno completa as funções. Nas atividades com simulador,
o robô precisa atingir o alvo, completar a volta, desviar etc.

### Nova grade de níveis e trilhas

| Nível | Tema | Trilhas | Sequência de sala |
|---|---|---|---|
| 1 | Python e visualização | `python`, `fundamentos` | tipos, operações, numpy, matrizes, plot |
| 2 | Cinemática e controle | `cinematica`, `navegacao` | vx/vy, v/ω, chegar ao alvo |
| 3 | Percepção e desvio | `navegacao`, `percepcao` | chegar com orientação, APF com LiDAR |
| 4 | Planejamento de caminho | `planejamento`, `multirobo`, `projeto` | BFS, A*, RRT, RRT*, curvas paramétricas |
| 5 | Transformações e mapas | `transformacoes`, `projeto` | rotação 2D, matriz homogênea 3D e mapa do LiDAR em outra pose |
| 6 | Manipuladores 3D | `manipulador`, `projeto` | tabela DH, URDF, matrizes e célula SCARA |
| 7 | Seguidor de linha | `linha`, `projeto` | bang-bang, proporcional, adaptativo, PID e relatório final |

A sequência continua **recomendada, não bloqueante**. O nível 2 cobre
cinemática e navegação; o nível 5 introduz as transformações homogêneas que
sustentam o manipulador do nível 6; o nível 7 reúne todos os exercícios do
seguidor de linha, com um projeto final feito no relatório.

Categorias novas no catálogo: `python` e `planejamento`. As demais atividades
reaproveitam `locomocao`, `controle`, `percepcao` e `linha`.

### Medalhas e conquistas (com emojis)

As três medalhas atuais já receberam emoji. A lista completa proposta é:

| Medalha | Emoji | Como obter | Atividade |
|---|---|---|---|
| Primeiro passo | 🥇 | executar o primeiro exemplo | `primeiro-movimento` |
| Pythonista | 🐍 | concluir tipos e operações | `python-tipos` |
| Mestre das matrizes | 🔢 | concluir numpy/matrizes | `python-numpy` |
| Visualizador | 📈 | plotar e salvar uma trajetória | `python-plot` |
| Holonômico | 🛞 | chegar ao alvo com vx/vy | `holonomico-vxvy` |
| Diferencial | ⚙️ | controlar v/ω | `diferencial-vomega` |
| Alvo alcançado | 🎯 | chegar ao alvo | `chegar-alvo` |
| Orientação | 🧭 | chegar com orientação | `chegar-alvo-orientacao` |
| Piloto de linha | 🏁 | completar uma volta e parar na faixa de chegada | `linha-chegada` |
| Bang-bang | ⚡ | seguir linha com bang-bang | `linha-bangbang` |
| Proporcional | 📏 | seguir linha com controle proporcional | `linha-proporcional` |
| Desviador | 🛡️ | desviar sem colidir | `desvio-limpo` |
| Campo potencial | 🧲 | APF com LiDAR | `apf-lidar` |
| Escape | 🌀 | sair de um mínimo local | `apf-minimo-local` |
| BFS | 🗺️ | planejar com BFS | `grid-bfs` |
| A* | ⭐ | planejar com A* | `grid-astar` |
| RRT | 🌳 | planejar com RRT | `rrt` |
| RRT* | ✨ | planejar com RRT* | `rrt-star` |
| Curvas | 〰️ | otimizar curva paramétrica | `curvas-parametricas` |
| Planejador | 🧠 | concluir todos os planejadores | conquista agregada |
| Mestre HiveBr | 🏆 | concluir o currículo | conquista agregada |

As duas conquistas agregadas exigem um pequeno conceito novo: uma lista de
`achievements` avaliada após cada conclusão (ex.: todos os `grid-*`, `rrt*` e
`curvas-parametricas` concluídos → 🧠; todas as atividades → 🏆).

### Objetivos novos necessários

Os objetivos atuais cobrem execução, voltas, linha, colisão, arquivos, figuras,
relatórios, capturas e console. Para as atividades novas faltam metas
geométricas e de desempenho:

| Objetivo | Verifica | Evidência necessária |
|---|---|---|
| `reach_goal` | distância mínima até `(x, y)` ≤ `tolerance` | trilha do robô |
| `orientation_error_max` | `|wrap(theta - theta_goal)|` ≤ `value` no ponto mais próximo do alvo | trilha + `theta` |
| `time_max` | tempo até atingir o alvo ≤ `value` | `reachTime` ou `t` |
| `path_length_max` | comprimento percorrido até o alvo ≤ `value` | trilha |
| `min_travel` | comprimento percorrido ≥ `value` (garante que andou) | trilha |
| `waypoint_count_min` | nº de waypoints definidos ≥ `n` | `frame.waypoints` |
| `robot_count` | nº de robôs ≥ `n` | `frame.robots` |
| `code_uses` | fonte contém um token (secundário) | código da aba ativa |

`code_uses` é **secundário**: nunca será o único objetivo de uma atividade,
porque é fácil de burlar. A validação principal é sempre comportamental.

### Como a validação vai funcionar

A trilha resolve quase tudo sem mexer na serialização Python. O `store.js`
passa a acumular, além do que já acumula:

```js
// store.js — evidência acumulada (novos campos)
runEvidence = {
  t, robots, collisions, maxLineError, lineSamples, laps, bestLap,
  finished, finishTime,
  trails: [ [{ x, y, theta, t }, ...], ... ], // ~10 Hz, limite ~3000 pontos
  wpTotal, waypointCount,
  reachTime,          // primeiro instante dentro da tolerância do alvo
  pathLengthAtGoal,   // comprimento percorrido até o alvo
}
```

- `reach_goal`: menor distância da trilha até `(x, y)` ≤ `tolerance`.
  Ao cruzar a tolerância, grava `reachTime` e `pathLengthAtGoal`.
- `orientation_error_max`: entre os pontos dentro da tolerância de `(x, y)`,
  usa o mais próximo (ou o último) e compara `theta` com `theta_goal`.
- `time_max`: usa `reachTime` quando existe; senão, `t`.
- `path_length_max`: usa `pathLengthAtGoal` quando existe; senão, o comprimento
  total da trilha.
- `min_travel`: comprimento total da trilha ≥ `value`.
- `waypoint_count_min`: `waypointCount` (cache de `frame.waypoints`) ≥ `n`.

A amostragem da trilha é feita no cliente, a cada ~0,1 s de simulação, com
limite de pontos para não crescer sem controle. Não é necessário alterar o
`serialize.py`.

### Templates novos necessários

Todos precisam de versão PT (`web/templates/`) e EN (`web/templates/en/`) e de
entrada no catálogo com `category`, `level` e `order`.

| Template | Base | Simulador? | Objetivo |
|---|---|---|---|
| `python_tipos.py` | novo | não | tipos, operações, funções, `print` |
| `python_numpy.py` | novo | não | arrays, matrizes, rotação, plot |
| `python_plot.py` | novo | não | matplotlib e figura salva |
| `cinematica_holonomica.py` | `holonomico.py` | sim | `vx`/`vy` |
| `cinematica_diferencial.py` | `controle_robodiferencial.py` | sim | `v`/`omega` |
| `ir_para_alvo.py` | novo | sim | go-to-goal |
| `ir_para_pose.py` | novo | sim | go-to-pose com orientação |
| `apf_lidar.py` | `lidar_desvio.py` | sim | campo potencial explícito |
| `linha_bangbang.py` | `seguidor_de_linha.py` | sim | controle bang-bang |
| `linha_proporcional.py` | `seguidor_de_linha.py` | sim | controle proporcional |
| `grid_bfs.py` | novo | sim | BFS + waypoints |
| `grid_astar.py` | novo | sim | A* + waypoints |
| `rrt.py` | novo | sim | RRT + waypoints |
| `rrt_star.py` | novo | sim | RRT* + waypoints |
| `curvas_parametricas.py` | novo | sim | Bézier/spline + otimização |

São 15 templates × 2 idiomas = 30 arquivos. Por isso a implementação é
proposta em ondas (ver abaixo).

### Atividades propostas, na ordem da sala de aula

#### Etapa 1 — Python: tipos, operações, numpy, matrizes e plot

**A1.1 · 🐍 Tipos e operações** (`python-tipos`)
- Nível 1 · trilha `python` · template novo `python_tipos.py` (sem simulador).
- **Modificação:** completar `distancia_total()`, `velocidade_media()` e
  `converter_kmh()`; usar os cinco valores de `DISTANCIAS` e `TEMPOS`; imprimir
  com duas casas decimais.
- **Validação:** `run_ok`; `console_has: "TUDO CERTO"` (testes embutidos).
- **Entrega:** saída do console.
- **XP/medalha:** 40 XP · 🐍 Pythonista · esforço S (30–45 min).

**A1.2 · 🔢 NumPy e matrizes** (`python-numpy`)
- Nível 1 · trilha `python` · template novo `python_numpy.py`.
- **Modificação:** criar arrays, calcular média/desvio, montar a matriz de
  rotação `R(θ)`, aplicar a um vetor em `rotacionar()` e plotar antes/depois.
- **Validação:** `run_ok`; `console_has: "TUDO CERTO"`; `figure_min: 1`.
- **Entrega:** console + figura.
- **XP/medalha:** 50 XP · 🔢 Mestre das matrizes · esforço S/M.

**A1.3 · 📈 Plotando a trajetória** (`python-plot`)
- Nível 1 · trilha `python` · template novo `python_plot.py`.
- **Modificação:** implementar `trajetoria(t)` (círculo ou lemniscata), plotar
  com rótulos e legenda e salvar `trajetoria.png`.
- **Validação:** `run_ok`; `figure_min: 1`; `file_exists: "trajetoria.png"`;
  `console_has: "FIGURA SALVA"`.
- **Entrega:** figura + arquivo.
- **XP/medalha:** 50 XP · 📈 Visualizador · esforço S.

#### Etapa 2 — Cinemática: vx/vy e v/ω

**A2.1 · 🛞 Holonômico: vx e vy** (`holonomico-vxvy`)
- Nível 2 · trilha `cinematica` · template novo `cinematica_holonomica.py`,
  baseado em `holonomico.py`.
- **Modificação:** completar `controlador_holonomico()` com `vx = K*dx` e
  `vy = K*dy`; trocar `ALVO` para `(12, 8)`; respeitar `VELOCIDADE_MAXIMA`.
- **Validação:** `run_ok`; `reach_goal {x: 12, y: 8, tolerance: 0.4}`;
  `time_max: 25`; `no_collision`.
- **Estrelas:** `time_max: 18`; `path_length_max: 15`.
- **XP/medalha:** 60 XP · 🛞 Holonômico · esforço M.

**A2.2 · ⚙️ Diferencial: v e ω** (`diferencial-vomega`)
- Nível 2 · trilha `cinematica` · template novo `cinematica_diferencial.py`,
  baseado em `controle_robodiferencial.py`.
- **Modificação:** completar o modelo uniciclo: `v` e `omega` para descrever um
  arco/círculo de raio `R`; trocar `V` e `OMEGA`; comparar com o holonômico.
- **Validação:** `run_ok`; `reach_goal {x, y, tolerance: 0.4}`; `time_max`;
  `no_collision`.
- **Estrelas:** `path_length_max`; `time_max` mais curto.
- **XP/medalha:** 60 XP · ⚙️ Diferencial · esforço M.

#### Etapa 3 — Chegar ao alvo

**A2.3 · 🎯 Chegar ao alvo** (`chegar-alvo`)
- Nível 2 · trilha `navegacao` · template novo `ir_para_alvo.py`.
- **Modificação:** implementar go-to-goal: `dist`, `ang`,
  `v = min(VMAX, KP_DIST*dist)` e `omega = KP_ANG*ang`; trocar `ALVO` e ajustar
  os ganhos.
- **Validação:** `run_ok`; `reach_goal {x: 12, y: 9, tolerance: 0.35}`;
  `time_max: 30`; `no_collision`.
- **Estrelas:** `time_max: 22`; `path_length_max: 16`.
- **XP/medalha:** 70 XP · 🎯 Alvo alcançado · esforço M.

#### Etapa 4 — Chegar ao alvo com orientação

**A3.1 · 🧭 Chegar ao alvo com orientação** (`chegar-alvo-orientacao`)
- Nível 3 · trilha `navegacao` · template novo `ir_para_pose.py`.
- **Modificação:** usar waypoint `[x, y, theta]` e implementar controle de
  posição + orientação (duas etapas ou Kanayama simplificado); ajustar
  `K_ALPHA` e `K_BETA`.
- **Validação:** `run_ok`; `reach_goal {x, y, tolerance: 0.35}`;
  `orientation_error_max {x, y, theta, tolerance: 0.35, value: 0.175}` (10°);
  `no_collision`.
- **Estrelas:** `orientation_error_max` em 5°; `time_max`.
- **XP/medalha:** 80 XP · 🧭 Orientação · esforço M/L.

#### Etapa 5 — Desvio com campo potencial artificial e LiDAR

**A3.2 · 🧲 Campo potencial artificial com LiDAR** (`apf-lidar`)
- Nível 3 · trilha `percepcao` · template novo `apf_lidar.py`, baseado em
  `lidar_desvio.py`.
- **Modificação:** separar `forca_atrativa()` e `forca_repulsiva()`; completar
  o somatório dos raios; adicionar um quarto obstáculo; ajustar `K_ATR`,
  `K_REP` e `D0`.
- **Validação:** `run_ok`; `reach_goal {x: 17, y: 6, tolerance: 0.5}`;
  `no_collision`; `time_max: 45`.
- **Estrelas:** `time_max: 35`; `path_length_max`.
- **XP/medalha:** 90 XP · 🧲 Campo potencial · esforço L.

**A3.3 · 🌀 Escapando de mínimos locais** (`apf-minimo-local`, optativa)
- Nível 3/4 · trilha `percepcao` · mesmo template `apf_lidar.py`.
- **Modificação:** adicionar componente tangencial (ou perturbação) quando a
  repulsão saturar; criar um corredor com obstáculos que forme mínimo local.
- **Validação:** `run_ok`; `reach_goal`; `no_collision`.
- **XP/medalha:** 100 XP · 🌀 Escape · esforço L.

#### Etapa 6 — Seguidor de linha (nível 6 dedicado)

**A6.1 · ⚡ Seguidor bang-bang** (`linha-bangbang`)
- Nível 6 · trilha `linha` · template novo `linha_bangbang.py`, simplificado de
  `seguidor_de_linha.py`.
- **Modificação:** completar o bloco: se `erro > LIMIAR`, `omega = +OMEGA`;
  se `erro < -LIMIAR`, `omega = -OMEGA`; senão `omega = 0`; ajustar `OMEGA` e
  `LIMIAR`.
- **Validação:** `run_ok`; `finish_lap {laps: 1}`; `no_collision`.
- **Estrelas:** `lap_time_max: 40`; `line_error_max: 0.55`.
- **XP/medalha:** 60 XP · ⚡ Bang-bang · esforço M.

**A6.2 · 📏 Seguidor proporcional** (`linha-proporcional`)
- Nível 6 · trilha `linha` · template novo `linha_proporcional.py`.
- **Modificação:** implementar `omega = KP * erro`; ajustar `KP`; comparar com
  o bang-bang na mesma pista.
- **Validação:** `run_ok`; `finish_lap {laps: 1}`; `line_error_max: 0.30`.
- **Estrelas:** `lap_time_max: 35`; `line_error_max: 0.26`.
- **XP/medalha:** 70 XP · 📏 Proporcional · esforço M.

#### Etapa 7 — Planejamento de caminho (nível avançado)

**A4.1 · 🗺️ BFS no grid** (`grid-bfs`)
- Nível 4 · trilha `planejamento` · template novo `grid_bfs.py`.
- **Modificação:** completar `bfs()` (fila, vizinhos 4/8, grade de ocupação) e
  `reconstruir_caminho()`; converter o caminho em waypoints para o robô.
- **Validação:** `run_ok`; `reach_goal`; `no_collision`;
  `console_has: "caminho="`.
- **Estrelas:** `path_length_max`; `time_max`.
- **XP/medalha:** 100 XP · 🗺️ BFS · esforço L.

**A4.2 · ⭐ A* no grid** (`grid-astar`)
- Nível 4 · trilha `planejamento` · template novo `grid_astar.py`.
- **Modificação:** implementar `heuristica()` (Manhattan/Euclidiana), fila de
  prioridade e custos `g`/`f`; comparar nós expandidos com o BFS.
- **Validação:** `run_ok`; `reach_goal`; `no_collision`;
  `console_has: "expandidos="`.
- **Estrelas:** `path_length_max`; `time_max`.
- **XP/medalha:** 110 XP · ⭐ A* · esforço L.

**A4.3 · 🌳 RRT** (`rrt`)
- Nível 4 · trilha `planejamento` · template novo `rrt.py`.
- **Modificação:** implementar `amostrar()`, `mais_proximo()`, `steer()`,
  `sem_colisao()` e viés para o alvo; plotar árvore + caminho.
- **Validação:** `run_ok`; `reach_goal`; `no_collision`; `figure_min: 1`.
- **Estrelas:** `path_length_max`; `time_max`.
- **XP/medalha:** 120 XP · 🌳 RRT · esforço L.

**A4.4 · ✨ RRT\*** (`rrt-star`)
- Nível 4 · trilha `planejamento` · template novo `rrt_star.py`.
- **Modificação:** adicionar `choose_parent()` e `rewire()` ao RRT; comparar o
  comprimento do caminho com o RRT.
- **Validação:** `run_ok`; `reach_goal`; `no_collision`; `figure_min: 1`.
- **Estrelas:** `path_length_max` (limiar calibrado entre RRT e RRT*);
  `time_max`.
- **XP/medalha:** 130 XP · ✨ RRT* · esforço XL.

**A4.5 · 〰️ Otimização com curvas paramétricas** (`curvas-parametricas`)
- Nível 4 · trilha `planejamento` · template novo `curvas_parametricas.py`.
- **Modificação:** implementar Bézier/B-spline `curva(pontos, t)`; otimizar os
  pontos de controle (comprimento + curvatura + repulsão dos obstáculos) com
  `scipy.optimize.minimize` ou descida de coordenadas; publicar waypoints.
- **Validação:** `run_ok`; `reach_goal`; `no_collision`;
  `path_length_max`; `figure_min: 1`.
- **Estrelas:** `path_length_max` mais curto; `time_max`.
- **XP/medalha:** 140 XP · 〰️ Curvas · esforço XL.

### Ordem de implementação sugerida

| Onda | Conteúdo | Dependências | Esforço |
|---|---|---|---|
| 3.1 | Nível 1: 3 atividades de Python + emojis | `console_has`, `figure_min`, `file_exists` | S/M |
| 3.2 | Nível 2: cinemática, alvo e linha (5 atividades) | trilha, `reach_goal`, `time_max`, `path_length_max` | M/L |
| 3.3 | Nível 3: orientação + APF (2–3 atividades) | `orientation_error_max`, calibração do APF | L |
| 3.4 | Nível 4: BFS, A*, RRT, RRT*, curvas (5 atividades) | templates de planejamento, figuras | XL |

Cada onda inclui templates PT/EN, entradas no catálogo, chaves de i18n,
medalhas, testes unitários e um teste headless de fumaça.

### Critérios de aceite da Fase 3

- Toda atividade nova tem template com `# TODO` e alvo explícito.
- O template original **não** passa na atividade sem edição (exceto o warm-up
  `primeiro-movimento`).
- Os objetivos são comportamentais; `code_uses` nunca é o único objetivo.
- XP, medalhas e estrelas persistem e aparecem com emoji no modal e no toast.
- `npm run test:i18n`, `npm run test:examples` e
  `node --test tests/learning/learning.test.mjs` passam.
- `npx vite build` passa.
- Um teste headless inicia ao menos uma atividade por nível, executa, conclui,
  recarrega e confere a persistência.

### Decisões aprovadas

1. Grade de níveis/trilhas e as 16 atividades (15 obrigatórias + 1 optativa):
   aprovadas.
2. Implementação: **todas as ondas de uma vez** (3.1 a 3.4).
3. `apf-minimo-local` e `curvas-parametricas` mantidas (a primeira optativa, a
   segunda obrigatória no nível 4).
4. `XP_THRESHOLDS = [0, 200, 500, 900]`.
5. Conquistas agregadas 🧠 Planejador e 🏆 Mestre HiveBr: aprovadas.

## Fase 3 — Status de implementação

Status: **concluída e validada**.

### Checklist

- [x] `validate.js`: `wrapAngle`, `trailOf`, `trailLength`, `trailMinDistance` e
      os objetivos `reach_goal`, `orientation_error_max`, `time_max`,
      `path_length_max`, `min_travel`, `waypoint_count_min`, `robot_count` e
      `code_uses` (secundário).
- [x] `progress.js`: XP `[0, 200, 500, 900]`, persistência de conquistas,
      `hasAchievement`, `syncAchievements` e retorno de conquistas em
      `completeActivity`.
- [x] `curriculum.js`: 8 trilhas, 19 atividades e `ACHIEVEMENTS`, com dicas,
      metas, estrelas e medalhas.
- [x] `store.js`: trilha por robô (~10 Hz), comprimento percorrido, instante e
      comprimento no alvo, waypoints, `runSource`/`runGoal`,
      `learningSnapshot()` e toasts de conquista.
- [x] `LearningModal.vue`: rótulos dos novos objetivos, checklist ao vivo,
      seção de conquistas e `data-activity-id` para testes.
- [x] 15 templates PT em `web/templates/` e 15 espelhos EN em
      `web/templates/en/`.
- [x] Catálogo com as 15 entradas, `category`, `level`, `order`, metadados PT/EN
      e as categorias novas `python` e `planejamento`.
- [x] i18n PT/EN com paridade de chaves e parâmetros; emojis nas medalhas e
      conquistas.
- [x] Testes unitários de currículo, objetivos, trilha, sequência de sala e
      conquistas.
- [x] Teste headless focado (`web/tests/e2e/learning.e2e.mjs`, via
      `npm run test:learning`): uma atividade por nível é iniciada, editada,
      executada, concluída e recarregada.

### Templates e atividades entregues

| Nível | Template | Atividade | Objetivo principal |
|---|---|---|---|
| 1 | `python_tipos.py` | `python-tipos` | `console_has: TUDO CERTO` |
| 1 | `python_numpy.py` | `python-numpy` | `console_has` + `figure_min` |
| 1 | `python_plot.py` | `python-plot` | figura + `trajetoria.png` |
| 2 | `cinematica_holonomica.py` | `holonomico-vxvy` | `reach_goal (12, 8)` |
| 2 | `cinematica_diferencial.py` | `diferencial-vomega` | `reach_goal (14, 6)` |
| 2 | `ir_para_alvo.py` | `chegar-alvo` | `reach_goal (12, 9)` |
| 2 | `linha_bangbang.py` | `linha-bangbang` | `finish_lap` |
| 2 | `linha_proporcional.py` | `linha-proporcional` | `finish_lap` + erro |
| 3 | `ir_para_pose.py` | `chegar-alvo-orientacao` | posição + orientação |
| 3 | `apf_lidar.py` | `apf-lidar` | `reach_goal` sem colisão |
| 4 | `grid_bfs.py` | `grid-bfs` | caminho + waypoints |
| 4 | `grid_astar.py` | `grid-astar` | caminho + `expandidos=` |
| 4 | `rrt.py` | `rrt` | caminho + figura |
| 4 | `rrt_star.py` | `rrt-star` | caminho otimizado + figura |
| 4 | `curvas_parametricas.py` | `curvas-parametricas` | curva de Bézier otimizada |

### Limiares calibrados

Os valores foram medidos com as soluções de referência no harness Python e
ajustados para exigir a modificação do código sem punir pequenas variações de
controlador.

> **Nota:** os comprimentos desta tabela foram calibrados na arena anterior de
> 20 m × 12 m. Com a arena padrão de 7,5 m × 5 m, os limiares espaciais foram
> reescalados por 0,375 (por exemplo, 22 m passou a 8,25 m).

| Atividade | Métrica | Limiar |
|---|---|---|
| `linha-bangbang` | erro máximo de linha (estrela) | 0,55 |
| `linha-proporcional` | erro máximo de linha (meta) | 0,30 |
| `linha-proporcional` | erro máximo de linha (estrela) | 0,26 |
| `holonomico-vxvy` | tempo (meta/estrela) | 25 s / 18 s |
| `diferencial-vomega` | tempo (estrela) | 25 s |
| `chegar-alvo` | tempo (meta/estrela) | 30 s / 22 s |
| `chegar-alvo-orientacao` | erro angular (meta/estrela) | 0,175 / 0,087 rad |
| `apf-lidar` | tempo (meta/estrela) | 45 s / 35 s |
| `grid-bfs` / `grid-astar` | comprimento (estrela) | 22 m |
| `grid-bfs` / `grid-astar` | tempo (estrela) | 30 s |
| `rrt` / `rrt-star` / `curvas` | comprimento (estrela) | 22 m / 22 m / 20 m |

O erro de linha é quantizado pelo motor em 0, 0,25 e 0,5; por isso os limiares
ficam logo acima desses degraus, e não em valores contínuos pequenos.

### Validação comportamental (harness Python)

Soluções de referência (frames reais do simulador):

| Atividade | Resultado |
|---|---|
| `cinematica_holonomica` | alvo (11,83; 7,90), 8,49 s, 11,47 m |
| `cinematica_diferencial` | alvo (13,82; 5,94), 13,05 s, 12,46 m |
| `ir_para_alvo` | alvo (11,84; 8,88), 10,56 s, 12,04 m |
| `ir_para_pose` | alvo (11,92; 7,95), θ ≈ 1,522 rad, 13,95 s |
| `apf_lidar` | alvo (16,82; 6,16), 23,1 s, 17,84 m, 0 colisões |
| `linha_bangbang` | 1 volta em 31,56 s |
| `linha_proporcional` | 1 volta em 30,21–32,19 s |
| `grid_bfs` | (17,11; 9,11), 28,26 s, 18,39 m |
| `grid_astar` | (17,11; 9,11), 28,41 s, 18,29 m, 198 expandidos |
| `rrt` | (16,70; 8,72), 32,25 s, 21,80 m, 1 figura |
| `rrt_star` | (16,70; 8,72), 25,35 s, 20,22 m, 1 figura |
| `curvas_parametricas` | (16,86; 8,86), 22,44 s, 16,98 m, 1 figura |

Templates **sem** a modificação:

| Atividade | Resultado |
|---|---|
| `python_tipos` / `python_numpy` / `python_plot` | `NotImplementedError` |
| `cinematica_holonomica` | robô parado; não chega ao alvo |
| `cinematica_diferencial` | robô parado; não chega ao alvo |
| `ir_para_alvo` / `ir_para_pose` | robô parado; não chega ao alvo |
| `apf_lidar` | para em (6,20; 6,00) com 1 colisão |
| `linha_bangbang` / `linha_proporcional` | 0 voltas; sai da pista em ~4 s |
| `grid_bfs` / `grid_astar` | sem caminho; não chega ao alvo |
| `rrt` / `rrt_star` | sem árvore; não chega ao alvo |
| `curvas_parametricas` | curva `[INICIO, INICIO]`; não chega ao alvo |

### Validação desta fase

- `node --test` (learning, examples, i18n, utils, canvas, tokens): 34/34.
- `npx vite build`: concluído.
- `python -m py_compile` nos 66 templates PT/EN: OK.
- Paridade AST PT/EN dos 15 pares novos: OK.
- Teste headless `learning.e2e.mjs`: 5/5 (4 atividades + persistência/emojis).
  - nível 1: `python-tipos` concluiu e gravou 40 XP + 🐍;
  - nível 2: `holonomico-vxvy` concluiu e gravou 60 XP + 🛞;
  - nível 3: `chegar-alvo-orientacao` concluiu e gravou 80 XP + 🧭;
  - nível 4: `grid-astar` concluiu e gravou 110 XP + ⭐;
  - após recarregar, XP, atividades e emojis continuavam no `localStorage`.

### Falhas conhecidas fora do escopo

Seis testes Python já falhavam antes desta fase, por diferenças de ambiente
(separadores de caminho no Windows, encoding cp1252 e templates antigos):
`test_example_hexagonal_holonomic`, `test_example_multi_line_follower`,
`test_files_reported_and_modules_purged`, `test_script_environment`,
`test_en_templates_have_identical_logic` e
`test_templates_run_in_both_languages`.

`test_en_templates_have_identical_logic` para no `line_follower.py`
pré-existente; os 15 pares novos foram comparados separadamente e têm AST
idêntica. Nenhuma dessas falhas envolve os templates ou o currículo desta fase.


## Fase 4 — Currículo completo e recursos de sala

Status: **concluída na parte de sala de aula**; o modo professor e o backend
opcional continuam pendentes. Nesta rodada entraram o exportar/importar
progresso e a estrutura do relatório final com botão de submissão e rubrica.
A Fase 5 expandiu as atividades e o backup protegido.

- [x] Exportar/importar progresso pela interface (JSON versionado).
- [x] Atividade de conclusão `relatorio-final` com esqueleto `.md`, rubrica e
      botão “Submeter para avaliação”.
- [ ] Atividades abertas com briefing e rubrica própria por etapa (Kanayama,
      enxame, formação) — a estrutura da Fase 3 já serve de base.
- [ ] Modo professor: código de turma, acompanhamento e exportação da turma.
- [ ] Backend opcional para nota oficial.

### Exportar/importar progresso

- O botão **Exportar progresso** baixa `hivebr-progress.json` com `v`, `xp`,
  `activeId`, `activities` (incluindo estrelas e evidências), `badges`,
  `achievements` e `updatedAt`.
- O botão **Importar progresso** abre um seletor de arquivo, pede confirmação
  (o progresso atual é substituído) e valida o JSON: `xp` numérico,
  `activities` como objeto, estrelas limitadas a 0–3, tipos desconhecidos
  descartados. Depois da importação, `syncAchievements()` recalcula as
  conquistas agregadas.
- Arquivo inválido mostra o toast “Arquivo de progresso inválido.” e não altera
  o progresso.

### Relatório final (estrutura inicial)

A atividade `relatorio-final` (nível 4, trilha `projeto`, 150 XP naquela rodada,
medalha 📝 Relatorista; na Fase 7 ela passou a 180 XP e ganhou um projeto
equivalente em cada nível) não carrega exemplo: ela gera um `.md` no painel de
relatórios com sete seções e marcadores `TODO`:

1. Identificação (aluno, turma, data);
2. Resumo;
3. Atividades concluídas (tabela automática com nível, atividade, estrelas e XP);
4. Resultados por etapa (agrupados por trilha);
5. Figuras e capturas (até três capturas recentes via `capture:<id>`);
6. Dificuldades e soluções;
7. Conclusão.

O relatório começa com o marcador invisível `<!-- hivebr:learning-report -->`.
A rubrica `report_rubric` exige: marcador presente, pelo menos 7 seções `##`,
pelo menos 300 palavras de prosa (tabelas, títulos, imagens e comentários não
contam) e nenhum `TODO` restante. Enquanto a rubrica não passa, o botão
**Submeter para avaliação** fica desabilitado; ao passar, a atividade é
concluída, o XP e a medalha são gravados e a conquista 🏆 Mestre HiveBr passa a
considerar também o relatório.

O conteúdo exato de cada seção será refinado nas próximas etapas, como
combinado; por ora a estrutura, a rubrica e o fluxo de submissão já estão
funcionais e testados.

### Validação da Fase 4 (parcial)

- `node --test` (learning, examples, i18n, utils, canvas, tokens): 39/39.
  - novos testes: construtor do relatório, rubrica (marcador, seções, prosa,
    TODO), atividade de conclusão e exportar/importar (round-trip, JSON
    inválido e sanitização de tipos).
- `npx vite build`: concluído.
- `node tests/e2e/learning.e2e.mjs`: 8/8.
  - 4 atividades (uma por nível) continuam concluindo e gravando XP/medalha;
  - persistência e emojis após recarregar;
  - exportação baixa `hivebr-progress.json` com o XP atual;
  - o relatório final é gerado, falha a rubrica enquanto tem `TODO`, passa
    depois que o aluno escreve o texto e conclui a atividade (+150 XP, 📝);
  - importação de um arquivo válido preserva o progresso e um JSON inválido
    mostra o aviso sem alterar os dados.

## Fase 5 — Currículo contextual e recursos de sala

Status: **concluída e validada** (implementação no commit `19fca4a`).

### Atividades contextuais

Nove atividades obrigatórias, uma por trilha, cada uma com template próprio,
`# TODO` e um problema real:

| Nível | Trilha | Atividade | Template | Objetivo principal |
|---|---|---|---|---|
| 1 | Fundamentos | `patrulha-armazem` | `patrulha_armazem.py` | visitar estações na ordem |
| 1 | Python | `python-telemetria` | `python_telemetria.py` | autonomia + gráfico + `TUDO CERTO` |
| 2 | Cinemática | `cinematica-rodas` | `cinematica_rodas.py` | cinemática inversa até o alvo |
| 2 | Navegação | `estacionar-doca` | `estacionar_doca.py` | posição + orientação na doca |
| 2 | Linha | `faixa-adaptativa` | `faixa_adaptativa.py` | velocidade adaptativa + volta |
| 3 | Percepção | `apf-tunel` | `apf_tunel.py` | repulsão + tangencial sem colisão |
| 4 | Planejamento | `planejamento-armazem` | `planejamento_armazem.py` | A* + `caminho=` |
| 4 | Multirobo | `enxame-inventario` | `enxame_inventario.py` | quatro rotas em paralelo |
| 4 | Projeto | `projeto-entrega` | `projeto_entrega.py` | entregas + arquivos + `ENTREGA CONCLUIDA` |

Nove treinos complementam as trilhas: `python-supervisor`,
`python-lidar-listas`, `python-diario`, `python-pid-classe`, `linha-pid`,
`lidar-filtro`, `cobertura-agricola`, `replanejamento` e `formacao-drones`.
Os seis primeiros são opcionais; os três últimos entram nas conquistas
agregadas `logistica` e `automacao`.

### Objetivos e progressão

- Novos objetivos comportamentais: `visit_points`, `points_covered`,
  `robot_reach`, `coverage_min` e `report_rubric`.
- `XP_THRESHOLDS = [0, 300, 800, 1500]` para a grade expandida.
- Conquistas novas: `logistica`, `dados` e `automacao`; `mestre` passa a
  considerar todas as atividades obrigatórias.

### Limiares calibrados na Fase 5

| Atividade | Métrica | Limiar |
|---|---|---|
| `faixa-adaptativa` | erro máximo de linha (meta/estrela) | 0,30 / 0,26 |
| `apf-tunel` | tempo (meta/estrela) | 60 s / 45 s |
| `planejamento-armazem` | comprimento/tempo (estrela) | 28 m / 45 s |
| `projeto-entrega` | comprimento/tempo (estrela) | 40 m / 90 s |

Os valores foram medidos com as soluções de referência no harness Python. O
layout do túnel foi ajustado para obstáculos alternados, evitando mínimos locais
simétricos; a caixa do projeto foi deslocada para não prender o robô antes da
terceira entrega.

### Identidade local e backup protegido

- `hivebr.web.student.v1` guarda `{ v, id, name, group, createdAt }`,
  separado do progresso; zerar o progresso mantém a identidade.
- Identificador legível `HB-XXXX-XXXX` (Crockford base32, sem I/L/O/U).
- Exportação v2: `{ format: 'hivebr-progress', v: 2, encrypted, crypto, payload }`.
- Com senha: PBKDF2-SHA256 (250 mil iterações) + AES-GCM-256, salt de 16 bytes
  e IV de 12 bytes aleatórios.
- Sem senha: o mesmo envelope v2 fica legível; arquivos v1 continuam aceitos.
- O bundle carrega progresso, relatório final e, opcionalmente, capturas e abas
  de código. A senha protege o arquivo exportado, não o `localStorage`.

### Validação da Fase 5

- `node --test "tests/**/*.test.mjs"`: 49/49.
- `npx vite build`: concluído (apenas os avisos antigos de chunk/dynamic import).
- `node tests/e2e/learning.e2e.mjs`: 11/11, incluindo perfil local, exportação
  v2, importação simples, exportação protegida, senha errada, restauração e
  arquivo inválido.
- Harness Python: as nove soluções de referência atingem as metas; os templates
  sem solução falham; paridade AST dos 18 pares PT/EN novos confirmada.
- Continuam fora do escopo as falhas antigas de `line_follower.py`,
  `multi_line_follower.py`, `seguidor_de_linha.py` e dos testes de ambiente.

## Fase 6 — Modo professor e identificação visível

Status: **concluída e validada** nesta rodada.

### Perfil visível do aluno

- O menu “Turma” reúne “Meu perfil (nome e turma)” e “Modo professor”.
- Um chip no topo, ao lado do estado do simulador, mostra nome e turma o tempo
  todo; sem nome, ele vira o convite “Definir nome e turma”.
- `ProfileModal.vue` edita nome e turma, mostra o identificador local
  `HB-XXXX-XXXX`, copia o ID e permite criar uma nova identidade.
- O nome/turma continuam em `hivebr.web.student.v1`, separados do progresso.
- Ao salvar, `syncLearningReportIdentity()` reescreve **somente** a tabela de
  identificação do relatório final já existente. O texto que o aluno escreveu é
  preservado; a sincronização também roda por `watch` em `student.name` e
  `student.group`.

### Modo professor (somente local, sem servidor)

- `web/src/learning/teacher.js` guarda a turma em `hivebr.web.teacher.v1`, uma
  chave própria para não misturar dados do professor com o progresso do aluno.
- A palavra-chave é um portão de interface: hash SHA-256 (FNV-1a como fallback)
  com salt aleatório, sem guardar o texto puro. Ela não criptografa a turma e
  não resiste ao DevTools; nota oficial ainda exige backend ou arquivo assinado.
- Fases do painel: `setup` → `locked` → `open`. O desbloqueio vale para a sessão
  e volta a bloquear ao recarregar ou clicar em “Sair”.
- A importação aceita vários bundles de alunos (v1/v2, com ou sem senha) e
  backups `hivebr-roster`. Ela apenas resume o boletim: nunca aplica o bundle ao
  progresso local nem altera o perfil do aluno.
- A lista é ordenada por turma/nome, deduplicada por identificador e um export
  antigo nunca sobrescreve um mais novo (`exportedAt`).
- A planilha da turma é CSV com separador `;`, BOM UTF-8 e CRLF, com cabeçalhos
  localizados; o backup JSON da turma pode ser reimportado depois.
- O resumo por aluno inclui XP, nível, obrigatórias concluídas, estrelas,
  medalhas, conquistas, palavras do relatório e se a rubrica foi cumprida.

### Validação da Fase 6

- `node --test "tests/**/*.test.mjs"`: 53/53, incluindo sincronização da
  identificação, resumo/deduplicação da turma, CSV, portão da palavra-chave e
  ida-e-volta do backup.
- `npx vite build`: concluído (apenas os avisos antigos de chunk/dynamic import).
- `node tests/e2e/learning.e2e.mjs`: 15/15; os quatro novos cenários cobrem o
  chip com nome/turma, a edição da turma refletida no relatório, a configuração
  do modo professor com importação de bundle e download do CSV, e o bloqueio
  com rejeição de palavra-chave errada.
- Permanecem as falhas Python antigas de paridade PT/EN em `line_follower.py`,
  `multi_line_follower.py` e `seguidor_de_linha.py`, sem relação com esta fase.

## Fase 7 — Um projeto final por nível

Status: **concluída e validada** nesta rodada.

### Currículo

- Cada nível passou a ter o próprio projeto final, todos sem exemplo para
  carregar: o modal gera o esqueleto do relatório daquele nível.
- `FINAL_ACTIVITIES` e `finalActivityForLevel(level)` concentram a lista:

| Nível | Atividade | XP | Medalha | Palavras |
|---|---|---:|---|---:|
| 1 | `projeto-final-1` | 120 | 🧪 Projeto I | 150 |
| 2 | `projeto-final-2` | 140 | 🧭 Projeto II | 200 |
| 3 | `projeto-final-3` | 160 | 🤖 Projeto III | 250 |
| 4 | `relatorio-final` | 180 | 📝 Relatorista IV | 300 |

- O id `relatorio-final` foi mantido no nível 4 por compatibilidade; relatórios
  antigos sem `level` continuam tratados como nível 4.
- As atividades finais ficam fora das obrigatórias (`required`), então o total
  obrigatório continua 30 mesmo com 41 atividades no currículo.

### Relatórios por nível

- `createLearningReport(level)` gera `relatorio_nivel_{n}.md`, com título do
  nível e apenas as atividades concluídas daquele nível.
- Cada relatório guarda `level` e `finalId`; o bundle preserva os dois campos.
- `findLearningReport(level)` e `syncLearningReportIdentity()` percorrem todos
  os relatórios, então mudar nome/turma atualiza cada um sem perder o texto.
- A rubrica `report_rubric` com `level` só aceita o relatório de aprendizagem
  daquele nível; sem `level`, mantém o comportamento antigo dos testes.
- O modal Aprender mostra um bloco de projeto final dentro de cada nível, com
  rubrica, contagem de palavras e botões de gerar/abrir e submeter próprios.

### Modelo IFMG do relatório

- O esqueleto gerado passou a seguir o modelo IFMG do painel de relatórios:
  banner institucional (`<!-- ifmg-header -->`), tabela de identificação
  (Data, Professor(a), Matéria, Turma, Estudante(s)) e cinco seções numeradas
  (Introdução, Desenvolvimento, Resultados e Discussão, Conclusão, Referências).
- A tabela de identificação fica entre `<!-- hivebr:report-identity -->` e
  `<!-- /hivebr:report-identity -->`; a sincronização de nome/turma reescreve
  só esse bloco e preserva todo o texto do aluno. Relatórios antigos com
  `## Identificação` continuam aceitos e são migrados no lugar.
- O relatório criado recebe `template: 'ifmg'`, então o painel aplica o banner
  e o estilo verde institucional no preview, no HTML e no PDF. O campo
  `template` também é preservado no exportar/importar progresso.
- `proseWordCount` ignora linhas HTML, então a tabela de identificação não
  conta como palavras escritas pelo aluno.
- A rubrica passou a exigir 5 seções (`sections: 5` nas quatro atividades
  finais); relatórios antigos com 7 seções continuam aprovados porque a
  verificação usa `>=`.
- O nome do professor e a matéria são valores locais do modelo: professor fica
  como “Não informado” e a matéria como “Robótica e Automação”, ambos
  traduzidos em PT/EN.

### Modo professor

- O resumo do aluno agora conta `reportDone/reportTotal` (relatórios de nível
  aprovados); `reportOk` só é verdadeiro com os quatro relatórios completos.
- A planilha CSV mostra a coluna de relatório como `aprovados/total` e a coluna
  de palavras soma todos os relatórios.
- As chaves `teacher.yes`/`teacher.no` foram removidas.

### Validação da Fase 7

- `node --test "tests/**/*.test.mjs"`: 54/54, incluindo os quatro projetos
  finais, a rubrica limitada por nível e a contagem de relatórios da turma.
- `npx vite build`: concluído (apenas os avisos antigos de chunk/dynamic import).
- `node tests/e2e/learning.e2e.mjs`: 16/16, incluindo a submissão do relatório
  do nível 4 (+180 XP), a criação/submissão do relatório do nível 1 (+120 XP,
  🧪 Projeto I) sem sobrescrever o anterior e a planilha com `1/4`.
- `python web/python/tests/run_all.py test_templates`: 1/3; permanecem apenas
  as duas falhas antigas de PT/EN (`line_follower.py` e
  `seguidor_de_linha.py`), sem relação com esta fase.

## Fase 8 — Manipulador SCARA 3D, URDF e nível 5

Status: **concluída e validada** nesta rodada.

A pergunta original do topo do arquivo (um SCARA 3D com esteira, detecção de
cor, tabela DH, matrizes homogêneas e cinemática direta/inversa) virou um nível
inteiro do currículo, com simulador próprio, modelo URDF editável pelo aluno e
desenho 3D no canvas 2D.

### Simulador da célula

- `web/python/hivebr_web/scara.py` (`ScaraSimulator`, `kind = "scara"`): esteira,
  peças vermelhas/verdes/azuis, sensor de cor, três cestas e um braço SCARA de
  três juntas (`q1`, `q2` e a prismática `d3`).
- A interface do aluno é `conveyor_on()`, `step()`, `next_object()`,
  `move_joints()`, `can_pick()`, `pick()`, `can_place()`, `place()`,
  `basket_for()`, `export()` e `model_info()`.
- A pinça é um eletroímã: só pega quando a ponta está a menos de 30 cm da peça
  no plano e a até 6 cm de altura do topo. Peças que chegam ao fim da esteira
  sem serem pegas contam como perdidas.
- A altura reportada de uma peça (`alvo["z"]`) é o **topo**, onde o eletroímã
  encosta; o desenho desenha o corpo abaixo desse ponto. O ponto de ferramenta
  é a face inferior do eletroímã, então `d3` precisa ser negativo para descer.
- A pose inicial é dobrada (`q1 = -0.35`, `q2 = 0.95`) e o ímã começa em
  `TRANSIT_Z`, acima das peças; `reset()` volta para essa pose, em vez de
  esticar o braço.
- `pick()` e `place()` emitem um frame imediatamente, então o contador do HUD
  bate com o `SCARA OK` impresso ao final do laço.
- `scara_relatorio.csv` é neutro de idioma (`color;placed;lost`), para o
  professor poder corrigir em PT ou EN.
- `commands.py` restringe a célula aos comandos que fazem sentido (`start`,
  `pause`, `toggle`, `stop`, `step_once`, `reset`, `set_speed`, `refresh`) e
  `simulator.adopt()` mantém a cena viva enquanto o aluno edita o código.

### URDF como fonte única de verdade

- `web/python/hivebr_web/urdf.py`: leitor de URDF sem dependências (links com
  visuais primitivos, juntas revolute/prismatic/fixed, origins, eixos e limites),
  multiplicação de matrizes, FK da cadeia, `load_model()`, `resolve_model_path()`
  e `model_summary()`. Não precisa de ROS.
- `web/python/hivebr_web/models/scara_cell.urdf` é o modelo de referência
  empacotado (inspirado no ABB IRB 910SC): 5 links, cadeia
  `revolute, revolute, prismatic, fixed`, ombro em 1,10 m, braços de 1,60 m e
  1,40 m. Com as juntas em zero a ponta fica em `(3,0; 0; 1,1)`.
- O ombro fica acima da esteira (0,55 m), então o braço precisa descer para
  tocar a peça. A coluna da base foi estendida até 1,10 m, com um colar escuro
  no topo, e o `link_3` virou o eletroímã: disco magnético em `z = 0..0.04`,
  carcaça escura em `0.04..0.14` e `tool_link` na face inferior. A haste entre
  punho e ímã é desenhada como telescópio pelo canvas, então a garra estica
  visivelmente quando `d3` desce.
- O aluno recebe cópias com três `origin` marcados `TODO` em
  `web/templates/scara_cell.urdf` (PT) e `web/templates/en/scara_cell.urdf` (EN).
- `ScaraSimulator("scara_cell.urdf")` procura primeiro
  `user_scripts/scara_cell.urdf` (a aba do editor) e só então o modelo
  empacotado. Python e desenho leem o mesmo arquivo: um URDF errado deixa o
  braço curto ou alto demais nas duas pontas.
- O catálogo anexa o `.urdf` às atividades `scara-urdf` e `scara-esteira` com
  `files: ['scara_cell.urdf']`, então a aba aparece junto do script.

### Desenho 3D e câmera

- `web/src/canvas/scara.js` desenha a célula com projeção isométrica própria
  (sem WebGL/Three.js): chão, esteira, peças, cestas, braço e HUD.
- A câmera tem órbita, zoom e pan: arrastar gira (yaw/pitch), Shift/meio/botão
  direito ou espaço arrasta, a roda dá zoom, pinça dá zoom e duplo clique
  redefine. O HUD mostra a dica `scara.controls`.
- `renderer.js`/`SimCanvas.vue` guardam o estado da câmera por cena e incluem
  `kind` na chave de enquadramento, para o reset não herdar a câmera do robô
  móvel.
- Se o URDF não carregar, o renderer cai num braço legado simples; o caminho
  normal é sempre o modelo do aluno.

### Corpos sólidos, cores e correção do HUD

- Esteira, mesa/base, cestas e peças agora são corpos fechados: cada primitiva
  contribui com as seis faces (ou todas as faces do cilindro) para uma única
  lista, ordenada por profundidade antes de desenhar. Orbitar a câmera não
  revela mais “planos soltos”.
- A esteira ganhou chassi, trilhos laterais, pés, roletes e faixas móveis; a
  base do robô ganhou uma mesa de fixação; as cestas são caixas abertas com
  borda e contador; as peças são cilindros coloridos com topo usinado, sempre
  na cor real da peça.
- A peça presa acompanha a face do ímã (`held["z"]` é o topo) e cada cesta
  mostra uma pilha 2x2 das peças já colocadas, em vez de só o contador.
- O eletroímã e a haste telescópica são desenhados junto do modelo URDF; o
  caminho de fallback (URDF ausente) também usa uma cabeça magnética azul em
  vez da garra antiga de dois dedos.
- Cada peça usa a cor detectada (`scene.scara.colors[part.color]`), e o aluno vê
  a cor explicitamente em `alvo["color"]` / `sim.held["color"]`; o template
  imprime `Cor detectada: ...` ao pegar a peça.
- O HUD recebia o estado interno da cena e tentava ler `state.scara` de novo,
  por isso ficava sempre em `Colocados: 0`, `Esteira: parada` e juntas zeradas.
  `drawHud()` passou a receber o estado já resolvido; o contador, a esteira e a
  pose agora acompanham o último frame (`4`, `0.55 m/s`, `q1/q2/d3` reais).

### Solução do professor (fora da web)

- `professor/scara/scara_esteira_resolvido.py` traz a célula completa resolvida
  (DH, matriz homogênea, FK, IK, cor, pega e coloca), e
  `professor/scara/scara_cell_resolvido.urdf` é o URDF gabarito.
- A pasta fica fora de `web/templates`, do catálogo e do build: nada dela é
  empacotado ou exibido no aplicativo. O `README.md` da pasta explica como rodar
  no terminal e como colar as respostas no editor para corrigir o aluno.
- `ScaraSimulator` agora aceita o caminho do modelo como primeiro argumento
  (`ScaraSimulator("scara_cell.urdf")`), de modo que o arquivo ao lado do script
  é realmente usado; antes o texto caía no parâmetro `controller`, que não era
  lido.

### Currículo do nível 5

Novo nível 5 “Manipuladores 3D” e trilha `manipulador`, em sequência:

| Atividade | Template | XP | Medalha | Objetivo |
|---|---|---:|---|---|
| `scara-dh` | `scara_dh.py` | 100 | 📐 Tabela DH | `DH OK` |
| `scara-urdf` | `scara_urdf.py` + `scara_cell.urdf` | 110 | 🧱 URDF | `URDF OK` |
| `scara-matrizes` | `scara_matrizes.py` | 120 | 🧮 Homogêneas | `MATRIZ OK` |
| `scara-esteira` | `scara_esteira.py` + `scara_cell.urdf` | 130 | 🦾 SCARA | 3 peças + CSV + `SCARA OK` |

- `scara-dh` preenche theta, d, a e alpha das três juntas e compara com as
  dimensões do URDF.
- `scara-urdf` lê o arquivo do aluno e confere alturas, comprimentos, tipos de
  junta e a pose FK em zero.
- `scara-matrizes` monta a matriz 4x4 de cada linha DH e confere a cinemática
  direta em duas poses.
- `scara-esteira` integra tudo: DH, matrizes, FK e IK para pegar cada peça e
  colocá-la na cesta da cor certa. O laço é encenado: viaja em `TRANSIT_Z`,
  desce até `alvo["z"]` (topo da peça), pega, sobe, viaja até a cesta, desce
  até `BASKET_Z` e solta, então o eletroímã aparece descendo e subindo.
- `scara-esteira` exige `scara_placed >= 3`, `scara_relatorio.csv` e
  `SCARA OK`; as estrelas pedem 6 peças e o uso de `cinematica_inversa`.
- Projeto final do nível: `projeto-final-5` (200 XP, 🦾 Projeto V, 350 palavras,
  5 seções). A conquista agregada nova é 🦾 Manipulação (as quatro atividades).
- `XP_THRESHOLDS = [0, 300, 800, 1500, 2200]`; o nível 5 começa em 2200 XP.

### Templates PT/EN

Quatro templates novos em cada idioma (`scara_dh.py`, `scara_urdf.py`,
`scara_matrizes.py`, `scara_esteira.py`) e o par de URDFs. Os scripts sem
solução imprimem a mensagem de erro traduzida; as soluções imprimem
`DH OK`, `URDF OK`, `MATRIZ OK` e `SCARA OK`. A paridade AST PT/EN dos quatro
pares foi verificada e é idêntica.

### Validação da Fase 8

- `node --test "tests/**/*.test.mjs"`: 59/59, incluindo um teste que desenha a
  cena e confere o HUD (`Colocados`, velocidade da esteira e juntas), e outro
  que desenha o eletroímã, a peça presa e as pilhas das cestas.
- `python web/python/tests/run_all.py test_scara`: 10/10, incluindo DH,
  matrizes, URDF do aluno, a pose inicial dobrada, a descida/subida da garra e
  a célula completa colocando peças e gravando o CSV.
- `npm run build`: 193 arquivos no `hivebr-py.zip`, com os templates SCARA e os
  dois URDFs, sem nenhuma entrada `professor`/`resolvido`.
- `node tests/e2e/learning.e2e.mjs`: 18/18; o nível 5 roda `scara-dh` e
  `scara-esteira` (com a aba `scara_cell.urdf` resolvida), e o professor conta
  `1/5` relatórios.
- `professor/scara/scara_esteira_resolvido.py` roda no terminal com
  `PYTHONPATH=.`, imprime `FK (3.0, 0.0, 1.1)` e termina em `SCARA OK 4 0`,
  gravando `scara_relatorio.csv`.
- Paridade AST PT/EN dos quatro pares SCARA: idêntica.
- Permanecem as seis falhas Python antigas de ambiente/paridade
  (`line_follower.py`, `multi_line_follower.py`, `seguidor_de_linha.py` e os
  testes de caminho/encoding), sem relação com esta fase.

## Fase 9 — Referenciais DH e acabamento das juntas do SCARA

Status: **concluída e validada** nesta rodada.

- `scaraJointFrames(scene, state)` deriva os quadros DH 1–3 da própria cadeia do
  URDF (ombro, cotovelo e TCP), com origem, eixos x/y/z e o centro físico de
  cada junta. Na prismática, o centro fica no punho antes do curso `d3`; o eixo
  do curso aparece como linha tracejada azul até o TCP.
- O referencial fixo `{0}` é desenhado na origem da base, com z0 no eixo da
  primeira junta, e rotulado como `{0}` para completar a cadeia DH.
- O canvas desenha setas x (vermelho), y (verde) e z (azul) e um marcador
  circular com rótulo `J1`/`J2`/`J3` em cada centro de junta.
- As três caixas (vermelha, verde e azul) mostram apenas o contador de peças
  que flutua acima de cada uma; a identificação fixa `1`/`2`/`3` que era
  pintada na parede lateral foi removida, então a cor é a única referência
  visual da caixa.
- A camada **Referenciais DH** aparece em “Camadas” somente na cena SCARA, vem
  habilitada por padrão e é persistida em `hivebr.web.prefs.v1`
  (`options.showFrames`). Desligá-la remove setas e rótulos sem tirar o
  acabamento das juntas.
- Ombro e cotovelo recebem um tambor de junta desenhado sobre os sólidos, com
  tampa elíptica, rebaixo usinado e cubo central. Ele cobre o encontro dos dois
  retângulos do cotovelo (penúltima junta) e suaviza o vinco, de modo que os
  braços pareçam sair de uma junta rotativa real. O raio e a altura saem dos
  cilindros do próprio URDF, então editar o modelo também altera o acabamento.
- O HUD ganhou uma legenda com x/y/z, `{0}` e J1–J3 quando a camada está ativa.
- Testes novos cobrem os quadros DH, os centros, o tambor derivado do URDF, o
  referencial da base, o contador das caixas sem numeração pintada e a
  alternância da camada; as chaves PT/EN mantêm paridade.

Validação: `node --test "tests/**/*.test.mjs"` 62/62 e `npx vite build`
concluído.

## Fase 10 — Nível dedicado ao seguidor de linha

Status: **concluída e validada** nesta rodada.

- O nível 6 (`learn.level.6`) reúne todas as atividades da trilha `linha`:
  `linha-bangbang`, `linha-proporcional`, `linha-chegada`, `faixa-adaptativa`
  e `linha-pid`. O nível 2 ficou apenas com cinemática e navegação.
- O projeto final `projeto-final-6` é feito no relatório, com rubrica de nível 6
  (5 seções, 400 palavras e nenhum TODO). Ele usa o mesmo fluxo
  `createLearningReport`/`submitLearningReport` dos demais níveis.
- `XP_THRESHOLDS` passou a `[0, 300, 800, 1500, 2200, 3000]` e a conquista
  `seguidor` exige as atividades centrais e o projeto final do nível.
- O catálogo marca os exemplos de `category: 'linha'` no nível 6, então o
  filtro de níveis da galeria acompanha a trilha.
- A pasta `professor/linha/` guarda as respostas: versões resolvidas das
  atividades, um README de correção e o modelo
  `relatorio_final_nivel_6.md`. A pasta fica fora de `web/templates`, do
  catálogo e do `hivebr-py.zip`.
- Os scripts resolvidos rodam no harness Python e completam pelo menos uma
  volta; o PID completo faz duas voltas em ~31 s por volta e o script de chegada
  imprime `CHEGADA DETECTADA` ao reencontrar a faixa.
- Testes Node de currículo, i18n, exemplos e professor passam; o build e o
  `learning.e2e.mjs` foram ajustados para seis níveis e seis relatórios naquela
  fase (a Fase 17 ampliou o currículo para sete níveis).

## Fase 11 — Trava de cópia/colagem e modo professor discreto

Status: **concluída e validada** nesta rodada.

- Durante uma atividade ativa da trilha (`learning.activeId`), o editor bloqueia
  `copy`, `cut`, `paste`, arrastar texto de fora (`drop` com `text/*`) e os
  eventos `beforeinput` do tipo `insertFromPaste`/`insertFromDrop`. Exemplos
  livres e abas somente leitura continuam normais.
- O bloqueio é uma barreira de sala de aula, não uma fronteira de segurança:
  digitar o código ou usar o DevTools ainda contorna a checagem.
- O professor libera a cópia e a colagem entrando no modo professor com a
  palavra-chave já cadastrada. Enquanto a sessão do professor está destravada, o
  XP, as estrelas, as medalhas e as conquistas **não** são creditados ao aluno;
  um aviso aparece uma vez por atividade.
- Ao travar o modo professor (botão do banner do editor ou do painel), a cópia e
  a colagem voltam a ser bloqueadas e o XP volta ao normal.
- Acesso discreto: o item “Modo professor” fica oculto no menu “Turma” para os
  alunos. Digitar uma turma que contenha `professor IFMG` (sem diferenciar
  maiúsculas/acentos) revela o item, mas a palavra-chave cadastrada continua
  sendo obrigatória. O professor deve configurar a palavra-chave antes de
  distribuir os dispositivos.
- O estado da sessão é reativo (`teacherSession`), compartilhado entre o menu, o
  editor e o painel do professor.
- Chaves i18n novas em PT/EN: `editor.clipboard_locked`,
  `editor.copy_blocked`, `editor.paste_blocked`, `editor.teacher_lock`,
  `editor.teacher_locked`, `editor.teacher_mode` e `learn.teacher_xp_paused`.
- O E2E de aprendizagem passou a selecionar o nível antes de abrir a atividade,
  revelar o menu do professor pela frase secreta e travar o modo professor antes
  dos projetos finais, cobrindo também o bloqueio de cópia.

Validação: `node --test "tests/**/*.test.mjs"` 66/66,
`node tests/e2e/learning.e2e.mjs` 20/20 (incluindo cópia/colagem bloqueadas na
atividade) e `npm run build` concluído.

## Fase 12 — Vídeo da simulação e caixas sem numeração

Status: **concluída e validada** nesta rodada.

- A barra da simulação ganhou um botão de vídeo (ícone de câmera de vídeo) ao
  lado do botão de captura. Ele inicia e para a gravação manualmente e fica
  vermelho com o tempo decorrido enquanto grava.
- A gravação usa `MediaRecorder` + `canvas.captureStream()` nativos, sem
  dependência nova. O canvas é copiado para um canvas auxiliar limitado a
  1280 px de largura, a 30 fps, para manter o arquivo pequeno em telas de alta
  densidade.
- O formato prefere `video/webm;codecs=vp9`, depois `vp8`, `webm` e por fim
  `video/mp4`, conforme o suporte do navegador. A gravação para sozinha em
  2 minutos.
- Ao parar, o clipe é baixado como `hivebr-simulacao-AAAAMMDD-HHMMSS.webm`
  (ou `.mp4`), com um toast de confirmação. O Blob fica só em memória: iniciar
  uma nova gravação descarta a anterior, então o vídeo nunca ocupa o
  `localStorage`.
- O botão só aparece quando o navegador suporta gravação; caso contrário, o
  atalho mostra um aviso. A gravação é em tempo real, então não reconstrói uma
  execução passada.
- As caixas do SCARA mantêm o contador de peças acima de cada uma, mas não
  exibem mais o `1`/`2`/`3` pintado na parede; o teste de regressão garante que
  os números não voltem.
- Chaves i18n novas em PT/EN: `video.aria`, `video.filename`, `video.saved`,
  `video.stop`, `video.tip` e `video.unsupported`.

Validação: `node --test "tests/**/*.test.mjs"` 66/66 (helpers de MIME, nome,
duração e suporte a gravação, além do contador das caixas) e `npm run build`
concluído.

## Fase 13 — Layout estreito e retorno à aba de relatórios

Status: **concluída e validada** nesta rodada.

- O `.shell` usava uma coluna de grid implícita (`auto`) dimensionada pelo
  conteúdo. Ao estreitar a janela, o `main` mantinha a largura do desktop e os
  dois trilhos direitos (código e relatórios) ficavam fora da viewport. Recolher
  o painel de relatórios nesse estado deixava o trilho inalcançável, então não
  era possível retornar à aba.
- A coluna passou a ser `grid-template-columns: minmax(0, 1fr)`, que limita o
  `main` à viewport; o centro encolhe e os trilhos permanecem visíveis e
  clicáveis.
- O teste E2E de painéis agora verifica que o `main` não ultrapassa a viewport,
  que o trilho de relatórios fica dentro da tela e que o painel pode ser
  recolhido e reaberto no modo estreito sem sair dele.

Validação: `node tests/e2e/panels.e2e.mjs` 5/5 e `npm run build` concluído.

## Fase 14 — Medalhas logo abaixo do desenvolvimento geral

Status: **concluída e validada** nesta rodada.

- No modal “Aprender”, a seção **Medalhas** saiu do fim do modal e agora aparece
  imediatamente abaixo do painel **Desenvolvimento geral**, antes do seletor de
  níveis. A seção **Conquistas** continua no fim do modal.
- O espaçamento inferior das medalhas foi ajustado para separá-las do seletor.
- O E2E de aprendizagem passou a verificar a ordem no DOM
  (`overview` → `badges` → `picker`) para evitar regressões.

Validação: `node --test "tests/**/*.test.mjs"` 66/66,
`node tests/e2e/learning.e2e.mjs` 20/20 e `npm run build` concluído.

## Fase 15 — PID Didático (6 robôs: P, I, D, PI, PD, PID)

Status: **concluída e validada** nesta rodada.

- Novo template `linha_pid_didatico.py` (PT/EN) com 6 robôs LineFollower na
  mesma pista, partindo do mesmo ponto, cada um com uma configuração clássica:
  **P**, **I**, **D**, **PI**, **PD** e **PID** completos.
- Colisão robô-robô desativada (`interaction.robot_collision: false`) pois
  começam sobrepostos; permite comparar trajetórias sem interferência.
- Cada robô recebe seus ganhos via atributo `robot.pid_params` (definido no
  `main`), lido pelo controlador `line_pid_controller_teacher`.
- A pose inicial é aplicada após criar o simulador, com
  `robot.set_pose_on_track(pontos)` (mesmo padrão das demais atividades), então
  os seis robôs partem exatamente do mesmo ponto/tangente. A velocidade segue a
  fórmula do professor: `v = BASE * (1 - |erro|)`.
- Ganhos didáticos (`kp=8.0`, `ki=0.1`, `kd=0.3`, `limite_integral=8.0`) e
  `MAX_OMEGA = 8.0 rad/s` para todos os robôs; o valor é aplicado em
  `config["robot"]["max_omega"]` antes de criar o simulador.
- Opção do professor `MOSTRAR_GRAFICOS` (PT) / `SHOW_CHARTS` (EN): ao final da
  execução, gera duas figuras na aba Figuras — erro médio/máximo por
  configuração e erro absoluto ao longo do tempo — além da tabela de métricas no
  console (erro médio, máximo e % do tempo com `|erro| <= ON_LINE_THRESHOLD`).
- Tempos de volta por robô aparecem no painel ("Toggle Times").
- Registrado no catálogo (`catalog.js`) como exemplo tutorial nível 6,
  categoria "linha", ordem 35, tags `didático`, `professor`, `comparação`.
- Ideal para demonstração em sala: o professor ativa o modo professor,
  abre a galeria → "Linha" → "PID Didático" e roda a simulação.

Validação: `node --test "tests/**/*.test.mjs"` 66/66,
`node tests/e2e/learning.e2e.mjs` 21/21 e `npm run build` concluído.

## Fase 16 — Cada atividade abre seu próprio script

Status: **concluída e validada** nesta rodada.

- Antes, ao iniciar uma atividade no modal “Aprender”, o código era carregado na
  aba ativa, renomeando-a e substituindo o que o aluno estava editando. Agora
  cada atividade abre em uma **aba própria**: o script anterior é preservado.
- `loadExample(ex, { newTab: true })` cria uma nova aba com o template. Se a
  atividade já havia sido aberta (mesmo nome de arquivo), a aba existente é
  reaberta para manter as edições do aluno em vez de duplicar.
- Arquivos auxiliares de exemplos com múltiplos arquivos (por exemplo
  `scara_cell.urdf`) também são preservados ao reabrir uma atividade da trilha.
- A galeria (“Carregar no editor”) mantém o comportamento anterior: substitui a
  aba ativa, com confirmação de descarte.
- O E2E de aprendizagem passou a verificar que iniciar uma atividade não remove
  a aba de nenhuma atividade anterior.

Validação: `node --test "tests/**/*.test.mjs"` 66/66,
`node tests/e2e/learning.e2e.mjs` 21/21 e `npm run build` concluído.

## Fase 17 — Nível 5 de transformações, trava de devtools e legendas de figuras

Status: **concluída e validada** nesta rodada.

- Novo nível 5 “Transformações e mapas” e trilha `transformacoes`, imediatamente
  antes dos manipuladores (que passam a nível 6; o seguidor de linha vira nível 7):
  | Atividade | Template | XP | Medalha | Objetivo |
  |---|---|---:|---|---|
  | `transformacao-2d` | `transformacao_2d.py` | 100 | 🔄 Transformação 2D | `TRANSFORMACAO 2D OK` + figura |
  | `transformacao-3d` | `transformacao_3d.py` | 120 | 🧊 Homogênea 3D | `TRANSFORMACAO 3D OK` + `mapa_3d.png` |
  | `lidar-remap` | `lidar_remap.py` | 140 | 🗺️ Mapeador | `MAPA OK` + `mapa_remap.png` |
- A sequência pedagógica vai da rotação 2D (matriz 3x3) à transformação
  homogênea 3D completa (4x4 com roll, pitch, yaw e translação) e termina no
  desafio de remapear a leitura do laser de uma pose para outra da rota.
- `transformacao-2d` parte de uma varredura de 36 raios e leva os pontos do robô
  ao mundo; `transformacao-3d` gira e translada uma nuvem 3D com
  `Rz @ Ry @ Rx`; `lidar-remap` monta o mapa no mundo e aplica a inversa da pose
  do robô B (`[[Rᵀ, -Rᵀt], [0, 0, 1]]`) para obter a vista local.
- O projeto final `projeto-final-5` agora pede um relatório sobre transformações
  e mapas (180 XP, 350 palavras); `projeto-final-6` cobre a célula de manipulação
  (200 XP, 380 palavras) e `projeto-final-7` o seguidor de linha (220 XP, 400
  palavras). Os limiares de XP passaram a `[0, 300, 800, 1500, 2200, 3000, 3800]`.
- Durante uma atividade, F12 e os atalhos de devtools (Ctrl/Cmd+Shift+I/J/C/K/E/M,
  Ctrl/Cmd+Alt+I/J/C e Ctrl/Cmd+U) e o menu de contexto são bloqueados em modo
  aluno, com aviso no toast. É uma **dissuasão de sala**, não uma barreira de
  segurança: o modo professor libera o bloqueio.
- Na aba Figuras, a legenda agora é editável conforme o gráfico do aluno e pode
  ser posicionada abaixo, acima, à esquerda ou à direita da figura. O texto e a
  posição entram na prévia e nos downloads PNG/SVG/PDF.
- O campo **Título** passou a substituir o título que o matplotlib já desenhou
  (`fig.suptitle` em figuras com subplots ou o título do único eixo), na mesma
  posição e tamanho, em vez de acrescentar um segundo título acima da imagem.
  Com o campo vazio o título original é mantido; o tamanho configurado escala o
  texto (16 = tamanho original) e títulos longos são reduzidos para caber. Os
  `<defs>` de glifos do grupo original são preservados, para não quebrar a
  legenda e outros textos do SVG.
- Soluções e gabaritos em `professor/transformacoes/` (`transformacao_2d_resolvido.py`,
  `transformacao_3d_resolvido.py`, `lidar_remap_resolvido.py`,
  `relatorio_final_nivel_5.md` e `README.md`), fora de `web/templates` e do build.

Validação: `npm run test:i18n` 6/6, `npm run test:examples` 4/4,
`node --test tests/learning/learning.test.mjs` 26/26 (currículo, XP e relatórios
com sete níveis), os três scripts resolvidos executados localmente com
`MPLBACKEND=Agg` e `npm run build` concluído. Em navegador headless (Edge,
`web/dist` com COOP/COEP): figura 1×2 com `fig.suptitle` e figura de um eixo com
`ax.set_title` tiveram o título trocado no lugar (mesmas dimensões de canvas,
pixels diferentes), o título original voltou ao limpar o campo e a legenda
continuou íntegra após a troca.

## Riscos e cuidados

1. **Progresso local**: pode ser perdido ao limpar o navegador; exportar/importar resolve.
2. **Validação no cliente é contornável**: adequada para uso formativo, não para nota.
3. **Pyodide é lento**: atividades devem ter metas curtas e tempo-limite.
4. **Demo em loop**: a validação precisa ser incremental, não só no `finished`.
5. **i18n**: toda chave nova precisa existir em PT e EN; o teste de paridade cobra isso.
6. **Criatividade**: metas objetivas + rubrica/entrega, não só checagem automática.

## Critérios de aceite da Fase 1 + estrutura da Fase 2

- A galeria mostra filtros de categoria e nível e agrupa os exemplos por categoria.
- Todo exemplo tem `category`, `level` e `order` válidos.
- O modal “Aprender” abre, mostra os sete níveis, atividades, XP e medalhas.
- Iniciar uma atividade carrega o exemplo correspondente e a marca como ativa.
- Executar o exemplo ativo e cumprir os objetivos grava o progresso e mostra o toast.
- Recarregar a página mantém XP, atividades concluídas e medalhas.
- `npm run test:i18n`, `npm run test:examples` e os testes de `learning/` passam.
- O build de produção (`npx vite build`) continua funcionando.

## Validação da Fase 1 + estrutura da Fase 2

Registro histórico da rodada anterior; a validação da Fase 3 está na seção
“Fase 3 — Status de implementação”.

- `npm run test:i18n`: 6/6.
- `npm run test:examples`: 4/4.
- `node --test tests/learning/learning.test.mjs`: 4/4.
- `npx vite build`: concluído.
- Verificação em navegador headless (Edge), servindo `web/dist` com COOP/COEP:
  - a galeria abriu com 6 grupos de categoria;
  - o filtro “Fundamentos” deixou apenas 3 cards;
  - o filtro “Nível 2” mostrou apenas cards de nível 2;
  - o modal “Aprender” abriu com 4 níveis e 3 atividades;
  - “Iniciar atividade” carregou `inicio_rapido.py`;
  - executar e parar concluiu “Primeiro movimento” (+50 XP, medalha “Primeiro passo”);
  - ao reabrir o modal, o XP e a medalha continuavam gravados no `localStorage`.
- O fluxo e2e `p. categorias e trilha de aprendizagem` foi adicionado para cobrir
  filtros, grupos e abertura do modal na suíte completa.



## Estado atual do repositório

Fases 1–17 concluídas e validadas. A Fase 5 expandiu o currículo com atividades
contextuais, identidade local e bundles de progresso protegidos; a Fase 6
adicionou o perfil visível (nome/turma), a sincronização do relatório e o modo
professor local com planilha da turma; a Fase 7 deu um projeto final com
relatório próprio a cada nível; a Fase 8 acrescentou o nível de manipuladores,
com o simulador SCARA 3D, URDF editável, câmera orbital, DH, matrizes
homogêneas, cinemática direta/inversa e a célula com esteira e eletroímã; a
Fase 9 trouxe os referenciais DH por junta, os centros J1–J3 e o acabamento
suave do ombro e do cotovelo; a Fase 10 dedicou um nível ao seguidor de linha; a
Fase 11 adicionou a trava de colagem nas atividades, liberada pelo modo
professor com XP pausado e acesso discreto pela turma; a Fase 17 inseriu o
nível 5 de transformações e mapas, a trava de devtools e as legendas editáveis
das figuras. O backend opcional e o refinamento do conteúdo das seções dos
relatórios continuam como próximos passos.

Arquivos principais:

- `OQUEFAZER.md` (este plano);
- `web/src/learning/curriculum.js`, `progress.js`, `validate.js`, `report.js`,
  `identity.js`, `bundle.js` e `teacher.js`;
- `web/src/components/LearningModal.vue`, `PromptModal.vue`, `ProfileModal.vue`,
  `StudentChip.vue` e `TeacherModal.vue`;
- `web/src/state/store.js` (evidências, conquistas, bundles, relatório final e
  sincronização da identificação);
- `web/tests/learning/learning.test.mjs`;
- `web/tests/e2e/learning.e2e.mjs`;
- `web/python/hivebr_web/scara.py`, `urdf.py` e `models/scara_cell.urdf`;
- `web/src/canvas/scara.js` (projeção isométrica, câmera orbital, referenciais
  DH, centros de junta, tambores de junta e HUD);
- `web/python/tests/test_scara.py` e `web/tests/canvas/scara.test.mjs`;
- `professor/scara/` (solução e URDF gabarito, fora do build da web);
- 61 templates PT em `web/templates/` e 61 espelhos EN em `web/templates/en/`,
  mais o par de URDFs (`scara_cell.urdf`);
- novas entradas e categorias em `web/src/examples/catalog.js`.

Pendências conhecidas:

- o backend opcional de acompanhamento de turma e a nota oficial continuam para
  a próxima etapa; o modo professor atual é local e contornável;
- o conteúdo de cada seção dos relatórios por nível será refinado com a turma;
- seis testes Python antigos falham por diferenças de ambiente, sem relação com
  os templates ou o currículo desta fase;
- a suíte e2e completa continua instável neste ambiente; o teste focado
  `npm run test:learning` é a validação headless de referência.

Próximos passos:

1. Refinar o conteúdo de cada seção dos relatórios por nível com a turma.
2. Avaliar um backend opcional para nota oficial e sincronização da turma.
3. Revisar as atividades abertas/avançadas restantes.

### Emojis de medalhas e conquistas

Todas as 46 medalhas e as 6 conquistas agregadas têm emoji no rótulo i18n
(PT e EN), então o emoji aparece tanto no chip da medalha quanto no toast.
A medalha do relatório final (📝 Relatorista IV) e as dos projetos de nível
(🧪, 🧭, 🤖 e 🦾) foram incluídas nas Fases 4, 7 e 8; as medalhas contextuais
(🚚, 📊, 🏭, entre outras) entraram na Fase 5 e as do manipulador (📐, 🧱 e 🧮)
na Fase 8:

| Chave | Emoji | Chave | Emoji |
|---|---|---|---|
| `primeiro_passo` | 🥇 | `pythonista` | 🐍 |
| `matrizes` | 🔢 | `visualizador` | 📈 |
| `holonomico` | 🛞 | `diferencial` | ⚙️ |
| `alvo` | 🎯 | `bangbang` | ⚡ |
| `proporcional` | 📏 | `piloto_de_linha` | 🏁 |
| `desviador` | 🛡️ | `orientacao` | 🧭 |
| `campo_potencial` | 🧲 | `escape` | 🌀 |
| `bfs` | 🗺️ | `astar` | ⭐ |
| `rrt` | 🌳 | `rrt_star` | ✨ |
| `curvas` | 〰️ | `relatorio` | 📝 |
| `projeto1` | 🧪 | `projeto2` | 🧭 |
| `projeto3` | 🤖 | `projeto5` | 🧭 |
| `projeto6` | 🦾 | `projeto7` | 🛤️ |
| `transformacao2d` | 🔄 | `homogenea3d` | 🧊 |
| `mapeador` | 🗺️ | `dh` | 📐 |
| `urdf` | 🧱 | `homogeneas` | 🧮 |
| `scara` | 🦾 | `planejador` | 🧠 |
| `mestre` | 🏆 | `manipulacao` | 🦾 |
