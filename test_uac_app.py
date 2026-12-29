from io import StringIO

import numpy as np
import pandas as pd
import pytest

from uac_pipeline_utils import find_backlog_streaks, load_and_prepare_data


HEADERS = [
    "Date",
    "Children apprehended and placed in CBP custody*",
    "Children in CBP custody",
    "Children transferred out of CBP custody",
    "Children in HHS Care",
    "Children discharged from HHS Care",
]


def load_csv(rows):
    return load_and_prepare_data(StringIO(pd.DataFrame(rows, columns=HEADERS).to_csv(index=False)))


def test_removes_blank_rows_and_normalizes_numbers():
    df, meta = load_csv(
        [
            ["December 2, 2025", "1,200", "100", "40", "2,484", "12"],
            [None, None, None, None, None, None],
        ]
    )

    assert meta["dropped_blank_rows"] == 1
    assert df.loc[0, "cbp_apprehended"] == 1200
    assert df.loc[0, "hhs_care"] == 2484
    assert "cbp_apprehended" in df.columns


def test_sorts_dates_and_keeps_first_duplicate():
    df, _ = load_csv(
        [
            ["December 3, 2025", 30, 10, 4, 100, 2],
            ["December 1, 2025", 10, 5, 2, 90, 1],
            ["December 3, 2025", 99, 10, 4, 100, 2],
        ]
    )

    assert list(df["date"].dt.day) == [1, 3]
    assert list(df["cbp_apprehended"]) == [10, 30]


def test_zero_denominators_produce_nan_efficiency_kpis():
    df, _ = load_csv([["December 1, 2025", 0, 0, 10, 0, 5]])

    assert np.isnan(df.loc[0, "transfer_eff_ratio"])
    assert np.isnan(df.loc[0, "discharge_eff"])
    assert np.isnan(df.loc[0, "throughput_rate"])
    assert np.isnan(df.loc[0, "cbp_share_pct"])


def test_single_reporting_row_is_valid():
    df, meta = load_csv([["December 1, 2025", 10, 5, 2, 100, 1]])

    assert len(df) == 1
    assert meta["valid_rows"] == 1
    assert df.loc[0, "throughput_rate"] == pytest.approx(0.1)


def test_missing_required_column_has_actionable_error():
    csv_text = "Date,Children in HHS Care\nDecember 1, 2025,10\n"

    with pytest.raises(ValueError, match="missing required columns"):
        load_and_prepare_data(StringIO(csv_text))


def test_backlog_streaks_split_at_non_backlog_observations_and_include_trailing_streak():
    frame = pd.DataFrame(
        {
            "date": pd.to_datetime(
                ["2025-12-01", "2025-12-02", "2025-12-03", "2025-12-04", "2025-12-05"]
            ),
            "net_flow": [3, 2, 0, 4, 1],
        }
    )

    streaks = find_backlog_streaks(frame)

    assert list(streaks["Reporting Days"]) == [2, 2]
    assert list(streaks["Net Backlog Added"]) == [5, 5]
    assert list(streaks["Start Date"]) == ["2025-12-01", "2025-12-04"]
