<!-- hivebr:learning-report -->
<!-- ifmg-header -->

<!-- hivebr:report-identity -->
<table>
  <tr><td style="width:26%;color:#1e4d2e;font-weight:600;">Data</td><td>2026-11-30</td></tr>
  <tr><td style="color:#1e4d2e;font-weight:600;">Professor(a)</td><td>Modelo de resposta do professor</td></tr>
  <tr><td style="color:#1e4d2e;font-weight:600;">Matéria</td><td>Robótica e Automação</td></tr>
  <tr><td style="color:#1e4d2e;font-weight:600;">Turma</td><td>Turma de referência</td></tr>
  <tr><td style="color:#1e4d2e;font-weight:600;">Aluno(a)</td><td>Gabarito do nível 6</td></tr>
</table>
<!-- /hivebr:report-identity -->

# Relatório final — Nível 6 — Seguidor de linha

## 1) Introdução

Este relatório documenta o nível 6 da trilha HiveBr, dedicado ao robô seguidor
de linha. O objetivo foi comparar quatro estratégias de controle sobre a mesma
pista fechada: bang-bang, proporcional, velocidade adaptativa e PID. Todas usam
os sensores analógicos TCRT5000 do robô diferencial e o mesmo erro normalizado,
que vale menos um quando a linha está à direita, mais um quando está à esquerda
e zero quando está centrada. A pista foi gerada com semente fixa para que as
execuções partam da mesma geometria e da mesma pose inicial. A comparação
mostra como o aumento da informação usada pelo controlador reduz a oscilação e
melhora o tempo de volta, ao custo de mais parâmetros para ajustar.

## 2) Desenvolvimento

O controlador bang-bang usa apenas o sinal e o módulo do erro. Quando o desvio
ultrapassa o limiar, o robô gira com velocidade angular constante para o lado
da linha; dentro da faixa morta, segue reto. A vantagem é a simplicidade e a
resposta imediata. A desvantagem é a oscilação em torno do limiar, porque a
correção não diminui quando o erro fica pequeno.

O controlador proporcional substitui o chaveamento por uma lei linear. A
velocidade angular é o ganho proporcional multiplicado pelo erro, e a
velocidade linear cai quando o desvio cresce. Assim, o robô corrige pouco
quando está quase centrado e corrige muito quando está longe da linha. O ganho
precisa ser ajustado: valores baixos deixam o robô lento nas curvas e valores
altos produzem oscilação.

A versão adaptativa mantém a correção proporcional, mas reduz a velocidade
linear de forma contínua com o módulo do erro, respeitando um piso para o robô
não parar. Essa estratégia é útil nas curvas fechadas da pista, porque dá mais
tempo para o controlador corrigir sem sair da linha.

O PID acrescenta o termo integral, que acumula o erro ao longo do tempo, e o
termo derivativo, que reage à variação do erro. O integral foi saturado para
evitar windup e o derivativo foi calculado pela diferença entre o erro atual e
o anterior dividida pelo passo de tempo. Quando os sensores perdem a linha, o
integral é zerado e o robô gira na direção do último erro conhecido, o que
permite recuperar a pista em vez de seguir em frente às cegas.

A atividade de parada na faixa de chegada usa o mesmo controlador proporcional e
acrescenta uma condição de término. Uma faixa preta é desenhada perpendicularmente
à pista no ponto inicial; quando o robô completa a volta e os cinco sensores leem
preto ao mesmo tempo, o controlador zera a velocidade e anuncia a chegada. O
desafio é distinguir a faixa transversal da linha que o robô vem seguindo, sem
parar cedo demais em uma curva.

## 3) Resultados e Discussão

### Atividades concluídas

| Nível | Atividade | Estrelas | XP |
| ---: | --- | ---: | ---: |
| 6 | Seguidor bang-bang | 2/3 | 60 XP |
| 6 | Seguidor proporcional | 3/3 | 70 XP |
| 6 | Parada na faixa de chegada | 2/3 | 100 XP |
| 6 | Seguidor de linha adaptativo | 3/3 | 80 XP |
| 6 | Seguidor de linha com classe PID | 3/3 | 70 XP |

### Resultados por etapa

Os valores abaixo são de uma execução de referência na mesma pista e servem
para comparar as tendências, não como medida absoluta de desempenho.

> **Nota (arena 7,5 m × 5 m):** depois da mudança da arena padrão, a pista
> passou de 4 m × 3 m para 7,5 m × 5 m. Os tempos desta seção foram medidos na
> pista anterior; na pista atual, as execuções de referência ficaram em cerca
> de 57 s (bang-bang), 52 s (proporcional), 52 s (adaptativo) e 48 s (PID) por
> volta.

- Bang-bang: uma volta em cerca de 31,6 s, com erro máximo próximo de 0,55 m e
  oscilação visível nas retas.
- Proporcional: uma volta em cerca de 29,2 s, com erro máximo próximo de 0,28 m
  e resposta mais suave que o bang-bang.
- Adaptativo: uma volta em cerca de 28,9 s, com erro máximo próximo de 0,24 m; a
  velocidade menor nas curvas compensa o tempo perdido nas retas.
- PID: uma volta em cerca de 26,5 s, com erro máximo próximo de 0,20 m e a
  melhor recuperação depois de um desvio provocado.
- Faixa de chegada: uma volta em cerca de 52,5 s na pista atual, terminando com
  os cinco sensores sobre a faixa preta e o robô parado.

A comparação mostra que o bang-bang é o mais fácil de implementar, mas o mais
suscetível a oscilação. O proporcional melhora bastante o conforto da correção.
O adaptativo é o mais conservador nas curvas. O PID entrega o melhor equilíbrio
entre tempo e erro, desde que o integral não sature e o derivativo não amplifique
o ruído dos sensores. O erro máximo do PID ficou abaixo do limite da rubrica e o
tempo por volta foi o menor do conjunto.

### Figuras e capturas

As capturas da simulação mostram a pista gerada, o robô alinhado à tangente no
início e a trajetória colorida ao final de cada execução. A pista é idêntica nas
quatro estratégias, o que torna a comparação justa. Também foi registrada uma
captura do momento em que o robô perde a linha e gira para recuperá-la.

## 4) Conclusão

O nível 6 cumpriu o objetivo de reunir todos os exercícios do seguidor de linha
em um único bloco. Começar pelo bang-bang ajuda a entender o papel do erro e do
limiar; o proporcional introduz o ganho; o adaptativo mostra como a velocidade
interage com a correção; o PID fecha o ciclo com os termos integral e derivativo;
e a faixa de chegada exercita a leitura conjunta dos sensores como evento de
parada. O projeto final consolida a comparação no relatório. A principal
dificuldade foi ajustar os ganhos sem aumentar a oscilação, e a principal
aprendizagem foi perceber que o melhor controlador depende do compromisso entre
tempo de volta, erro máximo e robustez à perda de linha.

## 5) Referências

- Material da trilha HiveBr, nível 6: atividades de seguidor de linha.
- Documentação do simulador HiveBr sobre sensores TCRT5000 e mapa de linha.
- Notas de aula sobre controle proporcional, integral e derivativo.
- Áström, K. J.; Murray, R. M. Feedback Systems: An Introduction for Scientists
  and Engineers. Princeton University Press.
