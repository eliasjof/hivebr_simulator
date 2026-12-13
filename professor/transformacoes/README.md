# Solução do professor — transformações e mapas (nível 5)

Material de correção, **não publicado na web**. Esta pasta fica fora de
`web/templates`, do catálogo de exemplos e do build do HiveBr Web, então nada
aqui aparece para o aluno.

## Arquivos

| Arquivo | Para que serve |
| --- | --- |
| `transformacao_2d_resolvido.py` | Solução da atividade `transformacao-2d`: matriz homogênea 3x3, leituras do LiDAR no mundo e mapa 2D. |
| `transformacao_3d_resolvido.py` | Solução da atividade `transformacao-3d`: `Rz @ Ry @ Rx`, translação na quarta coluna, nuvem 3D e `mapa_3d.png`. |
| `lidar_remap_resolvido.py` | Solução da atividade `lidar-remap`: mapa no mundo e a mesma nuvem no referencial do robô B, com a inversa rígida. |
| `relatorio_final_nivel_5.md` | Modelo de resposta do relatório final do nível 5, com as cinco seções, a tabela de atividades e os resultados das três etapas. |

## Como rodar fora do navegador

Os scripts usam apenas `numpy` e `matplotlib`; não importam `hivebr_web`, então
rodam direto:

```bash
python professor/transformacoes/transformacao_2d_resolvido.py
python professor/transformacoes/transformacao_3d_resolvido.py
python professor/transformacoes/lidar_remap_resolvido.py
```

Cada script grava a figura no diretório em que foi executado
(`mapa_2d.png`, `mapa_3d.png` e `mapa_remap.png`) e imprime o marcador da
atividade:

```text
TRANSFORMACAO 2D OK
TRANSFORMACAO 3D OK
MAPA OK
```

No HiveBr Web, abra a atividade correspondente, substitua as funções indicadas
pelo código do arquivo resolvido e execute. A figura aparece na aba Figuras e o
arquivo fica na pasta de trabalho do projeto.

## Respostas das etapas

- **`transformacao-2d`**
  ```python
  def matriz_homogenea(x, y, theta_graus):
      theta = math.radians(theta_graus)
      c, s = math.cos(theta), math.sin(theta)
      return np.array([[c, -s, x], [s, c, y], [0.0, 0.0, 1.0]])

  def leituras_para_mundo(leituras, pose):
      T = matriz_homogenea(*pose)
      locais = np.array([
          [d * math.cos(math.radians(a)), d * math.sin(math.radians(a)), 1.0]
          for a, d in leituras
      ])
      return (T @ locais.T).T[:, :2]
  ```
  A leitura `(ângulo, distância)` vira `(d·cos θ, d·sin θ)` no robô; a matriz
  homogênea leva esse ponto ao mundo. A conferência também testa que a origem
  `(0, 0, 1)` cai exatamente na pose.

- **`transformacao-3d`**
  ```python
  R = rotacao_z(yaw) @ rotacao_y(pitch) @ rotacao_x(roll)
  T = np.eye(4)
  T[:3, :3] = R
  T[:3, 3] = [x, y, z]
  ```
  Para aplicar, acrescente uma quarta coordenada `1` a cada ponto e descarte-a
  depois. A ordem `Rz @ Ry @ Rx` gira em torno do sensor e só então a
  translação leva o conjunto ao mundo; a parte de rotação precisa continuar
  ortogonal.

- **`lidar-remap`**
  ```python
  def inversa_homogenea(T):
      R = T[:2, :2]
      t = T[:2, 2]
      inv = np.eye(3)
      inv[:2, :2] = R.T
      inv[:2, 2] = -R.T @ t
      return inv
  ```
  Primeiro `scan_para_mundo` usa `POSE_A`; depois `mundo_para_local` aplica a
  inversa de `POSE_B`. A conferência exige `inv(T_B) @ T_B ≈ I` e mostra as duas
  vistas lado a lado.

## Projeto final do nível 5

O projeto `projeto-final-5` é feito no relatório, não em um script novo. O
aluno deve gerar o esqueleto no modal **Aprender**, substituir os TODOs e
submeter. A rubrica exige o marcador do relatório, pelo menos 5 seções, 350
palavras de texto próprio e nenhum TODO pendente.

Um roteiro de resposta: mostrar as três matrizes (2x2, 3x3 e 4x4) lado a lado,
explicar o papel de cada bloco, comentar a ordem das rotações, anexar as vistas
do mapa no mundo e no referencial do robô B e justificar por que a inversa de
uma transformação rígida usa `Rᵀ`.

## Validação desta versão

- Os três scripts resolvidos rodam localmente com `MPLBACKEND=Agg` e geram as
  três figuras.
- As atividades de nível 5 têm dicas em PT e EN e usam os marcadores
  `TRANSFORMACAO 2D OK`, `TRANSFORMACAO 3D OK` e `MAPA OK`.
- `web/public/hivebr-py.zip` não contém nenhuma entrada `professor` ou
  `resolvido`.
