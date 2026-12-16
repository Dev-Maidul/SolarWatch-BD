# External Dhaka dataset and transfer audit

MD Nazmul Howlader and Md Fajle Rabbi (2026), *Real-Time Solar Field Dataset*, Mendeley Data V1. [DOI](https://doi.org/10.17632/x8wg7shknb.1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The publisher's archive contains one UTF-8 CSV. Its 249,755 bytes match the file-level publisher SHA-256 in the [machine-readable audit](audit.json). The released records cover 1 January to 29 June 2025 with 2,880 rows, 180 dates, 16 readings per date from 09:00 to 16:30 and zero duplicate timestamps, date/time field disagreements or nonfinite numeric entries. The timestamps have no offset and are interpreted as Asia/Dhaka wall time based on the sites and clock hours. The observed within-day interval is **30 minutes** for all 2,700 steps. The catalogue describes 30-second acquisition. How the published half-hour file was sampled or aggregated is undocumented.

The fixed and tracking panels provide voltage, current and power on the same row. There is one shared irradiance column (300.81 to 1,075.95 W/m²) and one temperature column (26.24 to 37.15 °C). The catalogue describes calibrated environmental sensors, but the released CSV and metadata do not identify the irradiance plane, sensor configuration for each panel or whether the temperature channel is ambient or panel temperature. The dataset contains no confirmed fault intervals.

## Electrical and transfer checks

Fixed power agrees with voltage × current within 0.02 W on all 2,880 records; its recorded range is 0.083 to 1.397 W. Tracking power agrees within the same tolerance on 2,879 records. The first tracking row reports 0.141 W against approximately 1.497 W from 10.62 V × 0.141 A. Keep the discrepancy in the audit without correcting the source. Repetition of 12.00 V is also counted in the audit, with circuit limiting, sensor clipping and other explanations unresolved.

**Cross-dataset generalization is blocked by measurement incompatibility.** The primary target is calculated maximum power of nominal 20 Wp panels. Here the published power tracks operating voltage × current, and the nameplate rating, electrical loading and complete orientation metadata are unavailable. The fixed and tracking geometries are incompatible with a clean/unmaintained reference interpretation. The primary local humidity, pressure and wind channels are unavailable, and the released cadence cannot reproduce the original 15-minute alert windows. Scaling by an observed maximum or resampling to a finer cadence would conceal these differences. No transfer MAE, detection rate or field-fault conclusions were generated.

Run `make external` to download, verify and audit the publisher file. If required, save the publisher's Download All archive and use `make external ARCHIVE="/path/to/archive.zip"`. The original file remains in the ignored local cache.
