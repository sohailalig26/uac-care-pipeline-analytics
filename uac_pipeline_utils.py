"""Shared data loading, cleaning, KPI calculation, and streak helpers for the UAC Care Pipeline dashboard."""

import numpy as np
import pandas as pd

DEFAULT_CSV_NAME = "HHS_Unaccompanied_Alien_Children_Program.csv"

REQUIRED_COLUMNS = (
    "date",
    "cbp_apprehended",
    "cbp_custody",
    "cbp_transferred",
    "hhs_care",
    "hhs_discharged",
)


def load_and_prepare_data(source) -> tuple[pd.DataFrame, dict]:
    """Load, clean, and derive care-pipeline efficiency metrics."""
    raw = pd.read_csv(source)
    raw_rows = len(raw)
    df = raw.dropna(how="all").copy()
    dropped_rows = raw_rows - len(df)

    renamed = {}
    for col in df.columns:
        cl = str(col).strip().lower()
        if "date" in cl:
            renamed[col] = "date"
        elif "apprehended" in cl:
            renamed[col] = "cbp_apprehended"
        elif "in cbp custody" in cl:
            renamed[col] = "cbp_custody"
        elif "transferred out" in cl:
            renamed[col] = "cbp_transferred"
        elif "in hhs care" in cl:
            renamed[col] = "hhs_care"
        elif "discharged from hhs" in cl:
            renamed[col] = "hhs_discharged"
    df = df.rename(columns=renamed)

    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(missing)}.")

    num_cols = [
        "cbp_apprehended",
        "cbp_custody",
        "cbp_transferred",
        "hhs_care",
        "hhs_discharged",
    ]
    for col in num_cols:
        df[col] = (
            df[col]
            .astype(str)
            .str.replace(",", "", regex=False)
            .str.strip()
        )
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["date"] = pd.to_datetime(df["date"], format="mixed", errors="coerce")
    df = df.dropna(subset=["date"])
    df = df.sort_values("date").drop_duplicates(subset=["date"]).reset_index(drop=True)

    if df.empty:
        raise ValueError("No valid dated records were found in the uploaded CSV.")

    df["transfer_eff_ratio"] = np.where(
        df["cbp_custody"] > 0, df["cbp_transferred"] / df["cbp_custody"], np.nan
    )
    df["discharge_eff"] = np.where(
        df["hhs_care"] > 0, df["hhs_discharged"] / df["hhs_care"], np.nan
    )
    df["throughput_rate"] = np.where(
        df["cbp_apprehended"] > 0, df["hhs_discharged"] / df["cbp_apprehended"], np.nan
    )
    df["net_flow"] = df["cbp_apprehended"] - df["hhs_discharged"]
    df["total_custody"] = df["cbp_custody"] + df["hhs_care"]
    df["cbp_share_pct"] = np.where(
        df["total_custody"] > 0, 100.0 * df["cbp_custody"] / df["total_custody"], np.nan
    )
    df["dow"] = df["date"].dt.day_name()
    df["year"] = df["date"].dt.year
    df["year_month"] = df["date"].dt.to_period("M").astype(str)

    meta = {
        "raw_rows": raw_rows,
        "dropped_blank_rows": dropped_rows,
        "valid_rows": len(df),
        "date_min": df["date"].min(),
        "date_max": df["date"].max(),
    }
    return df, meta


def find_backlog_streaks(frame: pd.DataFrame) -> pd.DataFrame:
    """Detect consecutive reporting days where inflow exceeds discharges."""
    streaks = []
    start_date = None
    length = 0
    accumulated = 0.0
    prev_date = None

    for row in frame.itertuples(index=False):
        if pd.notna(row.net_flow) and row.net_flow > 0:
            if start_date is None:
                start_date = row.date
                length = 1
                accumulated = float(row.net_flow)
            else:
                length += 1
                accumulated += float(row.net_flow)
            prev_date = row.date
        else:
            if start_date is not None:
                streaks.append(
                    {
                        "Start Date": start_date.strftime("%Y-%m-%d"),
                        "End Date": prev_date.strftime("%Y-%m-%d"),
                        "Reporting Days": length,
                        "Net Backlog Added": int(round(accumulated)),
                    }
                )
                start_date = None
                length = 0
                accumulated = 0.0

    if start_date is not None:
        streaks.append(
            {
                "Start Date": start_date.strftime("%Y-%m-%d"),
                "End Date": prev_date.strftime("%Y-%m-%d"),
                "Reporting Days": length,
                "Net Backlog Added": int(round(accumulated)),
            }
        )

    if not streaks:
        return pd.DataFrame(
            columns=["Start Date", "End Date", "Reporting Days", "Net Backlog Added"]
        )
    return (
        pd.DataFrame(streaks)
        .sort_values(["Reporting Days", "Net Backlog Added"], ascending=False)
        .reset_index(drop=True)
    )
