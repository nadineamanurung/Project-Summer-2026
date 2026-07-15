# data/local_context/

This folder is for **Nadine's local environmental research** — raw or lightly
cleaned data about ambient/background air conditions in the area SenseAir will
be tested in (Medan / North Sumatra), as distinct from `data/readings.csv`
and `data/sample_readings.csv`, which are live/simulated **sensor** readings
from the SenseAir device itself.

## What belongs here

- Ambient/background CO or air quality reference data for the testing area
  (e.g. exported from a public monitoring station, government dataset, or
  research paper you're using as a baseline).
- Notes or datasets on local conditions that could affect CO buildup or
  dispersion: enclosed-space ventilation habits, common CO sources in the
  area (generators, vehicle idling, gas stoves), seasonal/weather patterns.
- Any dataset used to justify or calibrate a threshold or assumption in
  `config/risk_config.yaml`.

## Suggested naming

Use a descriptive, dated filename so it's clear what each file is and when
it was pulled, e.g.:

```
data/local_context/medan_ambient_co_reference_2026.csv
data/local_context/testing_site_household_notes.csv
```

## How this connects to the rest of the codebase

This data does **not** feed directly into the live risk engine (that only
reads `data/readings.csv`). Instead, it's meant to inform:

1. **`config/risk_config.yaml`** — e.g. if local ambient/background CO is
   higher or lower than the EPA's general reference ranges, that can justify
   adjusting `current_co_component` thresholds.
2. **`docs/local_environmental_context.md`** — the write-up explaining *why*
   the thresholds/assumptions are set the way they are, citing this data.

If you (Nadine) find a value that should change a threshold, the workflow is:
add/update the source data here → write the reasoning in
`docs/local_environmental_context.md` → update the actual number in
`config/risk_config.yaml`. That way every threshold change has a paper trail.
