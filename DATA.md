# Evidence and data boundaries

## Primary source

Akter, Sumaiya, Mehedi Hasan Shawon and Biplob Sarker (2025). A comprehensive dataset for monitoring photovoltaic panels and weather parameters in urban Bangladesh. Mendeley Data, V1. [DOI](https://doi.org/10.17632/g6pxf8nnt6.1) · [Files](https://data.mendeley.com/datasets/g6pxf8nnt6/1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cite the creators, version, link and licence and describe transformations in the README, report and dashboard.

The catalogue describes one Dhaka rooftop, two 20 W panels with different maintenance practices, November 2019 to October 2020, nominally 30-second samples between 06:00 and 18:00. Verify actual observed dates, timezone, columns, units, cleaning records and panel mapping before analysis. Never infer which panel was cleaned from higher output.

Recorded inputs include panel surface temperature, short-circuit current, humidity, wind speed and air pressure. The authors describe voltage, irradiance, power and cumulative energy as calculated. Inspect equations and file documentation. Avoid circular prediction via any same-time value that defines the target or is derived from it. Do not claim measured AC generation or utility savings. If power units or definitions fail verification, use paired short-circuit current as a clearly named proxy if supported, documenting the switch.

## Optional external check

[Howlader and Rabbi, Real-Time Solar Field Dataset, V1](https://doi.org/10.17632/x8wg7shknb.1). Fixed versus tracking systems have different geometry. Check licence, dates, sampling, units and features independently. Use for a transfer or ingestion stress test only if compatible. Never label one configuration as defective. No dependency on this dataset for the core release.

## Why Dhaka

[The Financial Express, 28 April 2026](https://thefinancialexpress.com.bd/economy/most-of-dhakas-rooftop-solar-systems-dead) reported an estimated inactivity problem in the DPDC service area. Treat this as context. A two-panel study cannot estimate citywide prevalence, identify the cause of a shutdown, or establish that an alert would restore a system. Keep the dates of the study and the news report distinct.

## Field validation that would be needed

Request independent maintenance logs, site inspections, measured inverter output and additional rooftops before claiming verified fault detection or commercial impact. A paired-panel reference requires a comparable neighbouring panel. Model-only monitoring has different assumptions. Report any difference in panel orientation, shading or sensors that could also explain a gap.
