# Running paired experiments

[Study protocol](protocol.md) · [Runner](../src/robust_tracking/experiment.py) · [Metrics](../src/robust_tracking/metrics.py)

After [installation](../README.md#installation), run the development sample from the repository root.

```bash
python scripts/run_experiment.py
```

The default run uses eight pilot seeds (10000–10007), all six scenarios and 1,024 particles. Each of the 48 traces is passed unchanged to all three filters. A filter receives no truth or fault schedule. The particle methods share random inputs. This produces 144 estimates of entire trajectories and 576 sets of phase scores.

Use `--study` for the full evaluation plan. It assigns 128 fresh seeds to the primary comparison and adds 256 and 4,096 particles on the first 32 of those seeds for Gaussian noise, contamination and outage. For budget comparisons, restrict the primary results and Kalman reference to those same 32 seeds. Do not compare a 32-path average with a 128-path average.

## Output tables

The default destination is `results/pilot/`, or `build/study/` with the study flag. Use `--output-root PATH` to change the parent directory. Rerunning replaces the five tables in that destination. The [tracked pilot summary](../results/pilot_recovery.csv) is a snapshot of the default recovery summary.

Each trajectory has a scenario, seed, method and particle count. Kalman uses zero for the particle count. Match methods by scenario and seed within the same phase or threshold. The runner stores the Kalman reference only once per trace.

| Table | Additional key | Interpretation |
|---|---|---|
| scores.csv | phase | Full path or before, during and after the 40-second window. RMSE, MAE, 95th percentile absolute position error and central interval metrics include prediction-only steps. |
| recovery.csv | threshold | Time to confirmation and a separate True/False event flag for each transient fault. |
| recovery_summary.csv | threshold, grouped across seeds | Fraction confirmed, mean capped time and first update at which half the paths have confirmed. A blank median means fewer than half recovered. |
| diagnostics.csv | t | Outage steps 135–145. Signed position estimate minus truth and minus Kalman, pre-resampling effective sample size and resampling decision. |
| timing.csv | — | Wall seconds per filter call including posterior summaries. Excludes simulation, scoring and file writes. Minimum effective sample size and resampling fraction over all steps apply only to particle filters. |

Position is measured in metres, velocity in metres per second. Coverage is a fraction. Interval width and interval score are in metres. Average trajectory metrics within each group, keeping the full phase separate from its three parts. Runtime depends on hardware and load.

## Reading the recovery flag

Updates start at 140 s. The fifth consecutive absolute error within the tolerance confirms recovery. At the primary 2 m threshold the earliest possible confirmation is update 5, even if the tracker never left tolerance. A confirmation on the last sample and a failure to confirm both contribute 100 updates to the capped mean. Only the former counts toward the confirmation rate. Parse the CSV flag by comparing with the string `"True"` because both nonempty strings are truthy in Python.

The [metric tests](../tests/test_metrics.py) cover these boundary cases. The [integration checks](../tests/test_experiment.py) independently reconstruct scores and recovery from filter outputs.

## Verify the full evaluation

Run `make reproduce` after installation. The target generates the five trajectory tables above, calculates the five [analysis tables](study.md#timing-and-reproduction) and checks the result against the published study. By default, all ten new tables go under `build/study/`. Use a separate destination such as `make reproduce STUDY_ROOT=build/run2` to keep multiple runs. Reserve `results/` for the published reference. The runner rejects the published study directory as a destination.

To check an existing run without rerunning the simulation, use `make verify` or `python scripts/verify_study.py --study-dir build/run2/study`. The verifier expects deterministic row order. It checks headers, row counts, identifiers, missing entries and event flags. Floating-point values use absolute and relative tolerances of 1e-10. Measured seconds, median milliseconds and runtime ratios must be finite and positive but may change across runs. Minimum ESS and resampling rates still have to match.

If a check fails, inspect the reported table and row before changing the reference. Check Python and package versions, seed ranges and particle counts. A small numerical difference near a resampling threshold can change subsequent particle ancestry, so inspect the first discrepancy even when aggregate metrics look close.
