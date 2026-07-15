# Local Environmental Context — SenseAir Testing Site

**Owner:** Nadine
**Status:** Draft / to be filled in

This document explains the local environmental context behind SenseAir's
risk thresholds and assumptions — i.e., *why the numbers in
`config/risk_config.yaml` are set the way they are*, grounded in data about
the specific area we're testing in (Medan / North Sumatra), not just general
international reference ranges.

## 1. Testing site description

- Location: _(fill in)_
- Type of dwelling / miniature house analog: _(fill in)_
- Known or suspected CO sources nearby: _(e.g. kitchen stove, generator, vehicle idling, enclosed garage)_

## 2. Ambient / background CO reference

General reference point used as a starting baseline (to be replaced or refined
with local data once available):

- EPA: average CO in homes without gas stoves is roughly 0.5–5 ppm; near a
  well-adjusted gas stove, 5–15 ppm; near a poorly adjusted one, 30 ppm or
  more. **This is a general US reference range, not specific to Medan/North
  Sumatra — treat as a starting point only, not a validated local baseline.**

Local data / findings:

- _(fill in once you have local monitoring data or published local air
  quality studies — link the dataset in `data/local_context/`)_

## 3. Rationale for current threshold choices

For each threshold below, note whether it's still using the generic starting
values from the original config or has been revised based on local data.

| Config value | Current setting | Source / rationale | Status |
|---|---|---|---|
| `current_co_component` boundaries | 10 / 30 / 50 / 100 ppm | General reference ranges | Not yet localized |
| `exposure_component.elevated_threshold_ppm` | 10 ppm | General reference ranges | Not yet localized |
| `forecast.default_fan_effectiveness_ppm_per_min` | 1.5 ppm/min | Placeholder default | Needs calibration from real fan test data |

## 4. Known incidents referenced for motivation

Any real-world incidents used to motivate the project should be described
carefully and cautiously — as *reported/suspected*, not confirmed medical or
legal fact, since we are not the investigating authority.

- _(fill in with careful "reported/suspected" language, and cite the source)_

## 5. Open questions / data gaps

- _(e.g. "No local hourly CO monitoring data found for this area — relying on
  general references until we can log our own baseline during setup.")_
