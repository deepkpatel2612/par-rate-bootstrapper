"""Bootstrap annualised spot rates from US Treasury par yields and save them to CSV.

Usage: python bootstrap.py 2026-06-30
"""
import argparse
import io

import numpy as np
import pandas as pd
import requests

TREASURY_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve"
    "&field_tdr_date_value={year}&page&_format=csv"
)

TENOR_YEARS = {
    "1 Mo": 1 / 12, "1.5 Month": 1.5 / 12, "2 Mo": 2 / 12, "3 Mo": 3 / 12,
    "4 Mo": 4 / 12, "6 Mo": 6 / 12, "1 Yr": 1, "2 Yr": 2, "3 Yr": 3, "4 Yr": 4,
    "5 Yr": 5, "7 Yr": 7, "10 Yr": 10, "15 Yr": 15, "20 Yr": 20, "30 Yr": 30,
}

# Tenors reported in the outputs
KEY_TENORS = {
    "1M": 1 / 12, "3M": 3 / 12, "6M": 6 / 12, "1Y": 1, "2Y": 2, "3Y": 3, "4Y": 4,
    "5Y": 5, "7Y": 7, "10Y": 10, "15Y": 15, "20Y": 20, "30Y": 30,
}


def fetch_par_yields(date):
    """Return the Treasury par yields (in percent) published for a YYYY-MM-DD date."""
    target = pd.to_datetime(date)
    response = requests.get(TREASURY_URL.format(year=target.year), timeout=60)
    response.raise_for_status()
    table = pd.read_csv(io.StringIO(response.text))
    row = table[pd.to_datetime(table["Date"]) == target]
    if row.empty:
        raise ValueError(f"No Treasury par yields published for {date} (weekend or holiday?)")
    row = row.iloc[0].drop(labels=["Date", "Unnamed: 0"], errors="ignore")
    return {tenor: float(value) for tenor, value in row.items()}


def par_curve(par_yields):
    """Par yields by maturity in years, adding 4Y and 15Y as midpoints of their neighbours."""
    unknown = set(par_yields) - set(TENOR_YEARS)
    if unknown:
        raise ValueError(f"Unrecognised tenors in the source data: {sorted(unknown)}")
    points = dict(par_yields)
    points["4 Yr"] = (points["3 Yr"] + points["5 Yr"]) / 2
    points["15 Yr"] = (points["10 Yr"] + points["20 Yr"]) / 2
    curve = pd.Series({float(TENOR_YEARS[t]): y for t, y in points.items()})
    return curve.sort_index()


def bootstrap(curve):
    """Bootstrap a semi-annual curve out to 30 years from a par curve in percent."""
    years = np.arange(0.5, 30.5, 0.5)
    par = np.interp(years, curve.index.to_numpy(), curve.to_numpy())

    discount = np.empty(len(years))
    # The 6M and 1Y points are treated as zero-coupon yields
    for i in range(2):
        discount[i] = 1 / (1 + par[i] / 100 / 2) ** (2 * years[i])
    annuity = discount[0] + discount[1]
    for i in range(2, len(years)):
        discount[i] = (1 - annuity * par[i] / 100 / 2) / (1 + par[i] / 100 / 2)
        annuity += discount[i]

    total_return = (1 / discount) - 1
    return pd.DataFrame({
        "Years": years,
        "Par Yield": par,
        "Discount Factor": discount,
        "Spot Rate Annualized": (1 + total_return) ** (1 / years) - 1,
    })


def spot_rates(par_yields):
    """Spot rates (as decimals) at the key tenors. Below one year, the par yield is used."""
    curve = par_curve(par_yields)
    zero = bootstrap(curve)
    rates = []
    for years in KEY_TENORS.values():
        if years < 1:
            match = curve[np.isclose(curve.index, years)]
            rates.append(match.iloc[0] / 100 if len(match) else np.nan)
        else:
            match = zero.loc[np.isclose(zero["Years"], years), "Spot Rate Annualized"]
            rates.append(match.iloc[0])
    return pd.DataFrame({
        "Tenor": list(KEY_TENORS),
        "Years": [float(y) for y in KEY_TENORS.values()],
        "Spot Rate Annualized": rates,
    })


def main(argv=None):
    parser = argparse.ArgumentParser(description="Save Treasury spot rates for one date to CSV.")
    parser.add_argument("date", help="curve date, YYYY-MM-DD")
    parser.add_argument("--output", help="CSV path (default: spot_rates_YYYYMMDD.csv in this folder)")
    args = parser.parse_args(argv)

    table = spot_rates(fetch_par_yields(args.date))
    table["Years"] = table["Years"].round(5)
    table.insert(0, "Date", args.date)
    output = args.output or f"spot_rates_{args.date.replace('-', '')}.csv"
    table.to_csv(output, index=False)
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
