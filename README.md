# SLAM e Localização com AMCL — gmapping vs. hector_slam

Comparação entre dois métodos de SLAM (`gmapping` e `hector_slam`) na
geração do mapa do LaR simulado no Gazebo, seguida de localização com
`AMCL` executado separadamente sobre cada mapa, com comparação
quantitativa e qualitativa em relação ao ground truth do Gazebo.

## Estrutura do repositório

```
slam_amcl_comparison/
├── launch/
│   ├── gmapping.launch      # gera o mapa com gmapping
│   ├── hector_slam.launch   # gera o mapa com hector_slam
│   └── amcl.launch          # roda AMCL sobre um mapa ja salvo (map_server + amcl + logger)
├── scripts/
│   ├── pose_logger.py       # grava CSV: pose AMCL vs ground truth do Gazebo
│   └── compute_metrics.py   # calcula RMSE, erro final, erro angular, estabilidade e gera graficos
├── maps/                    # mapas salvos (.pgm + .yaml) — gerados apos rodar o SLAM
├── results/                 # CSVs, graficos e metrics_summary.md — gerados apos rodar o AMCL
├── package.xml
├── CMakeLists.txt
└── README.md
```

## Pré-requisitos

```bash
sudo apt install ros-<distro>-gmapping ros-<distro>-hector-mapping \
                  ros-<distro>-amcl ros-<distro>-map-server
pip3 install pandas numpy matplotlib --break-system-packages
```

Coloque este pacote dentro do seu workspace catkin (`~/catkin_ws/src/`) e compile:

```bash
cd ~/catkin_ws
catkin_make   # ou catkin build
source devel/setup.bash
```

## Passo 1 — Gerar o mapa com gmapping

Terminal 1 (simulação):
```bash
roslaunch <seu_pacote_husky> lar_gazebo.launch
```

Terminal 2 (SLAM):
```bash
roslaunch slam_amcl_comparison gmapping.launch
```

Terminal 3 (teleoperação — percorra TODO o ambiente, incluindo cantos e salas):
```bash
roslaunch husky_control teleop.launch
# ou rosrun teleop_twist_keyboard teleop_twist_keyboard.py
```

Terminal 4 (visualização, opcional):
```bash
rosrun rviz rviz
```

Ao terminar de mapear, salve o mapa:
```bash
rosrun map_server map_saver -f $(rospack find slam_amcl_comparison)/maps/gmapping_map
```

Encerre a simulação e o gmapping (`Ctrl+C`) antes do próximo passo.

## Passo 2 — Gerar o mapa com hector_slam

Repita o processo do Passo 1, trocando o launch de SLAM:

```bash
roslaunch slam_amcl_comparison hector_slam.launch
```

E salve com um nome diferente:
```bash
rosrun map_server map_saver -f $(rospack find slam_amcl_comparison)/maps/hector_map
```

> **Importante:** reinicie a simulação do Gazebo entre os dois mapeamentos
> (mesma trajetória/velocidade de teleoperação, na medida do possível) para
> que a comparação entre os métodos seja justa.

## Passo 3 — Rodar o AMCL sobre cada mapa

Com a simulação do Gazebo rodando novamente (robô na pose inicial conhecida):

**AMCL sobre o mapa do gmapping:**
```bash
roslaunch slam_amcl_comparison amcl.launch \
  map_file:=$(rospack find slam_amcl_comparison)/maps/gmapping_map.yaml \
  run_name:=gmapping \
  robot_model_name:=husky
```

Teleoperar o robô por uma trajetória (de preferência a mesma nos dois casos),
depois `Ctrl+C` — o `pose_logger.py` salva automaticamente
`results/gmapping_poses.csv`.

**Reinicie a simulação** e repita para o mapa do hector:
```bash
roslaunch slam_amcl_comparison amcl.launch \
  map_file:=$(rospack find slam_amcl_comparison)/maps/hector_map.yaml \
  run_name:=hector \
  robot_model_name:=husky
```

Isso gera `results/hector_poses.csv`.

> Ajuste `robot_model_name` para o nome real do seu modelo em
> `/gazebo/model_states` (confira com `rostopic echo /gazebo/model_states -n1`).

## Passo 4 — Calcular as métricas e gerar os gráficos

Não precisa do ROS rodando para este passo:

```bash
cd $(rospack find slam_amcl_comparison)/scripts
python3 compute_metrics.py --runs gmapping hector --results_dir ../results
```

Isso gera em `results/`:
- `metrics_summary.md` — tabela com RMSE de posição, erro final, erro máximo,
  desvio padrão do erro (estabilidade) e RMSE de orientação
- `trajectory_comparison.png` — trajetória estimada vs. ground truth, lado a lado
- `error_over_time.png` — erro de posição ao longo do tempo, para os dois mapas

## Resultados quantitativos

*(preencher após rodar `compute_metrics.py` — a tabela abaixo é gerada
automaticamente em `results/metrics_summary.md`, copie o conteúdo aqui)*

| Métrica | gmapping | hector |
|---|---|---|
| RMSE de posição (m) | — | — |
| Erro final de posição (m) | — | — |
| Erro máximo de posição (m) | — | — |
| Desvio padrão do erro / estabilidade (m) | — | — |
| RMSE de orientação (graus) | — | — |

## Análise qualitativa dos mapas

*(preencher observando `maps/gmapping_map.pgm` e `maps/hector_map.pgm` no rviz ou em um visualizador de imagem)*

| Critério | gmapping | hector_slam |
|---|---|---|
| Completude do mapa | | |
| Distorções visíveis | | |
| Paredes desalinhadas | | |
| Obstáculos falsos (ruído/fantasmas) | | |
| Regiões desconhecidas (não exploradas) | | |
| Qualidade da localização com AMCL | | |

## Discussão

*(preencher — 1 a 2 parágrafos)*

- **Qual método produziu o melhor mapa?** Justifique com base na análise
  qualitativa acima (completude, distorções, alinhamento de paredes) e
  relacione com a diferença teórica entre os métodos: o gmapping usa um
  filtro de partículas Rao-Blackwellized apoiado fortemente na odometria,
  enquanto o hector_slam faz scan matching direto entre scans de laser
  consecutivos, sem depender de odometria.

- **Qual mapa permitiu melhor localização com AMCL?** Relacione com as
  métricas quantitativas da tabela (RMSE, erro final, estabilidade). Um
  mapa com paredes desalinhadas ou obstáculos falsos tende a produzir
  erro sistemático no AMCL, mesmo que o filtro de partículas em si esteja
  bem configurado — o AMCL só é tão bom quanto o mapa contra o qual ele
  compara os scans.

## Notas técnicas

- Os parâmetros do gmapping, hector_slam e AMCL usados estão documentados
  como comentários dentro dos respectivos arquivos `.launch` em `launch/`.
- O `pose_logger.py` casa cada mensagem de `/amcl_pose` com o ground truth
  mais recente de `/gazebo/model_states` (mesmo modelo do robô). Isso
  assume uma frequência de publicação alta o suficiente do Gazebo em
  relação ao AMCL para que o casamento seja razoavelmente síncrono.
- Se o nome do seu robô no Gazebo não for `husky`, ajuste o argumento
  `robot_model_name` no `amcl.launch`.
