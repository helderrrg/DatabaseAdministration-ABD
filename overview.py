import os
import re
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# Configurations
EXPERIMENTS_DIR = 'experiments'
RESULTS_DIR = 'results'

# Create the results folder if it doesn't exist
if not os.path.exists(RESULTS_DIR):
    os.makedirs(RESULTS_DIR)

def get_experiment_groups():
    """
    Walks the experiments folder and groups subfolders by suffix
    (ignoring the timestamp YYYYMMDD_HHMMSS_).
    """
    groups = {}
    # Regex to capture the suffix: 8 digits (date) _ 6 digits (time) _ (rest)
    pattern = re.compile(r'^\d{8}_\d{6}_(.+)$')

    if not os.path.exists(EXPERIMENTS_DIR):
        print(f"Erro: A pasta '{EXPERIMENTS_DIR}' não foi encontrada.")
        return {}

    for folder_name in os.listdir(EXPERIMENTS_DIR):
        folder_path = os.path.join(EXPERIMENTS_DIR, folder_name)
        if os.path.isdir(folder_path):
            match = pattern.match(folder_name)
            if match:
                suffix = match.group(1)
                if suffix not in groups:
                    groups[suffix] = []
                groups[suffix].append(folder_path)

    return groups

def parse_transaction_log(filepath):
    """
    Reads the transactional_output.log file and extracts metrics.
    Returns two dictionaries: function_metrics and overall_metrics.
    """
    function_metrics = {}
    overall_metrics = {}

    try:
        with open(filepath, 'r') as f:
            lines = f.readlines()

        section = None
        for line in lines:
            line = line.strip()
            if not line:
                continue

            if "Response time per function" in line:
                section = "functions"
                continue
            elif "Overall metrics" in line:
                section = "overall"
                continue
            elif "---" in line:
                continue

            if "=" in line:
                parts = line.split("=")
                key = parts[0].strip()
                try:
                    val = float(parts[1].strip())

                    if section == "functions":
                        function_metrics[key] = val
                    elif section == "overall":
                        # Normalize names to make them consistent
                        if "throughput" in key:
                            overall_metrics["Throughput (txn/s)"] = val
                        elif "response time" in key:
                            overall_metrics["Total Latency (ms)"] = val
                        elif "abort rate" in key:
                            overall_metrics["Abort Rate (%)"] = val
                except ValueError:
                    pass

    except Exception as e:
        print(f"Aviso: Erro ao ler {filepath}: {e}")

    return function_metrics, overall_metrics

def process_analytical_results(groups):
    """
    Processes analytical_results.csv
    Generates a comparative bar chart per Query.
    """
    print("A processar Analytical Results...")

    # Structure to hold means per group: { 'group': { 'Q1': 100, 'Q2': 200 } }
    group_means = {}

    for suffix, paths in groups.items():
        dfs = []
        for path in paths:
            file_path = os.path.join(path, 'analytical_results.csv')
            if os.path.exists(file_path):
                try:
                    df = pd.read_csv(file_path)
                    # Assuming columns: query, time_ms
                    dfs.append(df)
                except Exception as e:
                    print(f"Erro ao ler {file_path}: {e}")

        if dfs:
            # Concatenate and group by query to compute the mean
            combined = pd.concat(dfs)
            mean_df = combined.groupby('query')['time_ms'].mean()
            group_means[suffix] = mean_df

    if not group_means:
        return

    # Prepare data for plot and CSV
    # Create a single DF where columns are groups and index are queries
    final_df = pd.DataFrame(group_means)

    # Save CSV
    csv_path = os.path.join(RESULTS_DIR, 'analytical_query_latency.csv')
    final_df.to_csv(csv_path)
    print(f" -> CSV salvo: {csv_path}")

    # Generate Plot
    ax = final_df.plot(kind='bar', figsize=(10, 6))
    plt.title('Latência Média por Query Analítica')
    plt.ylabel('Tempo (ms)')
    plt.xlabel('Query')
    plt.xticks(rotation=45)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()

    img_path = os.path.join(RESULTS_DIR, 'analytical_query_latency.png')
    plt.savefig(img_path)
    plt.close()
    print(f" -> Gráfico salvo: {img_path}")

def process_system_metrics(groups):
    """
    Processes system_metrics.csv
    Generates line charts (time x metric) for CPU, RAM, Disk, etc.
    Uses Option A: Trim to the common minimum duration.
    """
    print("A processar System Metrics...")

    # Metrics to analyze (based on common header)
    metrics_to_plot = ['cpu_usr', 'ram_pct', 'disk_read_mb', 'disk_write_mb']

    # Dictionary to hold aggregated DataFrames per group
    # { 'baseline': df_mean, 'index': df_mean }
    aggregated_data = {}

    for suffix, paths in groups.items():
        dfs = []
        min_duration = float('inf')

        # 1. Load files and discover the minimum duration
        temp_dfs = []
        for path in paths:
            file_path = os.path.join(path, 'system_metrics.csv')
            if os.path.exists(file_path):
                try:
                    df = pd.read_csv(file_path)
                    # Sort by seconds (in case it's not)
                    df = df.sort_values('seconds')
                    max_sec = df['seconds'].max()
                    if max_sec < min_duration:
                        min_duration = max_sec
                    temp_dfs.append(df)
                except Exception as e:
                    print(f"Erro ao ler {file_path}: {e}")

        if not temp_dfs:
            continue

        # 2. Trim all DFs up to min_duration
        trimmed_dfs = []
        for df in temp_dfs:
            # Filter rows where seconds <= min_duration
            trimmed = df[df['seconds'] <= min_duration].copy()
            # Set seconds as index to facilitate alignment
            trimmed.set_index('seconds', inplace=True)
            # Remove non-numeric columns if any (e.g., timestamp string)
            numeric_cols = trimmed.select_dtypes(include=[np.number])
            trimmed_dfs.append(numeric_cols)

        # 3. Compute mean
        # Concatenate along a new axis or sum and divide
        # The easiest way with pandas: sum all and divide by number of runs
        # Or pd.concat and groupby index
        if trimmed_dfs:
            combined = pd.concat(trimmed_dfs)
            mean_df = combined.groupby(combined.index).mean()
            aggregated_data[suffix] = mean_df

    # Generate Charts and CSVs for each metric
    for metric in metrics_to_plot:
        plt.figure(figsize=(10, 6))

        # DataFrame to hold this specific metric for export to CSV
        metric_export_df = pd.DataFrame()

        has_data = False
        for suffix, df in aggregated_data.items():
            if metric in df.columns:
                plt.plot(df.index, df[metric], label=suffix)
                metric_export_df[suffix] = df[metric]
                has_data = True

        if has_data:
            metric_export_df.index.name = 'seconds'

            # Save CSV
            csv_name = f'system_{metric}.csv'
            csv_path = os.path.join(RESULTS_DIR, csv_name)
            metric_export_df.to_csv(csv_path)

            # Finalize Plot
            plt.title(f'Média de {metric} ao longo do tempo')
            plt.xlabel('Segundos')
            plt.ylabel(metric)
            plt.legend()
            plt.grid(True, linestyle='--', alpha=0.7)
            plt.tight_layout()

            img_name = f'system_{metric}.png'
            img_path = os.path.join(RESULTS_DIR, img_name)
            plt.savefig(img_path)
            plt.close()
            print(f" -> Guardado: {img_name} e {csv_name}")

def process_transactional_logs(groups):
    """
    Processes transactional_output.log
    Generates:
    1. Latency by Function chart (grouped)
    2. Overall Metrics chart (Throughput, Total Latency)
    """
    print("A processar Transactional Logs...")

    # Structures: { 'group': pd.Series_of_means }
    group_func_means = {}
    group_overall_means = {}

    for suffix, paths in groups.items():
        func_list = []
        overall_list = []

        for path in paths:
            file_path = os.path.join(path, 'transactional_output.log')
            if os.path.exists(file_path):
                f_metrics, o_metrics = parse_transaction_log(file_path)
                if f_metrics: func_list.append(f_metrics)
                if o_metrics: overall_list.append(o_metrics)

        if func_list:
            df_func = pd.DataFrame(func_list)
            group_func_means[suffix] = df_func.mean()

        if overall_list:
            df_overall = pd.DataFrame(overall_list)
            group_overall_means[suffix] = df_overall.mean()

    # --- 1. Latency by Function ---
    if group_func_means:
        df_funcs = pd.DataFrame(group_func_means)

        csv_path = os.path.join(RESULTS_DIR, 'transaction_functions_latency.csv')
        df_funcs.to_csv(csv_path)

        ax = df_funcs.plot(kind='bar', figsize=(12, 6))
        plt.title('Latência Média por Função Transacional')
        plt.ylabel('Tempo (ms)')
        plt.xticks(rotation=45, ha='right')
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.tight_layout()
        plt.savefig(os.path.join(RESULTS_DIR, 'transaction_functions_latency.png'))
        plt.close()
        print(" -> Latências por função processadas.")

    # --- 2. Overall Metrics (Throughput, Total Latency) ---
    if group_overall_means:
        df_overall = pd.DataFrame(group_overall_means)
        # We transpose so that: Index=Metrics, Columns=Groups
        # But for plotting, we want to compare metrics separately because scales differ

        csv_path = os.path.join(RESULTS_DIR, 'transaction_overall_metrics.csv')
        df_overall.to_csv(csv_path)

        # Generate separate charts for Throughput and Total Latency due to different scales
        # Throughput
        if "Throughput (txn/s)" in df_overall.index:
            plt.figure(figsize=(8, 6))
            df_overall.loc["Throughput (txn/s)"].plot(kind='bar', color=['skyblue', 'orange', 'green'][:len(df_overall.columns)])
            plt.title('Throughput Médio (Txn/s)')
            plt.ylabel('Txn/s')
            plt.grid(axis='y', linestyle='--', alpha=0.7)
            plt.tight_layout()
            plt.savefig(os.path.join(RESULTS_DIR, 'transaction_throughput.png'))
            plt.close()

        # Total Latency
        if "Total Latency (ms)" in df_overall.index:
            plt.figure(figsize=(8, 6))
            df_overall.loc["Total Latency (ms)"].plot(kind='bar', color=['salmon', 'lightgreen', 'violet'][:len(df_overall.columns)])
            plt.title('Latência Total Média (ms)')
            plt.ylabel('Tempo (ms)')
            plt.grid(axis='y', linestyle='--', alpha=0.7)
            plt.tight_layout()
            plt.savefig(os.path.join(RESULTS_DIR, 'transaction_total_latency.png'))
            plt.close()

        # Latency vs Throughput
        if "Throughput (txn/s)" in df_overall.index and "Total Latency (ms)" in df_overall.index:
            plt.figure(figsize=(10, 7))

            # Select data
            x_vals = df_overall.loc["Throughput (txn/s)"]
            y_vals = df_overall.loc["Total Latency (ms)"]

            # Generate dynamic colors
            colors = plt.colormaps['tab10'](np.linspace(0, 1, len(df_overall.columns)))

            # Plot each group as a point
            for i, group_name in enumerate(df_overall.columns):
                x = x_vals[group_name]
                y = y_vals[group_name]

                plt.scatter(x, y, s=300, color=colors[i], label=group_name, alpha=0.9, edgecolors='black', zorder=5)

                # Add text label next to the point
                plt.annotate(group_name, (x, y),
                             xytext=(10, 10), textcoords='offset points',
                             fontsize=10, fontweight='bold')

            # Search for baseline and index configurations to draw an arrow
            baseline_col = next((c for c in df_overall.columns if 'baseline' in c.lower()), None)
            index_col = next((c for c in df_overall.columns if 'index' in c.lower()), None)

            if baseline_col and index_col:
                start_x = x_vals[baseline_col]
                start_y = y_vals[baseline_col]
                end_x = x_vals[index_col]
                end_y = y_vals[index_col]

                # Draw the red curved arrow
                plt.annotate("",
                             xy=(end_x, end_y), xycoords='data',
                             xytext=(start_x, start_y), textcoords='data',
                             arrowprops=dict(arrowstyle="->",
                                             color="red",
                                             lw=2.5,
                                             connectionstyle="arc3,rad=-0.2"),
                             zorder=4)

                # Add the text "Otimização" in the middle of the arrow
                mid_x = (start_x + end_x) / 2
                mid_y = (start_y + end_y) / 2
                plt.text(mid_x, mid_y, "Otimização", color='red', fontsize=11, fontweight='bold', ha='center', va='bottom', rotation=-20)

            plt.title('Latência vs Throughput ')
            plt.xlabel('Throughput (txn/s)')
            plt.ylabel('Tempo (ms)')
            plt.grid(True, linestyle='--', alpha=0.6)
            plt.legend(title="Configurações")
            plt.tight_layout()

            scatter_path = os.path.join(RESULTS_DIR, 'transaction_tradeoff_scatter.png')
            plt.savefig(scatter_path)
            plt.close()

        print(" -> Métricas globais processadas.")

def main():
    print("--- Início do Processamento ---")
    groups = get_experiment_groups()

    if not groups:
        print("Nenhum grupo experimental encontrado. Verifica os nomes das pastas.")
        return

    print(f"Grupos detetados: {list(groups.keys())}")

    process_analytical_results(groups)
    process_system_metrics(groups)
    process_transactional_logs(groups)

    print("--- Processamento Concluído ---")
    print(f"Resultados disponíveis na pasta '{RESULTS_DIR}'")

if __name__ == "__main__":
    main()
