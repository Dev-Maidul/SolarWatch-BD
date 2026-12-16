# Chronological evaluation

Partition the 295 observed Dhaka dates by date, keeping both panels together. Train on the earliest 177 dates, validate on the next 59, and hold out the final 59. Calendar gaps do not move any observation into another partition. The [split specification](../reports/split.json) records boundaries, source digest and counts. The partitions cover different seasons within a single year. Performance from one season or site cannot establish performance on another.

The prediction target is the publisher-calculated clean panel maximum power averaged across shared observations in a 15-minute window. Evaluation keeps windows with at least 80% shared coverage, including low-output windows. All candidates use exactly the same eligible timestamps and clipped nonnegative estimates. For alerts, a separate minimum expected-output gate applies.

| Inputs | Timing and interpretation |
| --- | --- |
| Clock slot, sine and cosine of local day phase and second harmonic | Available from the clock. Use the window midpoint. |
| Sine and cosine of year phase | Available from the local calendar, with leap-year normalization. |
| Mean wind speed, humidity and pressure | Independently logged within the window. Negative wind, humidity outside 0–100 and pressure outside the broad 850–1,100 hPa range are treated as missing. Values are available after the window. These are retrospective estimates. |

Exclude panel IDs, both panels' electrical readings, surface temperature used in the power/voltage derivation, reported voltage, derived irradiance, energy, source locations and any future samples. Use coverage to define eligibility only. Fit imputation, scaling, clock medians and model parameters on training dates only. Select and calibrate using validation only. The fixed final holdout metrics are produced by the evaluation command.
