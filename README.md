# Customer Churn Analysis Dashboard

An interactive dashboard that identifies which customer segments are churning,
quantifies what that churn costs, and tests whether a targeted retention
campaign would pay for itself.

Built with Python, pandas, Streamlit and Altair.

## The question

Most churn analysis stops at "our churn rate is X%". That is not decision-useful.
A business needs to know three things:

1. Which customers are leaving?
2. What is that worth in revenue?
3. Is it cheaper to intervene than to lose them?

This dashboard answers all three, and lets the user change the underlying
assumptions to see how robust the answer is.

## What it does

- Calculates overall churn rate and the annual revenue it represents
- Breaks churn down by contract type and tenure band
- Cross-segments contract type, tenure and usage level to find the worst-performing
  groups, ranked by revenue at risk rather than churn rate alone
- Excludes cross-segments with fewer than 25 customers before ranking them
- Models a targeted retention campaign against a chosen segment and reports the
  net benefit after campaign cost
- Flags when the campaign does not pay for itself

## Why revenue at risk, not churn rate

A segment with 90% churn and 12 customers matters less than a segment with 60%
churn and 150 customers. Ranking by churn rate alone points effort at small,
loud problems. Ranking by revenue at risk points it at the ones worth fixing.

## Why confidence intervals

Small segments produce unstable churn rates. A group of 30 customers can show
70% churn through sampling variation alone. Every churn rate in this dashboard
carries a 95% confidence interval: the rate plus or minus 1.96 standard errors,
clipped to 0-100% so that a small group cannot push a bound past the ends of the
scale.

Segments are then ranked by the **lower bound** of their revenue at risk rather
than by the point estimate, so a segment cannot reach the top of the table on a
small sample alone. That ranking rule is the part that matters: it keeps the
recommendation away from segments that look alarming only because they are
small.

The cross-segment table and recommendation use a minimum segment size of 25
customers. This fixed floor removes very small groups before ranking. It is not
a guarantee of statistical reliability, so eligible segments still show 95%
confidence intervals and are ranked using the conservative lower bound.

## Example finding

On the sample data, the highest-value segment is month-to-month customers at
13 to 24 months tenure with below-median usage: 144 customers churning at 63%,
with a 95% interval of 55% to 71%, and roughly €49,000 of annual revenue at
risk (€43,000 at the conservative bound).

A retention offer to that segment, at €60 per customer and a 25% success rate,
returns a net benefit of about €3,600 centrally and €2,100 at the lower bound.
Because it clears its cost across the whole interval, the case does not depend
on having measured this segment's churn rate precisely. The break-even success
rate is 18% centrally and 20% conservatively, against the 25% assumed, so the
margin is real but not large.

## Assumptions

Revenue figures are derived from an average revenue per customer input, not from
billing data. Campaign cost and offer success rate are also user inputs. All
three are adjustable in the sidebar so the sensitivity of the conclusion can be
tested directly. They are assumptions, not findings, and the dashboard is
explicit about that.

## Running it

```bash
pip install -r requirements.txt
streamlit run app.py
```

Place `customer_churn.csv` in the same directory. If no file is found, the app
generates a sample dataset so it can be run without one.

Expected columns:

| Column | Type | Description |
|---|---|---|
| `contract_type` | string | Month-to-month, One year, Two year |
| `tenure_months` | int | Months since signup |
| `usage_hours` | float | Monthly usage |
| `churned` | int | 1 if churned, 0 otherwise |

## Possible extensions

- Replace the rules-based segmentation with a logistic regression or decision
  tree, and compare which surfaces better segments
- Model retention offers at different price points rather than a single flat cost
- Validate the assumed success rate against a holdout group rather than taking it
  as an input
