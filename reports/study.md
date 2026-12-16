# SolarWatch BD research report

## Question and scope

On one Dhaka rooftop, when does the unmaintained comparison panel persistently fall below its regularly cleaned peer, and how much do independently recorded weather inputs improve estimates for the cleaned panel? The paired comparison is an observational study. The single-panel estimates and controlled stress tests use the same release with distinct eligibility, denominators and ground truth.

## Source and reconstruction

Akter, Shawon and Sarker (2025), *A comprehensive dataset for monitoring photovoltaic panels and weather parameters in urban Bangladesh*, Mendeley Data V1, [DOI](https://doi.org/10.17632/g6pxf8nnt6.1), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original ZIP contains 295 CSVs. The publisher labels the panels Clean and Dusty. Timestamp normalization assumes Dhaka wall time. An initial ISO-only interpretation put observations outside the campaign. Seventeen anomalous files all had exact month/day inversions relative to their filenames, so the importer applies and flags explicit repairs. The normalized archive covers 295 recorded dates out of a 366-date campaign. Of 408,059 raw paired rows, one had a missing date. After expansion and duplicate handling, 816,034 panel rows remained. Quality rules yielded 405,662 valid paired times. The original power formula and the V1 file values support interpreting the target as **calculated maximum power in watts**. [Data dictionary](../docs/data_dictionary.md) · [Quality audit](data_audit.md).

## Study A. Observed differences

Coverage uses distinct occupied 30-second slots between 06:00 and 18:00 local time. For each 15-minute window with at least 80% shared coverage and 0.5 W reference power, the signed gap is the difference divided by the reference mean. Daily gap uses the difference of matched integrated energy divided by reference energy, with 80% coverage, at least 9.6 valid matched hours and a mean reference of 0.5 W or more. Trapezoids skip gaps longer than 75 seconds and never cross dates.

The 12,015 eligible windows had a median gap of 2.9%. Across 273 eligible dates the median daily signed gap was 2.4%, with the comparison panel ahead on 55 days. Removing dates with inferred date repairs changed the median to 2.3% over 258 days. Monthly medians ranged from a 22.5% gap in December to −2.7% in October. These are descriptive comparisons of the two labelled panels. [Pairing design](../docs/pairing.md) · [Summary](paired_summary.json) · [Monthly data](paired_monthly.csv).

![Matched calculated energy, daily signed gaps and monthly daylight coverage](paired.png)

## Study B. Expected output

Fit all preprocessing and models only on 177 earlier dates. Use 59 dates for validation and reserve the last 59 dates as the locked holdout. The clock median is a simple reference. Ridge with clock/calendar features and the same Ridge with additional weather isolate the effect of independently recorded weather features. The compact histogram gradient boosting model can learn nonlinear relationships. All model scores use the same covered 15-minute windows. Same-window weather makes this retrospective. [Split and feature policy](../docs/evaluation_design.md) · [Frozen configuration](../configs/frozen.json).

| Model | Validation MAE (W) | Holdout MAE (W) | Holdout RMSE (W) | Holdout R² |
| --- | ---: | ---: | ---: | ---: |
| Clock median | 2.76 | 2.98 | 4.18 | 0.27 |
| Ridge, time | 2.70 | 3.01 | 3.88 | 0.37 |
| Ridge, time and weather | 2.27 | 2.47 | 3.22 | 0.57 |
| Histogram boosting, time and weather | 1.73 | 2.51 | 3.67 | 0.44 |

There were 2,682 validation and 2,806 holdout windows. The matched holdout ablation lowered Ridge MAE by 0.54 W, approximately 18%. The frozen tree improved on the clock median overall by 0.46 W, approximately 16%. It was worse than weather Ridge on holdout, and from September to October its MAE rose from 2.02 to 3.03 W. The October clock median reached 2.61 W. The monthly ranking change is evidence against assuming the validation winner is consistently best. Only 11 eligible holdout windows had coverage below 98%, limiting interpretation of the coverage comparison. [Validation scores](validation.csv) · [Holdout breakdown](holdout_accuracy.csv).

## Persistence and controlled stress test

Fixed and validation-calibrated rules monitor sustained paired or estimated-output shortfalls. An inadequate window, a long intersample gap or a date boundary interrupts persistence. Observed events are inspection candidates. The fixed observed paired rule produced three events in 59 eligible holdout dates. The fixed observed model rule produced 38. No maintenance truth labels were available.

Test 72 independently located drops per method using 10%, 20% and 40% steps for 30, 60 and 120 minutes. The synthetic comparison has mild controlled noise. Single-panel controls are unchanged copies of measured inputs and outputs, and the model output is held fixed during injection. One-to-one scoring credits confirmations only while the injected interval is active or at its end. Eight additional missing-data intervals per method were marked insufficient and had no overlapping alert. [Alert methods](../docs/alerts.md) · [Simulation strata](test_injection_results.csv).

| Holdout simulated rule | On-time detections | Unmatched alerts / 59 eligible dates | Alerts already on control |
| --- | ---: | ---: | ---: |
| Paired, fixed | 36 / 72 | 1 | 0 |
| Paired, calibrated | 35 / 72 | 0 | 0 |
| Model, fixed | 3 / 72 | 36 | 38 |
| Model, calibrated | 1 / 72 | 25 | 26 |

The model alerts missed most injected changes despite improving expected-output MAE. Baseline shape errors sometimes persist long enough to create alerts even before any intervention. Alert persistence also prevents timely detection of episodes shorter than the rule. The comparison panel simulation is favorable by construction, and these results give no field fault-detection sensitivity. [Event summary](events_summary.csv) · [Machine-readable evidence](metrics.json).

![Monthly holdout MAE and on-time simulated detection by rule](holdout.png)

## Applicability and limitations

The dataset covers one rooftop and two panels with unknown inspection dates. Sensor differences, shading, maintenance and local environmental variation can all influence the signed gap. Wind units are unavailable. Estimated maximum power and its integrated energy describe a calculated quantity. Field validation would require measured inverter output, synchronized weather and electrical logs, verified maintenance events and multiple sites spanning more than one annual cycle.

The project relates to distributed generation at the University of Vaasa through asset-level monitoring of rooftop PV. Deployment at grid scale would add feeder context, uncertainty and network operating limits. [Vaasa Smart Grid Solutions](https://www.uwasa.fi/en/education/masters-programmes/smart-energy/smart-cities-and-communities) · [Distributed generation syllabus](https://www.ehu.eus/en/web/master/master-smart-cities-communities/syllabus).

The timestamp repairs, record provenance, gap detection and missing-data state relate to sensor networks at International Hellenic University. A physical follow-up could measure how clock drift, packet loss and low-power telemetry affect inspection decisions. [IHU Wireless Communications and Networks](https://st.ihu.gr/posts/post-course/wireless-communications-and-networks).

At UPV/EHU, the study relates to PV integration in buildings and its dependence on orientation and local weather. A building-level study would connect measured inverter output with orientation, shading, demand and maintenance records. [UPV/EHU Renewable Energy in Buildings syllabus](https://www.ehu.eus/en/web/master/master-smart-cities-communities/syllabus).

## Reproduction

Run `make setup PYTHON=python3.13`, `make lint test` and `make pipeline`. The pipeline builds a fresh output directory and checks the published V1 digest and [versioned protocol](../configs/frozen.json). The committed [metrics](metrics.json) give the exact source and configuration hashes. The dashboard reads prepared files and performs no model fitting during interaction.
