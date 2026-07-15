# SenseAir

**Predicting household carbon monoxide risk and activating ventilation before conditions become dangerous.**

SenseAir is an IoT + predictive-analytics household safety system. It monitors carbon monoxide (CO) conditions inside a home using multiple sensors, estimates near-future risk, gives plain-language safety recommendations, and can trigger a fan/blower to reduce CO concentration through ventilation.

> ⚠️ **Prototype disclaimer:** SenseAir is a hackathon prototype, not a certified medical or safety device. MQ-series CO sensor readings are treated as relative/prototype-level risk indicators unless properly calibrated. Do not rely on this system as your sole protection against CO poisoning — always install certified CO detectors and follow official safety guidance.

## Motivation

This project is motivated by reported incidents of people, including in North Sumatra, dying after being trapped in enclosed spaces and reportedly inhaling dangerous gases suspected to include carbon monoxide. SenseAir aims to give households an early, local warning system so ventilation can respond before conditions become dangerous — it does not make final medical or legal claims about any specific incident.

## Team

- **Olo** — Coding, embedded systems, integration, backend/API, risk & forecast engines, dashboard, ESP32 firmware.
- **Nadine** — Data & risk methodology, local environmental context research (Medan/North Sumatra), safety assumptions, recommendation wording, threshold/weight tuning via config files.

## Status

🚧 MVP in progress — currently running on simulated/CSV data. ESP32 hardware integration comes after the prediction/risk/dashboard pipeline is validated in software.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt

# Run the API
uvicorn backend.api:app --reload

# Run the dashboard (separate terminal)
streamlit run dashboard/dashboard.py
```

## Repo structure

```
SenseAir/
├── backend/            # data loading, feature engineering, risk & forecast engines, API
├── dashboard/           # Streamlit dashboard
├── data/                # sample and live CSV sensor logs
├── config/              # YAML config: thresholds, weights, device settings
├── esp32/                # firmware (added after software MVP works)
├── docs/                # data schema, risk methodology, architecture, demo flow
├── tests/               # unit tests
└── requirements.txt
```

## Configuring the risk model

Nadine can tune thresholds and weights without touching engine code — see:

- `config/risk_config.yaml` — component thresholds, weights, fan hysteresis rules
- `config/device_config.yaml` — zones, sensor/device settings
- `docs/risk_methodology.md` — full explanation of the formula

## Documentation

- [`docs/data_schema.md`](docs/data_schema.md) — CSV/API data schema
- [`docs/risk_methodology.md`](docs/risk_methodology.md) — how risk levels are computed
- [`docs/architecture.md`](docs/architecture.md) — system architecture
- [`docs/demo_flow.md`](docs/demo_flow.md) — suggested demo script
