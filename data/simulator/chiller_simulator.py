"""
ARIA - NH₃ Chiller Sensor Data Simulator

Generates realistic sensor data for an industrial ammonia refrigeration system
(centrifugal chiller). Includes normal operating conditions and three fault scenarios
based on real-world failure modes observed in NH₃ refrigeration plants.

Fault Scenarios:
    1. Refrigerant Leak: Gradual suction pressure drop + discharge temperature rise
    2. Condenser Fouling: Discharge pressure rise + cooling water outlet temperature rise
    3. Compressor Bearing Wear: Motor current increase + oil pressure instability

Usage:
    python chiller_simulator.py --mode normal --readings 1000 --output data.csv
    python chiller_simulator.py --mode fault --fault-type leak --readings 500
    python chiller_simulator.py --mode stream --interval 5 --api-url http://localhost:8000
"""

import argparse
import json
import random
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

import numpy as np
import requests


# ---------------------------------------------------------------------------
# Domain Constants — Based on real NH₃ centrifugal chiller operating parameters
# ---------------------------------------------------------------------------

class FaultType(str, Enum):
    NONE = "none"
    REFRIGERANT_LEAK = "refrigerant_leak"
    CONDENSER_FOULING = "condenser_fouling"
    BEARING_WEAR = "bearing_wear"


# Normal operating ranges for a 500 TR NH₃ centrifugal chiller
# These values reflect typical industrial refrigeration parameters
NORMAL_RANGES = {
    # Suction side (low-pressure side, before compressor)
    "suction_pressure": (2.0, 3.2),      # bar — typical NH₃ evaporation pressure
    "suction_temp": (-8.0, 2.0),          # °C — superheat at suction

    # Discharge side (high-pressure side, after compressor)
    "discharge_pressure": (11.0, 15.0),  # bar — condensing pressure
    "discharge_temp": (72.0, 88.0),       # °C — discharge gas temperature

    # Compressor
    "compressor_current": (85.0, 115.0), # A — motor current (500 TR chiller ~400kW motor)
    "oil_pressure": (2.8, 4.2),          # bar — lubrication system pressure

    # Cooling water (condenser side)
    "cooling_water_in_temp": (22.0, 30.0),  # °C — tower water supply
    "cooling_water_out_temp": (36.0, 44.0), # °C — condenser water return
}

# Noise standard deviations (sensor noise + process variability)
NOISE_STD = {
    "suction_pressure": 0.05,
    "suction_temp": 0.3,
    "discharge_pressure": 0.08,
    "discharge_temp": 0.5,
    "compressor_current": 1.5,
    "oil_pressure": 0.04,
    "cooling_water_in_temp": 0.2,
    "cooling_water_out_temp": 0.3,
}


# ---------------------------------------------------------------------------
# Data Model
# ---------------------------------------------------------------------------

@dataclass
class SensorReading:
    """A single sensor reading from an NH₃ chiller."""
    chiller_id: str
    timestamp: str

    # Pressure sensors (bar)
    suction_pressure: float
    discharge_pressure: float
    oil_pressure: float

    # Temperature sensors (°C)
    suction_temp: float
    discharge_temp: float
    cooling_water_in_temp: float
    cooling_water_out_temp: float

    # Electrical
    compressor_current: float

    # Fault metadata (for simulation purposes — not available in real systems)
    fault_type: str = FaultType.NONE
    fault_severity: float = 0.0  # 0.0 = no fault, 1.0 = critical

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    def to_api_payload(self) -> dict:
        """Return only the sensor values (no fault metadata) for API submission."""
        d = self.to_dict()
        d.pop("fault_type", None)
        d.pop("fault_severity", None)
        return d


# ---------------------------------------------------------------------------
# Simulator Core
# ---------------------------------------------------------------------------

class ChillerSimulator:
    """
    Simulates an NH₃ centrifugal chiller with realistic physics-based sensor data.

    The simulator models:
    - Normal steady-state operation with realistic noise
    - Diurnal variation (cooling load changes throughout the day)
    - Three fault scenarios with progressive severity
    - Sensor correlation (e.g., discharge pressure and cooling water temp are correlated)
    """

    def __init__(
        self,
        chiller_id: str = "CHILLER-001",
        fault_type: FaultType = FaultType.NONE,
        fault_start_after: int = 0,
        fault_progression_rate: float = 0.001,
        random_seed: Optional[int] = 42,
    ):
        self.chiller_id = chiller_id
        self.fault_type = fault_type
        self.fault_start_after = fault_start_after
        self.fault_progression_rate = fault_progression_rate
        self.reading_count = 0
        self.fault_severity = 0.0

        if random_seed is not None:
            np.random.seed(random_seed)
            random.seed(random_seed)

    def _get_baseline(self) -> dict:
        """Generate baseline sensor values from the midpoint of normal ranges."""
        baseline = {}
        for sensor, (low, high) in NORMAL_RANGES.items():
            midpoint = (low + high) / 2.0
            baseline[sensor] = midpoint
        return baseline

    def _add_noise(self, values: dict) -> dict:
        """Add realistic sensor noise to baseline values."""
        noisy = {}
        for sensor, value in values.items():
            noise = np.random.normal(0, NOISE_STD[sensor])
            noisy[sensor] = round(value + noise, 3)
        return noisy

    def _apply_diurnal_variation(self, values: dict, hour: int) -> dict:
        """
        Apply time-of-day variation to simulate changing cooling load.
        Peak load at 14:00 (2 PM), minimum load at 04:00 (4 AM).
        """
        # Sinusoidal load curve: peak at 14h, trough at 4h
        load_factor = 0.15 * np.sin(2 * np.pi * (hour - 4) / 24)

        varied = values.copy()
        # Higher load → higher suction pressure, higher current, higher discharge temp
        varied["suction_pressure"] += load_factor * 0.3
        varied["discharge_pressure"] += load_factor * 0.5
        varied["compressor_current"] += load_factor * 8.0
        varied["discharge_temp"] += load_factor * 3.0
        varied["cooling_water_out_temp"] += load_factor * 2.0
        return varied

    def _apply_fault(self, values: dict) -> dict:
        """
        Apply fault effects to sensor values based on fault type and severity.
        Fault effects are based on real NH₃ refrigeration failure modes.
        """
        if self.fault_type == FaultType.NONE or self.fault_severity == 0.0:
            return values

        s = self.fault_severity  # 0.0 to 1.0
        faulted = values.copy()

        if self.fault_type == FaultType.REFRIGERANT_LEAK:
            # NH₃ leak: refrigerant mass decreases
            # → suction pressure drops (less refrigerant to evaporate)
            # → discharge temperature rises (compressor works harder with less refrigerant)
            # → compressor current rises (inefficient compression)
            # → suction temperature rises (less cooling effect)
            faulted["suction_pressure"] -= s * 1.2      # -1.2 bar at full severity
            faulted["discharge_temp"] += s * 18.0        # +18°C at full severity
            faulted["compressor_current"] += s * 20.0    # +20A at full severity
            faulted["suction_temp"] += s * 8.0           # +8°C at full severity
            faulted["oil_pressure"] -= s * 0.3           # slight oil pressure drop

        elif self.fault_type == FaultType.CONDENSER_FOULING:
            # Fouled condenser: heat transfer degraded
            # → discharge pressure rises (refrigerant can't condense efficiently)
            # → discharge temperature rises
            # → cooling water outlet temperature rises (heat not transferred)
            # → compressor current rises (higher compression ratio)
            faulted["discharge_pressure"] += s * 3.5     # +3.5 bar at full severity
            faulted["discharge_temp"] += s * 15.0         # +15°C at full severity
            faulted["cooling_water_out_temp"] += s * 8.0  # +8°C at full severity
            faulted["compressor_current"] += s * 18.0     # +18A at full severity

        elif self.fault_type == FaultType.BEARING_WEAR:
            # Compressor bearing wear: mechanical friction increases
            # → compressor current rises (more power to overcome friction)
            # → oil pressure becomes unstable (bearing clearance increases)
            # → discharge temperature rises slightly (friction heat)
            faulted["compressor_current"] += s * 25.0    # +25A at full severity
            # Oil pressure oscillates with increasing amplitude
            oil_oscillation = s * 0.8 * np.sin(self.reading_count * 0.3)
            faulted["oil_pressure"] += oil_oscillation - s * 0.5
            faulted["discharge_temp"] += s * 6.0          # +6°C at full severity

        return faulted

    def _clamp_values(self, values: dict) -> dict:
        """Clamp values to physically plausible ranges (prevent negative pressures, etc.)."""
        clamped = values.copy()
        clamped["suction_pressure"] = max(0.5, clamped["suction_pressure"])
        clamped["discharge_pressure"] = max(5.0, clamped["discharge_pressure"])
        clamped["oil_pressure"] = max(0.5, clamped["oil_pressure"])
        clamped["compressor_current"] = max(10.0, clamped["compressor_current"])
        return clamped

    def generate_reading(self, timestamp: Optional[datetime] = None) -> SensorReading:
        """Generate a single sensor reading."""
        if timestamp is None:
            timestamp = datetime.now(timezone.utc)

        # Update fault severity
        if self.reading_count >= self.fault_start_after and self.fault_type != FaultType.NONE:
            self.fault_severity = min(
                1.0,
                self.fault_severity + self.fault_progression_rate
            )

        # Build reading
        values = self._get_baseline()
        values = self._apply_diurnal_variation(values, timestamp.hour)
        values = self._apply_fault(values)
        values = self._add_noise(values)
        values = self._clamp_values(values)

        self.reading_count += 1

        return SensorReading(
            chiller_id=self.chiller_id,
            timestamp=timestamp.isoformat(),
            suction_pressure=values["suction_pressure"],
            discharge_pressure=values["discharge_pressure"],
            oil_pressure=values["oil_pressure"],
            suction_temp=values["suction_temp"],
            discharge_temp=values["discharge_temp"],
            cooling_water_in_temp=values["cooling_water_in_temp"],
            cooling_water_out_temp=values["cooling_water_out_temp"],
            compressor_current=values["compressor_current"],
            fault_type=self.fault_type.value,
            fault_severity=round(self.fault_severity, 4),
        )

    def generate_dataset(
        self,
        n_readings: int,
        start_time: Optional[datetime] = None,
        interval_seconds: int = 30,
    ) -> list[SensorReading]:
        """Generate a batch of sensor readings."""
        if start_time is None:
            start_time = datetime.now(timezone.utc)

        readings = []
        for i in range(n_readings):
            ts = start_time.replace(
                second=start_time.second + (i * interval_seconds) % 60,
                minute=start_time.minute + (i * interval_seconds // 60) % 60,
                hour=start_time.hour + (i * interval_seconds // 3600) % 24,
            )
            readings.append(self.generate_reading(ts))

        return readings


# ---------------------------------------------------------------------------
# Dataset Generator (for training/evaluation)
# ---------------------------------------------------------------------------

def generate_training_dataset(
    n_normal: int = 50000,
    n_fault_per_type: int = 2000,
    output_path: str = "data/processed/training_data.csv",
) -> None:
    """
    Generate a labeled dataset for model training and evaluation.
    
    Produces:
    - n_normal readings with no fault
    - n_fault_per_type readings for each of the 3 fault types
    """
    import pandas as pd

    print(f"Generating {n_normal} normal readings...")
    normal_sim = ChillerSimulator(chiller_id="CHILLER-001", fault_type=FaultType.NONE)
    normal_readings = normal_sim.generate_dataset(n_normal)

    all_readings = [r.to_dict() for r in normal_readings]

    for fault_type in [FaultType.REFRIGERANT_LEAK, FaultType.CONDENSER_FOULING, FaultType.BEARING_WEAR]:
        print(f"Generating {n_fault_per_type} readings for fault: {fault_type.value}...")
        fault_sim = ChillerSimulator(
            chiller_id="CHILLER-001",
            fault_type=fault_type,
            fault_start_after=100,       # Normal operation for first 100 readings
            fault_progression_rate=0.001, # Gradual fault development
            random_seed=None,
        )
        fault_readings = fault_sim.generate_dataset(n_fault_per_type)
        all_readings.extend([r.to_dict() for r in fault_readings])

    df = pd.DataFrame(all_readings)
    df["is_anomaly"] = df["fault_severity"] > 0.1  # Anomaly when fault severity > 10%
    df.to_csv(output_path, index=False)
    print(f"Dataset saved to {output_path}")
    print(f"Total readings: {len(df)}")
    print(f"Anomaly rate: {df['is_anomaly'].mean():.2%}")


# ---------------------------------------------------------------------------
# Streaming Mode (sends data to ARIA API)
# ---------------------------------------------------------------------------

def stream_to_api(
    api_url: str,
    interval_seconds: float = 5.0,
    fault_probability: float = 0.05,
    chiller_ids: list[str] = None,
) -> None:
    """
    Stream sensor readings to the ARIA API at a fixed interval.
    Randomly injects faults based on fault_probability.
    """
    if chiller_ids is None:
        chiller_ids = ["CHILLER-001", "CHILLER-002", "CHILLER-003"]

    simulators = {}
    for chiller_id in chiller_ids:
        simulators[chiller_id] = ChillerSimulator(
            chiller_id=chiller_id,
            fault_type=FaultType.NONE,
            random_seed=None,
        )

    print(f"Streaming to {api_url}/api/v1/ingest")
    print(f"Chillers: {chiller_ids}")
    print(f"Interval: {interval_seconds}s | Fault probability: {fault_probability:.0%}")
    print("Press Ctrl+C to stop.\n")

    reading_count = 0
    while True:
        for chiller_id, sim in simulators.items():
            # Randomly inject a fault
            if random.random() < fault_probability and sim.fault_type == FaultType.NONE:
                fault = random.choice([
                    FaultType.REFRIGERANT_LEAK,
                    FaultType.CONDENSER_FOULING,
                    FaultType.BEARING_WEAR,
                ])
                sim.fault_type = fault
                sim.fault_start_after = sim.reading_count
                print(f"[{chiller_id}] Injecting fault: {fault.value}")

            reading = sim.generate_reading()
            payload = reading.to_api_payload()

            try:
                response = requests.post(
                    f"{api_url}/api/v1/ingest",
                    json=payload,
                    timeout=5.0,
                )
                if response.status_code == 200:
                    result = response.json()
                    anomaly_flag = "🚨 ANOMALY" if result.get("is_anomaly") else "✅ Normal"
                    print(
                        f"[{chiller_id}] {anomaly_flag} | "
                        f"Score: {result.get('anomaly_score', 0):.3f} | "
                        f"Fault: {reading.fault_type} ({reading.fault_severity:.2f})"
                    )
                else:
                    print(f"[{chiller_id}] API error: {response.status_code}")
            except requests.exceptions.ConnectionError:
                print(f"[{chiller_id}] Cannot connect to API at {api_url}")

        reading_count += 1
        time.sleep(interval_seconds)


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="ARIA NH₃ Chiller Sensor Data Simulator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate training dataset
  python chiller_simulator.py --mode dataset

  # Stream to ARIA API
  python chiller_simulator.py --mode stream --api-url http://localhost:8000

  # Generate CSV with fault injection
  python chiller_simulator.py --mode batch --fault-type leak --readings 1000 --output leak_data.csv
        """
    )

    parser.add_argument(
        "--mode",
        choices=["dataset", "stream", "batch"],
        default="stream",
        help="Operation mode",
    )
    parser.add_argument("--api-url", default="http://localhost:8000", help="ARIA API base URL")
    parser.add_argument("--interval", type=float, default=5.0, help="Streaming interval (seconds)")
    parser.add_argument("--fault-probability", type=float, default=0.02, help="Fault injection probability per cycle")
    parser.add_argument("--fault-type", choices=["leak", "fouling", "bearing", "none"], default="none")
    parser.add_argument("--readings", type=int, default=1000, help="Number of readings (batch mode)")
    parser.add_argument("--output", default="data/raw/readings.csv", help="Output CSV path (batch mode)")
    parser.add_argument("--chiller-id", default="CHILLER-001", help="Chiller identifier")

    args = parser.parse_args()

    fault_map = {
        "leak": FaultType.REFRIGERANT_LEAK,
        "fouling": FaultType.CONDENSER_FOULING,
        "bearing": FaultType.BEARING_WEAR,
        "none": FaultType.NONE,
    }

    if args.mode == "dataset":
        generate_training_dataset()

    elif args.mode == "stream":
        stream_to_api(
            api_url=args.api_url,
            interval_seconds=args.interval,
            fault_probability=args.fault_probability,
        )

    elif args.mode == "batch":
        import pandas as pd
        sim = ChillerSimulator(
            chiller_id=args.chiller_id,
            fault_type=fault_map[args.fault_type],
            fault_start_after=200,
            fault_progression_rate=0.002,
        )
        readings = sim.generate_dataset(args.readings)
        df = pd.DataFrame([r.to_dict() for r in readings])
        df.to_csv(args.output, index=False)
        print(f"Saved {len(df)} readings to {args.output}")


if __name__ == "__main__":
    main()
