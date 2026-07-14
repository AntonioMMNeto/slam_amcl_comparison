#!/usr/bin/env python3
"""
compute_metrics.py

Roda FORA do ROS (nao precisa de roscore), depois que voce ja tem os CSVs
gerados pelo pose_logger.py em results/<run_name>_poses.csv.

Calcula, para cada run (gmapping, hector):
  - erro de posicao instantaneo
  - RMSE de posicao
  - erro final de posicao
  - RMSE de orientacao (erro angular normalizado em [-pi, pi])
  - estabilidade (desvio padrao do erro de posicao ao longo da trajetoria)

Gera:
  - results/metrics_summary.md      (tabela comparativa em markdown)
  - results/trajectory_comparison.png
  - results/error_over_time.png

Uso:
  python3 compute_metrics.py --runs gmapping hector --results_dir ../results
"""

import argparse
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def wrap_angle(a):
    """Normaliza angulo para o intervalo [-pi, pi]."""
    return (a + np.pi) % (2 * np.pi) - np.pi


def compute_run_metrics(df):
    dx = df["x_est"] - df["x_gt"]
    dy = df["y_est"] - df["y_gt"]
    pos_err = np.sqrt(dx**2 + dy**2)

    ang_err = wrap_angle(df["theta_est"] - df["theta_gt"])

    rmse_pos = float(np.sqrt(np.mean(pos_err**2)))
    final_err = float(pos_err.iloc[-1])
    rmse_ang = float(np.sqrt(np.mean(ang_err**2)))
    stability_std = float(np.std(pos_err))
    max_err = float(np.max(pos_err))

    return {
        "rmse_pos_m": rmse_pos,
        "final_pos_err_m": final_err,
        "rmse_ang_rad": rmse_ang,
        "rmse_ang_deg": float(np.degrees(rmse_ang)),
        "pos_err_std_m": stability_std,
        "max_pos_err_m": max_err,
        "n_samples": len(df),
        "pos_err_series": pos_err,
        "ang_err_series": ang_err,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", nargs="+", default=["gmapping", "hector"],
                         help="Nomes dos runs, correspondendo a <run>_poses.csv")
    parser.add_argument("--results_dir", default=".",
                         help="Diretorio onde estao os *_poses.csv e onde salvar os outputs")
    args = parser.parse_args()

    all_metrics = {}
    all_dfs = {}

    for run in args.runs:
        csv_path = os.path.join(args.results_dir, "%s_poses.csv" % run)
        if not os.path.exists(csv_path):
            print("[aviso] arquivo nao encontrado, pulando: %s" % csv_path)
            continue
        df = pd.read_csv(csv_path)
        df = df.sort_values("t").reset_index(drop=True)
        df["t_rel"] = df["t"] - df["t"].iloc[0]
        all_dfs[run] = df
        all_metrics[run] = compute_run_metrics(df)

    if not all_metrics:
        print("Nenhum CSV encontrado em %s. Rode o AMCL com o pose_logger primeiro." % args.results_dir)
        return

    # --- Tabela markdown ---
    md_path = os.path.join(args.results_dir, "metrics_summary.md")
    with open(md_path, "w") as f:
        f.write("# Resumo quantitativo — AMCL sobre cada mapa\n\n")
        f.write("| Métrica | " + " | ".join(all_metrics.keys()) + " |\n")
        f.write("|---" * (len(all_metrics) + 1) + "|\n")

        def row(label, key, fmt="{:.4f}"):
            vals = [fmt.format(all_metrics[r][key]) for r in all_metrics]
            f.write("| %s | %s |\n" % (label, " | ".join(vals)))

        row("RMSE de posição (m)", "rmse_pos_m")
        row("Erro final de posição (m)", "final_pos_err_m")
        row("Erro máximo de posição (m)", "max_pos_err_m")
        row("Desvio padrão do erro (estabilidade, m)", "pos_err_std_m")
        row("RMSE de orientação (graus)", "rmse_ang_deg")
        row("Número de amostras", "n_samples", fmt="{:.0f}")

    print("Tabela de metricas salva em: %s" % md_path)

    # --- Grafico 1: trajetorias (ground truth vs estimado) ---
    fig, axes = plt.subplots(1, len(all_dfs), figsize=(6 * len(all_dfs), 5), squeeze=False)
    for ax, (run, df) in zip(axes[0], all_dfs.items()):
        ax.plot(df["x_gt"], df["y_gt"], label="Ground truth", linewidth=2)
        ax.plot(df["x_est"], df["y_est"], label="AMCL estimado", linestyle="--")
        ax.set_title("Trajetória — mapa %s" % run)
        ax.set_xlabel("x (m)")
        ax.set_ylabel("y (m)")
        ax.axis("equal")
        ax.legend()
        ax.grid(True, alpha=0.3)
    plt.tight_layout()
    traj_path = os.path.join(args.results_dir, "trajectory_comparison.png")
    plt.savefig(traj_path, dpi=150)
    plt.close(fig)
    print("Grafico de trajetorias salvo em: %s" % traj_path)

    # --- Grafico 2: erro de posicao ao longo do tempo ---
    fig, ax = plt.subplots(figsize=(8, 5))
    for run, df in all_dfs.items():
        pos_err = all_metrics[run]["pos_err_series"]
        ax.plot(df["t_rel"], pos_err, label=run)
    ax.set_xlabel("Tempo (s)")
    ax.set_ylabel("Erro de posição (m)")
    ax.set_title("Erro de posição ao longo da trajetória")
    ax.legend()
    ax.grid(True, alpha=0.3)
    err_path = os.path.join(args.results_dir, "error_over_time.png")
    plt.tight_layout()
    plt.savefig(err_path, dpi=150)
    plt.close(fig)
    print("Grafico de erro ao longo do tempo salvo em: %s" % err_path)

    # --- Print resumo no terminal tambem ---
    print("\n=== Resumo ===")
    for run, m in all_metrics.items():
        print("\n[%s]" % run)
        print("  RMSE posicao:      %.4f m" % m["rmse_pos_m"])
        print("  Erro final:        %.4f m" % m["final_pos_err_m"])
        print("  Erro maximo:       %.4f m" % m["max_pos_err_m"])
        print("  Desvio padrao:     %.4f m" % m["pos_err_std_m"])
        print("  RMSE orientacao:   %.4f graus" % m["rmse_ang_deg"])


if __name__ == "__main__":
    main()
