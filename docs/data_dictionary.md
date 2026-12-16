# V1 data dictionary

The original CSVs are read one at a time inside the verified publisher ZIP. The importer expects UTF-8 with optional BOM, comma-separated wide rows, ISO or U.S. month-first dates, and a 12-hour clock with seconds. The slash ordering is supported by dates such as `10/30/2020` and cross-checked against member names. There is no timezone offset in the files. The rooftop location, the published 06:00–18:00 logging schedule and the recorded clock hours support interpreting the strings as Asia/Dhaka wall time (+06:00). This is a localization assumption, with no independent clock synchronization record.

| Source | Normalized field | Interpretation |
| --- | --- | --- |
| Date and Time | timestamp | Localized Dhaka instant, seconds |
| Clean / Dusty field prefixes | panel, maintenance_role | Publisher-labelled `clean` (regularly cleaned) and `dusty` (unmaintained). Cleaning dates are unavailable. |
| Clean / Dusty Temperature | surface_temp_c | Panel surface temperature in °C, consistent with the derived Kelvin column |
| Clean / Dusty Current | short_circuit_a | Measured short-circuit current, scaled from mA to A |
| Wind Speed | wind_speed_source | Independently measured weather, original scale. The public V1 package has no wind unit. |
| Humidity | humidity_pct | Relative humidity, interpreted on the 0–100 scale |
| Air Pressure | pressure_hpa | Air pressure, scale inferred as hPa from values close to 1,000 |
| Tr(Hour) | source_hour | Recorded fractional clock hour |
| Ideal_Irradiance | ideal_irradiance_source | Derived irradiance on publisher scale |
| {panel}_Module_Irradiance | module_irradiance_source | Derived panel irradiance on publisher scale |
| {panel}_Temperature(K) | derived_temp_k | Surface temperature in K |
| {panel}_VOC | derived_voc_v | Calculated open-circuit voltage in V |
| {panel}_pmp | power_w | Publisher-calculated maximum power in W, the study target |
| {panel}_Module_Cumulative_Energy | module_cumulative_energy_source | Publisher accumulator retained on its original scale |
| {panel}_Panel_Point_Energy, {panel}_Panel_Total_Energy | point_energy_source, total_energy_source | Original calculated energy fields retained for provenance; this project recomputes matched integrals |

The [V1 catalogue](https://doi.org/10.17632/g6pxf8nnt6.1) characterizes voltage, irradiance, maximum power and energy as derived. The related [field-study paper](https://doi.org/10.1109/WIECON-ECE52138.2020.9398017) documents the same two-panel setup and the winter subset. It gives a 20 Wp panel specification, short-circuit current of 1.46 A at rating, and a maximum-power calculation using open-circuit voltage, short-circuit current and fill factor. Its reported fill factor is 0.65. In the V1 files the median implied fill factor, computed as `pmp / (VOC × Current / 1000)`, is 0.65. This supports interpreting the current scale as mA and `pmp` as calculated watts. Actual operating DC and AC power were unavailable.

`source_file` is the relative ZIP member name and `source_row` is the one-based CSV record number including its header. A missing or unparsable timestamp sends the wide row to `rejected_timestamps.csv`. A missing or nonnumeric cell becomes null. `numeric_coercion` flags a nonblank invalid numeric cell, `clock_reset` flags negative within-member time steps and `filename_date_conflict` flags a disagreement with a recognizable member date. Duplicate keys are `timestamp, panel`. The first deterministic row represents each key, with `duplicated_timestamp` and `duplicate_conflict` identifying affected keys. All rows in duplicate groups are retained in a separate sidecar. Conflicting representatives are ineligible for analysis.

The default ISO interpretation exposed 17 members whose date cells contained transposed month/day values. Every discrepancy was an exact inversion in December 2019 or February 2020. The filenames, folder months and campaign period support the explicit, member-specific repair table in the config. The original date remains in `source_date`, and `date_repaired` marks the transformed rows. This is an inference from the archive and can be tested by excluding flagged dates.
