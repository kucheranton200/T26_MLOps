import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from prefect import task

from .preprocess import load_params
from .preprocess import preprocess as _run_preprocess


def preprocess_stage(
    params_path: str | Path,
    run_dir: str | Path,
    simulate_transient_failure: bool = False,
) -> dict[str, Any]:
    """Чистая функция preprocess с записью 02-preprocess.json."""
    out_dir = Path(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    marker_path = out_dir / ".retry-once"
    report_path = out_dir / "02-preprocess.json"

    if simulate_transient_failure and not marker_path.exists():
        marker_path.write_text(
            "simulated transient failure (first attempt); use a new run dir to re-demo",
            encoding="utf-8",
        )
        raise OSError(
            "Simulated transient failure. The next attempt will proceed "
            f"because marker {marker_path} exists."
        )

    params = load_params(params_path)
    output_path = _run_preprocess(params)
    features_cfg = params.get("features", {})

    report: dict[str, Any] = {
        "stage": "preprocess",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "params_path": str(params_path),
        "output_path": str(output_path),
        "features_config": features_cfg.get("config", "early"),
        "target_col": features_cfg.get("target_col"),
        "simulate_transient_failure": simulate_transient_failure,
        "passed": True,
        "errors": [],
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


@task(name="preprocess", retries=2)
def preprocess(
    params_path: str | Path,
    run_dir: str | Path,
    simulate_transient_failure: bool = False,
) -> dict[str, Any]:
    return preprocess_stage(
        params_path=params_path,
        run_dir=run_dir,
        simulate_transient_failure=simulate_transient_failure,
    )
