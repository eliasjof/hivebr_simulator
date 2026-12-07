# Solução do professor — seguidor de linha (nível 6)

Material de correção, **não publicado na web**. Esta pasta fica fora de
`web/templates`, do catálogo de exemplos e do build do HiveBr Web, então nada
aqui aparece para o aluno.

## Arquivos

| Arquivo | Para que serve |
| --- | --- |
| `linha_bangbang_resolvido.py` | Solução da atividade `linha-bangbang`: controle liga-desliga com `LIMIAR`, `OMEGA` e recuperação pelo último erro. |
| `linha_proporcional_resolvido.py` | Solução da atividade `linha-proporcional`: `omega = KP * erro` e redução da velocidade em desvios grandes. |
| `linha_rodas_resolvido.py` | Solução da atividade `linha-rodas`: velocidades da roda esquerda e da direita, no estilo de um sketch Arduino, convertidas para `(v, omega)`. |
| `faixa_adaptativa_resolvido.py` | Solução da atividade `faixa-adaptativa`: velocidade `BASE * (1 - 0.35 * |erro|)` com piso em `VELOCIDADE_MINIMA` e correção proporcional. |
| `linha_pid_resolvido.py` | Solução da atividade `linha-pid`: classe `ControladorPID` com integral saturado e derivada. |
| `linha_chegada_resolvido.py` | Solução da atividade `linha-chegada`: detecta a faixa transversal quando todos os sensores leem preto e para o robô. |
| `seguidor_de_linha_resolvido.py` | Referência do exemplo `seguidor_de_linha`: PID completo com recuperação quando a linha é perdida. |
| `relatorio_final_nivel_6.md` | Modelo de relatório do projeto final do nível 6, já dentro da rubrica. |

## Como rodar fora do navegador

Os scripts usam os caminhos relativos `config/line_follower.yaml` e
`config/line_track.png`. Rode a partir da raiz do repositório, com `src` no
`PYTHONPATH`:

```bash
cd <raiz-do-repositorio>
PYTHONPATH=src python professor/linha/linha_bangbang_resolvido.py
```

O script grava `config/line_track.png` e imprime o número de voltas e o tempo
total. Os demais scripts seguem o mesmo padrão:

```bash
PYTHONPATH=src python professor/linha/linha_proporcional_resolvido.py
PYTHONPATH=src python professor/linha/linha_rodas_resolvido.py
PYTHONPATH=src python professor/linha/faixa_adaptativa_resolvido.py
PYTHONPATH=src python professor/linha/linha_pid_resolvido.py
PYTHONPATH=src python professor/linha/linha_chegada_resolvido.py
PYTHONPATH=src python professor/linha/seguidor_de_linha_resolvido.py
```

No HiveBr Web, abra a atividade correspondente, substitua as funções indicadas
pelo código do arquivo resolvido e execute. A pista é gerada novamente a cada
execução, sempre com a mesma semente (`seed=7`) para comparar as estratégias.

A geração da pista e o posicionamento inicial ficam na própria
`LineFollowerRobot`: `LineFollowerRobot.generate_track(...)` desenha a pista e
devolve os pontos, e `robot.set_pose_on_track(pontos)` coloca o robô alinhado à
tangente. Assim, os scripts das atividades só implementam o controlador.

## Respostas das etapas

- **`linha-bangbang`**
  ```python
  if erro > LIMIAR:
      omega = OMEGA
  elif erro < -LIMIAR:
      omega = -OMEGA
  else:
      omega = 0.0
  v = BASE
  ```
- **`linha-proporcional`**
  ```python
  omega = KP * erro
  v = BASE * max(0.35, 1.0 - 0.5 * abs(erro))
  ```
- **`linha-rodas`**
  ```python
  correcao = GANHO_RODA * erro
  velocidade_esquerda = VELOCIDADE - correcao
  velocidade_direita = VELOCIDADE + correcao
  return acionar_rodas(robot, velocidade_esquerda, velocidade_direita)
  ```
  A função `acionar_rodas` faz a ponte com o simulador:
  `v = (v_esq + v_dir) / 2` e `omega = (v_dir - v_esq) / bitola`.
- **`faixa-adaptativa`**
  ```python
  def velocidade_adaptativa(erro):
      return max(VELOCIDADE_MINIMA, BASE * (1.0 - 0.35 * abs(erro)))

  def correcao(erro):
      return KP * erro
  ```
- **`linha-pid`**
  ```python
  self.integral += erro * dt
  self.integral = max(-self.limite_integral, min(self.limite_integral, self.integral))
  derivada = (erro - self.anterior) / dt if dt > 0.0 else 0.0
  self.anterior = erro
  return self.kp * erro + self.ki * self.integral + self.kd * derivada
  ```
- **`linha-chegada`**: o arquivo `linha_chegada_resolvido.py` usa o controlador
  proporcional e para quando `np.all(robot.sensor_readings > LIMIAR)`. A faixa é
  desenhada perpendicular à pista no ponto inicial, então a detecção só acontece
  depois de uma volta completa. O ponto principal é não confundir a faixa com as
  curvas da pista.

## Projeto final do nível 6

O projeto `projeto-final-6` é feito no relatório, não em um script novo. O
aluno deve gerar o esqueleto no modal **Aprender**, substituir os TODOs e
submeter. A rubrica exige o marcador do relatório, pelo menos 5 seções, 400
palavras de texto próprio e nenhum TODO pendente.

O arquivo `relatorio_final_nivel_6.md` é um modelo de resposta. Ele compara as
quatro estratégias na mesma pista e usa tempos e erros de uma execução de
referência; os números podem variar conforme a máquina, mas a estrutura e a
argumentação servem de gabarito.

## Validação desta versão

- Paridade de lógica PT/EN dos templates originais: inalterada (esta pasta não
  é lida pelo teste de templates).
- `node --test tests/learning/learning.test.mjs tests/i18n/i18n.test.mjs
  tests/examples/examples.test.mjs` (em `web/`): 35/35.
- Os cinco scripts resolvidos rodam no harness Python com a pista gerada em
  `config/line_track.png`.
- `web/public/hivebr-py.zip` não contém nenhuma entrada `professor` ou
  `resolvido`.
