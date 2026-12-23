# Par rate bootstrapper

Downloads the US Treasury daily par yield curve for one date, bootstraps it into annualised spot rates, and saves them to a CSV.

## Run it

```bash
pip install -r requirements.txt
python bootstrap.py 2026-06-30
```

This writes `spot_rates_20260630.csv` to the current folder. Use `--output` to choose another path. The date must be one on which the Treasury published rates, so not a weekend or holiday.

## Output

| Column | Meaning |
|---|---|
| Date | Date of the par yields |
| Tenor | 1M to 30Y |
| Years | Tenor in years |
| Spot Rate Annualized | Annually compounded spot rate, as a decimal |

## Method

1. Fetch the published par yields for the date.
2. Add 4Y and 15Y points as the midpoints of 3Y/5Y and 10Y/20Y.
3. Interpolate linearly to a semi-annual grid from 0.5 to 30 years.
4. Solve each discount factor in turn so that a par bond with semi-annual coupons prices at 100. The 6M and 1Y points are treated as zero-coupon yields.
5. Convert discount factors to annually compounded spot rates. Tenors below one year use the par yield directly.

## Tests

```bash
python -m pytest
```
