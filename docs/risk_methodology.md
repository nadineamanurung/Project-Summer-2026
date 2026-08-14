# Sense Air — Risk Methodology

**Author:** Nadine (Risk Engineering & Data Analysis)
**Project:** Sense Air — VoltHacks 2026
**Status:** Draft v1, based on simulated data. To be revised once real sensor/experiment data is collected.

---

## 1. Why this document exists

This document explains how Sense Air turns raw sensor readings into a risk level a household can actually act on. It's meant to be the reference Olo (and anyone else touching the risk engine code) uses when implementing or debugging the scoring logic, so the numbers in the code always trace back to a reason written down here — not just a threshold someone picked on the spot.

## 2. The problem with reactive detection

Most consumer CO alarms work off a single rule: once CO crosses a fixed ppm threshold, the alarm sounds. That's better than nothing, but it has a blind spot — by the time the threshold is crossed, the room may already be on a fast trajectory toward a dangerous level, and the occupants have less time to react than they think.

CO is a bad candidate for "wait and see" because it's invisible and odorless, and early symptoms (headache, mild dizziness) are easy to write off as tiredness or a stuffy room. In the case we used as our starting motivation — a car left running in a closed garage in Medan — by the time anything would have alarmed, it was already too late for the outcome to change.

Sense Air's premise is that the *trend* matters as much as the *current reading*. A room at 25 ppm and rising fast is a different situation than a room at 25 ppm that's been flat for twenty minutes, even though a threshold-only system would treat them identically.

## 3. Risk levels

We use a 1–5 scale rather than a binary safe/unsafe flag, because household CO situations aren't binary — there's a meaningful difference between "keep an eye on it" and "leave now."

| Level | Label | What it means in practice |
|------:|-------|----------------------------|
| 1 | Safe | Readings are low and stable. No action needed beyond normal monitoring. |
| 2 | Watch | A small change is showing up — could be noise, could be the start of something. Worth noticing, not worth worrying about yet. |
| 3 | Warning | CO is clearly elevated or ventilation looks inadequate for the trend we're seeing. Time to open a window or check the source. |
| 4 | High Risk | The room is on track to become dangerous soon if nothing changes. Ventilate immediately, don't linger in the space. |
| 5 | Critical | Get out and get fresh air. If anyone has symptoms, treat it as a medical situation. |

The wording at each level was chosen deliberately to avoid sounding either alarmist at low levels or too soft at high levels — see Section 7 for more on this.

## 4. What feeds into the score

The risk score isn't just "how high is the CO right now." We break it into five components, each capturing a different dimension of the situation:

**Current CO level** — the most direct measure of how bad things are at this instant. Taken as the max across zones, since a household's risk is set by its worst room, not the average of all of them.

**Forecast CO (30-minute horizon)** — where things are headed, not just where they are. This is what makes Sense Air preventive instead of reactive. We use the 30-minute mark specifically because it's long enough to be meaningfully different from "now," but short enough that the forecast is still reasonably trustworthy (CO in a real household is event-driven, so a 6-hour forecast would mostly be noise).

**Trend / slope** — how fast CO is changing, independent of the absolute level. A slope by itself flags danger earlier than waiting for an absolute threshold to be crossed.

**Exposure duration** — how long the room has already been elevated. Ten minutes at a moderately high level is a different exposure than ten seconds at the same level, and this component is what makes the score sensitive to that.

**Ventilation state** — whether the fan is doing its job. If the fan is on and CO is dropping, that's a good sign even if the absolute number is still high. If the fan is on and CO keeps rising anyway, that's actually one of the more concerning situations we can detect, since it suggests our mitigation isn't working.

### Component scoring tables

| Max CO (current) | Score |
|---:|---:|
| < 10 ppm | 1 |
| 10–30 ppm | 2 |
| 30–50 ppm | 3 |
| 50–100 ppm | 4 |
| ≥ 100 ppm | 5 |

| Predicted CO (30 min) | Score |
|---:|---:|
| < 10 ppm | 1 |
| 10–30 ppm | 2 |
| 30–50 ppm | 3 |
| 50–100 ppm | 4 |
| ≥ 100 ppm | 5 |

| CO slope | Score |
|---:|---:|
| ≤ 0 ppm/min | 1 |
| 0–0.5 ppm/min | 2 |
| 0.5–1.5 ppm/min | 3 |
| 1.5–3 ppm/min | 4 |
| ≥ 3 ppm/min | 5 |

| Elevated duration | Score |
|---:|---:|
| < 5 min | 1 |
| 5–15 min | 2 |
| 15–30 min | 3 |
| 30–60 min | 4 |
| > 60 min | 5 |

| Ventilation condition | Score |
|---|---:|
| Fan off, CO stable/low | 1 |
| Fan off, CO slowly rising | 3 |
| Fan off, CO rising fast | 4 |
| Fan on, CO decreasing | 1 |
| Fan on, CO still rising | 5 |

### Why these weights

```
risk_score = 0.35 × current_co
           + 0.30 × forecast
           + 0.20 × trend
           + 0.10 × exposure_duration
           + 0.05 × ventilation

risk_level = clamp(ceil(risk_score), 1, 5)
```

Current CO and the forecast together make up almost two-thirds of the score, because they're the two components that most directly describe "is this dangerous." Trend gets a meaningful but smaller share — it's what lets the system flag problems early, but on its own a rising slope from a very low baseline shouldn't dominate the score. Exposure duration and ventilation are weighted lightly on purpose: they're modifiers that nudge the score up or down, not primary drivers, since a household could otherwise get an artificially high score just from sitting at a mildly elevated level for a while with the fan already handling it fine.

These weights are a starting point, not something we're treating as final. Once we have real fan-response data from the miniature house experiments, we expect to revisit them — particularly the ventilation weight, which is hard to tune without seeing how the fan actually performs against real CO decay rates.

## 5. Worked example

Using a slice of our test dataset (2-minute window, fan turning on partway through):

| time | zone_1 | zone_2 | fan |
|---|---:|---:|---|
| 18:00 | 6 | 5 | OFF |
| 18:01 | 8 | 6 | OFF |
| 18:02 | 12 | 8 | OFF |
| 18:03 | 19 | 11 | OFF |
| 18:04 | 27 | 15 | OFF |
| 18:05 | 36 | 19 | ON |

At 18:04, before the fan kicks in:

- `max_co_now` = 27 ppm (Zone 1)
- `co_slope` = average of the last 4 changes = (8-6 + 12-8 + 19-12 + 27-19) / 4 = 5.25 ppm/min
- No fan data yet, so we fall back to the default fan effectiveness of 1.5 ppm/min
- `predicted_co_30min_without_fan` = 27 + 5.25 × 30 = 184.5 ppm
- `predicted_co_30min_with_fan` = 27 + 5.25 × 30 − 1.5 × 30 = 139.5 ppm

Scoring:

- Current CO (27 ppm) → band 10–30 → score 2
- Forecast (139.5 ppm, using the "without fan" case since the fan hasn't actually turned on yet) → band ≥100 → score 5
- Slope (5.25 ppm/min) → band ≥3 → score 5
- Exposure duration (elevated for about 4 minutes at this point) → band <5 min → score 1
- Ventilation (fan off, CO rising fast) → score 4

```
risk_score = 0.35(2) + 0.30(5) + 0.20(5) + 0.10(1) + 0.05(4)
           = 0.70 + 1.50 + 1.00 + 0.10 + 0.20
           = 3.50
risk_level = ceil(3.50) = 4 → High Risk
```

This matches what actually happens one row later in the dataset — the fan turns on at 18:05, which is consistent with the fan control rule (`risk_level >= 4` triggers fan ON). It's a decent sanity check that the formula and the fan logic agree with each other on this slice of data, at least for this scenario.

## 6. How this connects to fan control

The risk score above is what the fan controller checks against (see `risk_config.yaml` for the exact trigger values). The short version: the fan turns on if the risk level hits 4+, if the 30-minute forecast alone crosses 50 ppm, or if CO is both rising fast and already at a moderate level — even if the composite risk score hasn't hit 4 yet. That last rule exists so the fan can respond to a sharp early spike without waiting for exposure duration or other slower-moving components to catch up.

Turning the fan back off requires several conditions to hold at once (low CO, flat or falling slope, low risk level, sustained for a few readings) so the system doesn't flicker the fan on and off every time a reading dips slightly. Details are in `risk_config.yaml`, not duplicated here, so we only have one place to update thresholds.

## 7. Wording and human factors

The message a household actually sees needs to be understandable without any background in what "ppm" or "slope" means. We avoided outputs like "CO slope = 2.8 ppm/min, risk component = 4" in favor of something like:

> CO is rising quickly near the kitchen/garage zone. The room may become unsafe within 30 minutes. The ventilation fan has been activated. Move away from the area and improve airflow.

A few things we tried to be careful about:

- Not escalating language unnecessarily at Watch/Warning levels — if every notification sounds like an emergency, people start ignoring all of them.
- Being direct and specific at High Risk / Critical — this is not the place to hedge.
- Never phrasing anything as a diagnosis. We describe conditions and suggest actions; we don't tell someone what symptoms they have.

## 8. Limitations

This is a prototype, and we want to be upfront about what it isn't:

- The MQ-7 sensors used here are not factory-calibrated. Readings should be treated as relative indicators of change, not certified ppm measurements, unless a proper calibration process is done.
- The system does not replace a commercial, certified CO alarm.
- Forecasts are short-horizon estimates based on recent trend and a fan-effectiveness value that starts as a rough default. They are not guarantees, and accuracy will drift the further out the forecast window goes.
- We do not attempt to forecast exact CO levels a week out. Weekly reporting is a pattern-based summary of past behavior, not a prediction.
- The formula's weights are a first pass based on reasoning about what should matter, not on statistical fitting to real incident data. We don't have that data yet — this is something we'd want to validate properly beyond the scope of a hackathon prototype.

---

*Revision note: fan effectiveness value and component weights should be updated once experiment data (Section 5 of the project brief) is available. This document should be treated as a living reference, not a final spec.*
