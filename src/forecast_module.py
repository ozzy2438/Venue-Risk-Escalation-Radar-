"""
Ekleme 1: Her venue için 8-dönem forecast (Prophet → ARIMA fallback).
Forecast sapması, urgency score'un 4. bileşeni olacak.
"""

import pandas as pd
import numpy as np
import warnings
from src.config import FORECAST_HORIZON

warnings.filterwarnings("ignore")


def _forecast_prophet(venue_ts: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Tek venue için Prophet forecast."""
    from prophet import Prophet

    model = Prophet(
        yearly_seasonality=False,       # Only 6 semi-annual points — not enough to fit year seasonality
        weekly_seasonality=False,
        daily_seasonality=False,
        changepoint_prior_scale=0.05,
        interval_width=0.90,
        seasonality_mode="additive",    # Additive prevents negative forecasts
    )
    model.fit(venue_ts[["ds", "y"]])

    future = model.make_future_dataframe(periods=horizon, freq="6MS")  # Semi-annual to match data
    forecast = model.predict(future)

    result = forecast[["ds", "yhat", "yhat_lower", "yhat_upper"]].tail(horizon).copy()
    result["yhat"] = result["yhat"].clip(lower=0)
    result["yhat_lower"] = result["yhat_lower"].clip(lower=0)
    return result


def _forecast_arima(venue_ts: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Fallback: ARIMA(1,1,1) — Prophet hata verirse."""
    from statsmodels.tsa.arima.model import ARIMA

    series = venue_ts.set_index("ds")["y"].asfreq("MS").ffill()
    model = ARIMA(series, order=(1, 1, 1))
    fitted = model.fit()
    pred = fitted.forecast(steps=horizon)

    yhat = np.maximum(pred.values, 0)
    return pd.DataFrame({
        "ds": pred.index,
        "yhat": yhat,
        "yhat_lower": yhat * 0.85,
        "yhat_upper": yhat * 1.15,
    })


def run_forecasts(df: pd.DataFrame) -> pd.DataFrame:
    """
    Tüm venue'lar için forecast üret.
    Prophet başarısız olursa ARIMA'ya düş.
    İkisi de başarısız olursa venue'yu atla.
    """
    all_forecasts = []
    success, fail = 0, 0

    for venue_name, grp in df.groupby("Venue"):
        venue_ts = (
            grp[["Period", "spend_per_egm"]]
            .rename(columns={"Period": "ds", "spend_per_egm": "y"})
            .sort_values("ds")
            .copy()
        )
        venue_ts["ds"] = pd.to_datetime(venue_ts["ds"], errors="coerce")
        venue_ts = venue_ts.dropna()

        if len(venue_ts) < 6:
            fail += 1
            continue

        try:
            fc = _forecast_prophet(venue_ts, FORECAST_HORIZON)
        except Exception:
            try:
                fc = _forecast_arima(venue_ts, FORECAST_HORIZON)
            except Exception:
                fail += 1
                continue

        fc["Venue"] = venue_name
        all_forecasts.append(fc)
        success += 1

    print(f"✅ Forecast tamamlandı: {success} başarılı, {fail} atlanan venue")

    if not all_forecasts:
        return pd.DataFrame(columns=["ds", "yhat", "yhat_lower", "yhat_upper", "Venue"])

    return pd.concat(all_forecasts, ignore_index=True)


def compute_forecast_deviation(
    latest: pd.DataFrame, forecasts: pd.DataFrame
) -> pd.DataFrame:
    """
    Her venue için forecast ortalama sapmasını hesapla.
    Bu değer urgency score'un 4. bileşeni olacak.
    """
    latest = latest.copy()

    if forecasts.empty:
        latest["forecast_deviation"] = 0.0
        return latest

    fc_agg = (
        forecasts.groupby("Venue")["yhat"]
        .mean()
        .reset_index()
        .rename(columns={"yhat": "forecast_mean"})
    )

    latest = latest.merge(fc_agg, on="Venue", how="left")
    latest["forecast_mean"] = latest["forecast_mean"].fillna(latest["spend_per_egm"])

    latest["forecast_deviation"] = (
        (latest["forecast_mean"] - latest["spend_per_egm"]).abs()
        / (latest["spend_per_egm"] + 1e-6)
    )

    return latest
