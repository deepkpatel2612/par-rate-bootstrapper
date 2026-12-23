import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bootstrap
from bootstrap import par_curve, spot_rates

# Made-up yields, not market data
PAR = {
    "1 Mo": 4.0, "3 Mo": 4.1, "6 Mo": 4.0, "1 Yr": 3.8, "2 Yr": 3.6, "3 Yr": 3.6,
    "5 Yr": 3.8, "7 Yr": 4.0, "10 Yr": 4.2, "20 Yr": 4.8, "30 Yr": 4.7,
}


def test_par_bonds_reprice_to_100():
    zero = bootstrap.bootstrap(par_curve(PAR))
    for i in range(2, len(zero)):
        coupon = zero["Par Yield"][i] / 2
        price = coupon * zero["Discount Factor"][: i + 1].sum() + 100 * zero["Discount Factor"][i]
        assert price == pytest.approx(100)


def test_flat_curve_gives_flat_spot_rates():
    spot = spot_rates({tenor: 4.0 for tenor in PAR})
    long_end = spot.loc[spot["Years"] >= 1, "Spot Rate Annualized"]
    assert np.allclose(long_end, 1.02**2 - 1)


def test_unknown_tenor_is_rejected():
    with pytest.raises(ValueError, match="Unrecognised"):
        par_curve({**PAR, "50 Yr": 5.0})


def test_csv_output(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, "fetch_par_yields", lambda date: PAR)
    path = tmp_path / "rates.csv"
    bootstrap.main(["2026-06-30", "--output", str(path)])
    table = pd.read_csv(path)
    assert list(table.columns) == ["Date", "Tenor", "Years", "Spot Rate Annualized"]
    assert len(table) == 13
    assert set(table["Date"]) == {"2026-06-30"}
    assert table["Spot Rate Annualized"].notna().all()
