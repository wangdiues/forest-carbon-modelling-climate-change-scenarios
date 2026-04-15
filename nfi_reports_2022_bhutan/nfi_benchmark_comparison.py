"""
NFI Benchmark Comparison Module

Compares pipeline outputs against official Bhutan NFI carbon stock estimates
from Volume II (State of Forest Carbon Report 2023).

This module can be integrated into the main pipeline's validation stage or
run standalone after a pipeline run.

Usage:
    python nfi_benchmark_comparison.py --nfi-data ./extracted --pipeline-output ../outputs/runs/latest
"""

import json
import argparse
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


SCRIPT_DIR = Path(__file__).parent


class NFIBenchmarkComparator:
    """Compare pipeline carbon estimates against NFI official values."""

    def __init__(self, nfi_data_dir, pipeline_output_dir, results_dir=None):
        self.nfi_data_dir = Path(nfi_data_dir)
        self.pipeline_output = Path(pipeline_output_dir)
        self.results_dir = Path(results_dir) if results_dir else self.nfi_data_dir / "benchmark_results"
        self.results_dir.mkdir(exist_ok=True, parents=True)

        # NFI official values (to be populated from extracted data or manually entered)
        self.nfi_benchmarks = {
            "total_carbon_stock_tg": None,
            "agb_carbon_tg": None,
            "bgb_carbon_tg": None,
            "litter_carbon_tg": None,
            "deadwood_carbon_tg": None,
            "soc_0_30cm_tg": None,
            "soc_0_100cm_tg": None,
            "units": "Tg C (teragrams of carbon)",
            "reference": "Bhutan NFI Volume II, 2023",
        }

        # Load NFI data if available
        self._load_nfi_benchmarks()

    def _load_nfi_benchmarks(self):
        """Attempt to load NFI benchmark values from extracted data."""
        metadata_path = self.nfi_data_dir / "extraction_metadata.json"
        if metadata_path.exists():
            with open(metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
            print(f"Loaded NFI extraction metadata from {metadata_path}")
        else:
            print("WARNING: No NFI extraction metadata found. Benchmarks must be entered manually.")

    def load_pipeline_carbon_stock(self):
        """Load national carbon stock summary from pipeline output."""
        # Look for carbon stock summary CSV
        summary_files = list(self.pipeline_output.glob("**/carbon_stock_national_summary*.csv"))
        if not summary_files:
            print("WARNING: No carbon stock national summary found in pipeline output")
            return None

        latest = sorted(summary_files)[-1]
        df = pd.read_csv(latest)
        print(f"Loaded pipeline carbon summary from {latest}")
        print(f"Columns: {list(df.columns)}")
        print(f"Shape: {df.shape}")
        return df

    def load_pipeline_soc_summary(self):
        """Load SOC summary from pipeline output."""
        soc_files = list(self.pipeline_output.glob("**/soc_*summary*.csv"))
        if not soc_files:
            print("WARNING: No SOC summary found in pipeline output")
            return None

        results = {}
        for f in soc_files:
            key = f.stem
            df = pd.read_csv(f)
            results[key] = df
            print(f"Loaded SOC summary: {f.name} ({df.shape})")
        return results

    def load_pipeline_disturbance_summary(self):
        """Load litter/deadwood carbon from disturbance output."""
        dist_files = list(self.pipeline_output.glob("**/disturbance*summary*.csv"))
        if not dist_files:
            print("WARNING: No disturbance summary found in pipeline output")
            return None

        results = {}
        for f in dist_files:
            df = pd.read_csv(f)
            results[f.stem] = df
            print(f"Loaded disturbance summary: {f.name} ({df.shape})")
        return results

    def compare_totals(self, pipeline_df):
        """Compare national total carbon stocks."""
        comparison = {
            "metric": [],
            "nfi_value_tg": [],
            "pipeline_value_tg": [],
            "absolute_diff_tg": [],
            "percent_diff": [],
        }

        for metric in ["total_carbon_stock_tg", "agb_carbon_tg", "bgb_carbon_tg",
                       "litter_carbon_tg", "deadwood_carbon_tg", "soc_0_30cm_tg"]:
            nfi_val = self.nfi_benchmarks.get(metric)
            if nfi_val is None:
                continue

            # Extract corresponding pipeline value
            # This depends on the actual column names in your output
            pipeline_val = self._extract_pipeline_metric(pipeline_df, metric)

            if pipeline_val is not None:
                diff = pipeline_val - nfi_val
                pct_diff = (diff / nfi_val) * 100 if nfi_val != 0 else float("inf")

                comparison["metric"].append(metric)
                comparison["nfi_value_tg"].append(nfi_val)
                comparison["pipeline_value_tg"].append(pipeline_val)
                comparison["absolute_diff_tg"].append(diff)
                comparison["percent_diff"].append(pct_diff)

        if not comparison["metric"]:
            print("No comparable metrics found. Ensure NFI benchmarks are populated.")
            return None

        return pd.DataFrame(comparison)

    def _extract_pipeline_metric(self, df, metric_name):
        """Extract a metric value from pipeline output DataFrame."""
        # Map NFI metric names to pipeline column names
        # Adjust these mappings based on your actual pipeline output columns
        mapping = {
            "agb_carbon_tg": ["agb_carbon", "AGB_carbon", "agb", "AGB"],
            "bgb_carbon_tg": ["bgb_carbon", "BGB_carbon", "bgb", "BGB"],
            "total_carbon_stock_tg": ["total_carbon", "Total_carbon", "total"],
            "soc_0_30cm_tg": ["soc_0_30", "SOC_0_30", "soc_30cm"],
            "litter_carbon_tg": ["litter_carbon", "Litter_carbon", "litter"],
            "deadwood_carbon_tg": ["deadwood_carbon", "Deadwood_carbon", "deadwood"],
        }

        if metric_name not in mapping:
            return None

        for col_name in mapping[metric_name]:
            if col_name in df.columns:
                val = df[col_name].iloc[0] if len(df) > 0 else None
                try:
                    return float(val)
                except (ValueError, TypeError):
                    continue
        return None

    def create_comparison_plot(self, comparison_df):
        """Create a bar chart comparing NFI vs pipeline values."""
        if comparison_df is None or len(comparison_df) == 0:
            print("No data to plot")
            return None

        fig, ax = plt.subplots(figsize=(12, 6))

        x = np.arange(len(comparison_df))
        width = 0.35

        nfi_vals = comparison_df["nfi_value_tg"].values
        pipeline_vals = comparison_df["pipeline_value_tg"].values

        bars1 = ax.bar(x - width/2, nfi_vals, width, label="NFI Official", color="#2196F3", alpha=0.8)
        bars2 = ax.bar(x + width/2, pipeline_vals, width, label="Pipeline Estimate", color="#FF9800", alpha=0.8)

        ax.set_xlabel("Carbon Pool")
        ax.set_ylabel("Carbon Stock (Tg C)")
        ax.set_title("Bhutan Forest Carbon: NFI Official vs Pipeline Estimates")
        ax.set_xticks(x)
        ax.set_xticklabels([m.replace("_", " ").title() for m in comparison_df["metric"]], rotation=45, ha="right")
        ax.legend()
        ax.grid(axis="y", alpha=0.3)

        # Add value labels on bars
        for bar in bars1:
            height = bar.get_height()
            ax.annotate(f'{height:.1f}', xy=(bar.get_x() + bar.get_width()/2, height),
                       xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8)
        for bar in bars2:
            height = bar.get_height()
            ax.annotate(f'{height:.1f}', xy=(bar.get_x() + bar.get_width()/2, height),
                       xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8)

        plt.tight_layout()
        plot_path = self.results_dir / "nfi_vs_pipeline_comparison.png"
        fig.savefig(plot_path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved comparison plot: {plot_path}")
        return plot_path

    def generate_report(self, comparison_df):
        """Generate a markdown report of the comparison."""
        report_path = self.results_dir / "nfi_benchmark_report.md"

        with open(report_path, "w", encoding="utf-8") as f:
            f.write("# NFI Benchmark Comparison Report\n\n")
            f.write(f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write(f"**NFI Reference**: {self.nfi_benchmarks['reference']}\n\n")
            f.write("---\n\n")

            f.write("## NFI Official Benchmark Values\n\n")
            f.write("| Metric | Value (Tg C) |\n")
            f.write("|--------|-------------|\n")
            for metric, val in self.nfi_benchmarks.items():
                if metric == "units" or metric == "reference":
                    continue
                f.write(f"| {metric.replace('_', ' ').title()} | {val if val is not None else 'Not set'} |\n")

            f.write("\n---\n\n")

            if comparison_df is not None and len(comparison_df) > 0:
                f.write("## Comparison: NFI vs Pipeline\n\n")
                f.write("| Metric | NFI (Tg C) | Pipeline (Tg C) | Diff (Tg C) | Diff (%) |\n")
                f.write("|--------|-----------|----------------|-------------|----------|\n")
                for _, row in comparison_df.iterrows():
                    f.write(f"| {row['metric'].replace('_', ' ').title()} ")
                    f.write(f"| {row['nfi_value_tg']:.2f} ")
                    f.write(f"| {row['pipeline_value_tg']:.2f} ")
                    f.write(f"| {row['absolute_diff_tg']:.2f} ")
                    f.write(f"| {row['percent_diff']:.1f}% |\n")

                f.write("\n---\n\n")
                f.write("## Interpretation\n\n")
                f.write("- **Positive % diff**: Pipeline overestimates relative to NFI\n")
                f.write("- **Negative % diff**: Pipeline underestimates relative to NFI\n")
                f.write("- **Acceptable range**: ±10-15% is typical for remote sensing-based estimates\n")
                f.write("- **Large discrepancies**: May indicate need for calibration or bias correction\n")
            else:
                f.write("## No Comparison Available\n\n")
                f.write("NFI benchmark values must be populated from Volume II extracted data.\n")
                f.write("Edit the `nfi_benchmarks` dictionary in `nfi_benchmark_comparison.py` ")
                f.write("or ensure extraction metadata contains the required values.\n")

            f.write("\n---\n\n")
            f.write("## Next Steps\n\n")
            f.write("1. Review extracted NFI tables to populate benchmark values\n")
            f.write("2. Calibrate pipeline parameters if discrepancies exceed acceptable range\n")
            f.write("3. Investigate systematic biases by forest type or elevation\n")
            f.write("4. Document findings in project manuscripts\n")

        print(f"Saved benchmark report: {report_path}")
        return report_path

    def run_full_comparison(self):
        """Run the complete benchmark comparison."""
        print("=" * 80)
        print("NFI BENCHMARK COMPARISON")
        print("=" * 80)

        # Load pipeline outputs
        carbon_df = self.load_pipeline_carbon_stock()
        soc_data = self.load_pipeline_soc_summary()
        dist_data = self.load_pipeline_disturbance_summary()

        # Compare totals
        comparison = self.compare_totals(carbon_df) if carbon_df is not None else None

        if comparison is not None:
            print("\nComparison Results:")
            print(comparison.to_string(index=False))

        # Create visualization
        self.create_comparison_plot(comparison)

        # Generate report
        self.generate_report(comparison)

        # Save comparison as CSV
        if comparison is not None:
            csv_path = self.results_dir / "nfi_vs_pipeline_comparison.csv"
            comparison.to_csv(csv_path, index=False)
            print(f"Saved comparison CSV: {csv_path}")

        print(f"\n{'='*80}")
        print(f"BENCHMARK COMPARISON COMPLETE")
        print(f"{'='*80}")
        print(f"Results saved to: {self.results_dir.absolute()}")


def main():
    parser = argparse.ArgumentParser(description="Compare pipeline outputs vs NFI benchmarks")
    parser.add_argument("--nfi-data", type=str, default="./extracted",
                        help="Directory containing extracted NFI data")
    parser.add_argument("--pipeline-output", type=str, default="../outputs/runs/latest",
                        help="Directory containing pipeline run outputs")
    parser.add_argument("--results-dir", type=str, default=None,
                        help="Directory to save comparison results")
    args = parser.parse_args()

    comparator = NFIBenchmarkComparator(
        nfi_data_dir=args.nfi_data,
        pipeline_output_dir=args.pipeline_output,
        results_dir=args.results_dir,
    )
    comparator.run_full_comparison()


if __name__ == "__main__":
    main()
