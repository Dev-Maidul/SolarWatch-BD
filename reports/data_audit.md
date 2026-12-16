# V1 source and quality audit

Akter, Shawon and Sarker (2025), [Mendeley Data V1](https://doi.org/10.17632/g6pxf8nnt6.1), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The publisher's Download All ZIP contains the original `Solar Dataset.zip`. Its SHA-256 is
`038a144bb645dc8901a5a4c8844fefd14e4b8f46930eff6febed5c21bc87fe95` and it contains 51,359,542 bytes. The verified original has 295 CSV files and zero other regular files. The local manifest records member sizes and retrieval time. The direct file endpoint returned a Cloudflare 403. The landing page's Download All route succeeded.

Three lexicographically ordered interior CSVs inspected were January 10, April 11 and September 9. Each contained the following case-sensitive header. The samples used comma delimiters, LF or CRLF and 12-hour clock strings. January used ISO dates and the other two used slash dates. April's first record has an empty air pressure field.

```text
Date,Time,Clean Temperature,Dusty Temperature,Clean Current,Dusty Current,Wind Speed,Humidity,Air Pressure,Tr(Hour),Ideal_Irradiance,Clean_Module_Irradiance,Dusty_Module_Irradiance,Clean_Module_Cumulative_Energy,Dusty_Module_Cumulative_Energy,Clean_Temperature(K),Dusty_Temperature(K),Clean_VOC,Dusty_VOC,Clean_pmp,Dusty_pmp,Clean_Panel_Point_Energy,Dusty_Panel_Point_Energy,Clean_Panel_Total_Energy,Dusty_Panel_Total_Energy
```

## Observations and eligibility

The normalized date range is **1 November 2019 through 30 October 2020** in Asia/Dhaka. The nominal campaign has 366 dates, 295 with recordings and 71 absent. Of those 366 dates, 274 meet the shared daylight coverage threshold of 80%. Mean coverage across all campaign dates was 76.8% on each panel and on shared timestamps. Expected coverage counts occupied 30-second slots from 06:00 inclusive to 18:00 exclusive. The 10th, 50th and 90th percentiles of within-panel, within-date cadence were all 30 seconds. [All counts and absent dates](quality.json).

| Panel | Normalized rows | Valid daylight rows |
| --- | ---: | ---: |
| Clean reference | 408,017 | 405,662 |
| Dusty comparison | 408,017 | 405,662 |

From 816,034 normalized panel rows, conflicting duplicate representatives excluded 82 and records outside nominal logging hours excluded 4,628. Every retained daylight observation had an eligible same-timestamp peer. No power row was missing, zero, negative or above the 30 W gross plausibility bound. The 20 Wp specification marks rated conditions. The 1,013 readings above this rating were flagged and retained. Current outside 0–2 A would be excluded. There were 322 rows in exact-power flat runs of at least ten minutes, 176 rows after within-day gaps longer than 75 seconds and 108 backwards time steps in source row order, all flagged for review. Unambiguous timestamps with nonmonotonic source order can still be sorted. No interpolation is applied. Days with inadequate coverage are marked unknown for daily gap analysis.

The calendar includes absent days at zero coverage. The trace figure uses points, so even the sparsest recorded day can be read without bridging missing data.

![Daily daylight coverage across the study period](coverage.png)

![Calculated power readings on a high-coverage day and the sparsest recorded day](daily_traces.png)
