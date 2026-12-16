# Interview questions

1. **Why did you audit dates before drawing an energy trend?**  
   A normal ISO parser accepted dates that fell outside the source campaign. Seventeen members contained a month/day inversion that matched the day and month in the filename when swapped. I kept the original date, recorded explicit corrections and checked that removing those dates changed the median daily gap from 2.4% to 2.3%. [Data dictionary](data_dictionary.md) · [Paired results](../reports/paired_summary.json).

2. **How did you avoid inflating energy across gaps?**  
   I integrated calculated watts using trapezoids over identical elapsed intervals for both panels, capped each step at 75 seconds and prevented date transitions. I used the ratio of integrated matched energies for each day. A regression test hand-checks irregular 30- and 60-second steps. [Method](pairing.md) · [Test](../tests/test_pairing.py).

3. **What did weather contribute, and how did you rule out direct leakage?**  
   I compared the same Ridge estimator with a matched feature ablation. Adding independently recorded same-window weather improved holdout MAE from 3.01 W to 2.47 W. I excluded current, panel temperature, voltage, irradiance, the comparison output and later measurements and fit preprocessing on the earliest dates. [Design](evaluation_design.md) · [Holdout](../reports/holdout_accuracy.csv).

4. **Why did you keep the tree model when Ridge did slightly better on holdout?**  
   The tree had the lowest validation MAE, so it was frozen before test scoring. Weather Ridge achieved 2.47 W versus the tree's 2.51 W on test, and the clock median beat the tree in October. The holdout ranking is reported as evidence about seasonal generalization. [Frozen protocol](../configs/frozen.json) · [Monthly scores](../reports/holdout_accuracy.csv).

5. **Did you verify real fault detection?**  
   Observed alerts lacked maintenance labels. In the controlled test I injected known drops into copies and matched dated alerts one-to-one. The fixed paired and model rules detected 36 and three of 72 simulated drops respectively. Thirty-eight events already occurred on unchanged model controls. Field verification would require inverter telemetry and maintenance or inspection logs. [Simulated evidence](../reports/test_injection_summary.csv).
