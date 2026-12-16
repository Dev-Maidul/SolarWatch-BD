# Paired analysis

Match valid readings at their exact local timestamps. Each 15-minute window requires at least 24 occupied 30-second slots out of 30. Average the calculated watts using the shared samples. A 0.5 W reference gate (2.5% of the nominal 20 Wp rating) avoids unstable ratios near the floor. It excluded 1,415 otherwise covered windows. The signed gap is `(reference − comparison) / reference`. The 12,015 eligible windows had a median gap of 2.9%, with 2,504 negative gaps.

Daily calculated energy uses trapezoids between consecutive shared readings on the same day, rejecting steps longer than 75 seconds. Both panels use the same elapsed intervals. The daily signed gap is a ratio of the matched integrated sums, with at least 80% occupied slots, 9.6 matched hours and a mean reference of at least 0.5 W over those hours. The 273 eligible dates had a median gap of 2.4%, and 55 had negative gaps. Excluding the inferred date repairs left 258 eligible dates with a median gap of 2.3%. These are descriptive values for two panels. Shading, weather, sensor or panel differences, and maintenance history can all affect the comparison.

Reproduce with `make pair`. See [summary](../reports/paired_summary.json), [monthly table](../reports/paired_monthly.csv) and [matched analysis figure](../reports/paired.png).
