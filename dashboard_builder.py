"""Render an offline report. All numeric series come from the reconciled CSVs."""

import json
from pathlib import Path


def build_dashboard(root, df, comp):
    data = {
        "trend": comp.to_dict("records"),
        "rows": df[
            [
                "month",
                "provider_code",
                "provider",
                "waiting",
                "within18",
                "over18",
                "over52",
            ]
        ].values.tolist(),
    }
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    template = (root / "dashboard_template.html").read_text(encoding="utf-8")
    (root / "dashboard.html").write_text(
        template.replace("__DATA__", payload), encoding="utf-8"
    )


if __name__ == "__main__":
    import pandas as pd

    root = Path(__file__).resolve().parent
    build_dashboard(
        root,
        pd.read_csv(root / "provider_month.csv"),
        pd.read_csv(root / "southampton.csv"),
    )
