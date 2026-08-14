# data/experiments/

Raw sensor-log CSVs from Nadine's experiment runs (dummy/simulated for now,
real miniature-house runs later) go here — kept separate from
`data/sample_readings.csv` (Olo's demo dataset) and `data/readings.csv`
(the live log the API appends to).

## Format flexibility

`backend/data_loader.py` will auto-normalize the following, so **you don't
need to manually reformat your Excel exports** before dropping them here:

- Comma or semicolon delimiters (Excel on some regional settings exports
  `;`-separated "CSV" files by default — this is handled automatically).
- Column name casing (`Fan_state`, `FAN_STATE`, `fan_state` all work).
- A separate `date` column + a time-only `timestamp` column (e.g.
  `date=2026-07-14`, `timestamp=18:00:00`) — these get combined into one
  proper datetime automatically.
- A missing `zone_3_co_ppm` column entirely (not just blank) if you're only
  running 2 sensors.

## What still needs to match

- Column *names* still need to correspond to the schema (`zone_1_co_ppm`,
  `zone_2_co_ppm`, `zone_3_co_ppm`, `temperature_c`, `humidity_percent`,
  `fan_state`, `device_id`, plus `timestamp` and/or `date`) — case doesn't
  matter, but the words themselves do. If you rename a column to something
  not listed above, `load_readings()` won't recognize it and it'll come
  back empty for that field.
- `fan_state` values should be `"ON"` or `"OFF"` (case-insensitive).

## Quick way to check a file loads correctly

From the repo root:
```bash
python -c "
from backend.data_loader import load_readings, detect_active_zones
df = load_readings('data/experiments/your_file.csv')
print(df)
print('Active zones:', detect_active_zones(df))
"
```
If you see real numbers (not `NaN`/`NaT` everywhere), it worked.
