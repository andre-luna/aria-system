# NH₃ Chiller Operations & Troubleshooting Manual
## ARIA Knowledge Base — Industrial Refrigeration Reference

---

## 1. System Overview

An ammonia (NH₃) chiller is a vapor-compression refrigeration system that uses anhydrous ammonia (R-717) as the refrigerant. Ammonia is preferred in industrial applications due to its high coefficient of performance (COP), zero global warming potential (GWP = 0), and zero ozone depletion potential (ODP = 0).

### 1.1 Key Components

**Compressor:** The heart of the system. Compresses low-pressure ammonia vapor from the evaporator to high-pressure vapor. Types include reciprocating, screw, and centrifugal. The compressor current draw is a primary indicator of system health.

**Condenser:** Rejects heat from the refrigerant to the cooling medium (typically water or air). In water-cooled condensers, the condenser water inlet temperature (CWIT) and outlet temperature (CWOT) are critical monitoring points.

**Expansion Valve (TEV/EEV):** Reduces refrigerant pressure from condensing pressure to evaporating pressure. Malfunction causes superheat or flooding.

**Evaporator:** Absorbs heat from the process fluid (chilled water). The temperature difference between evaporator water inlet (EWIT) and outlet (EWOT) indicates heat load.

---

## 2. Normal Operating Parameters

| Parameter | Normal Range | Warning Threshold | Critical Threshold |
|-----------|-------------|-------------------|-------------------|
| Suction Pressure | 2.0 – 4.5 bar | < 1.8 bar | < 1.2 bar |
| Discharge Pressure | 10.0 – 16.0 bar | > 17.0 bar | > 19.0 bar |
| Suction Temperature | -10°C to +5°C | < -15°C | < -20°C |
| Discharge Temperature | 80°C – 110°C | > 120°C | > 135°C |
| Compression Ratio | 3.5 – 5.5 | > 6.0 | > 7.0 |
| Compressor Current | 70% – 95% FLA | > 100% FLA | > 110% FLA |
| Condenser Water ΔT | 4°C – 8°C | > 10°C | > 12°C |

---

## 3. Fault Signatures and Diagnostic Procedures

### 3.1 Refrigerant Leak (NH₃ Loss)

**Sensor Signature:**
- Suction pressure drops gradually (0.1–0.3 bar/hour in moderate leaks)
- Suction temperature decreases (system starved of refrigerant)
- Discharge temperature increases (higher compression ratio)
- Compressor current may decrease initially (lower mass flow)
- Cooling capacity degrades progressively

**Diagnostic Steps:**
1. Check suction pressure trend over last 2–4 hours. A consistent downward trend without load change is a strong indicator.
2. Inspect all flange connections, valve packing, and sight glasses with ammonia detection paper or electronic detector.
3. Check oil level in compressor crankcase — ammonia migration into oil causes foaming.
4. Verify superheat at compressor suction. Abnormally high superheat (>15°C) confirms refrigerant shortage.

**Immediate Actions:**
1. Isolate the affected circuit if possible.
2. Activate emergency ventilation per NR-36 / IIAR 2 requirements.
3. Do NOT attempt to add refrigerant without first identifying and repairing the leak.
4. Notify safety officer and log the event.

---

### 3.2 Condenser Fouling (Scale/Biological Growth)

**Sensor Signature:**
- Discharge pressure increases gradually (0.2–0.5 bar/week)
- Condenser water outlet temperature (CWOT) increases
- Compression ratio increases
- Compressor current increases (more work required)
- Suction pressure and temperature remain relatively stable

**Diagnostic Steps:**
1. Compare current discharge pressure with baseline for same ambient conditions and load.
2. Calculate condenser approach temperature: CWOT – Condensing Temperature. Values > 3°C indicate fouling.
3. Check condenser water treatment logs. Lack of biocide or scale inhibitor treatment is a root cause.
4. Inspect condenser tubes visually if possible.

**Corrective Actions:**
1. Schedule condenser cleaning (chemical cleaning or mechanical brushing).
2. Review water treatment program with chemical supplier.
3. Increase condenser water flow rate temporarily to reduce discharge pressure.
4. If discharge pressure exceeds 17 bar, reduce compressor load to protect high-pressure safety devices.

---

### 3.3 Bearing Wear (Compressor Mechanical Degradation)

**Sensor Signature:**
- Compressor current increases progressively (increased mechanical friction)
- Increased vibration (if vibration sensors are installed)
- Discharge temperature may increase slightly
- Suction and discharge pressures remain relatively normal
- Oil pressure differential may decrease

**Diagnostic Steps:**
1. Trend compressor current against load. A 5–10% increase at constant load is significant.
2. Perform vibration analysis (velocity and acceleration spectrum). Bearing defect frequencies appear at specific multiples of shaft speed.
3. Analyze oil sample for metal particles (ferrography). Iron and copper particles indicate bearing and bushing wear.
4. Check oil temperature — elevated oil temperature accelerates bearing wear.

**Corrective Actions:**
1. Schedule bearing inspection at next planned maintenance window.
2. Increase oil sampling frequency to monthly.
3. Verify oil viscosity and quality — degraded oil accelerates wear.
4. If vibration exceeds 7 mm/s RMS (ISO 10816 Zone C), plan immediate shutdown.

---

## 4. Energy Efficiency Optimization

### 4.1 Compression Ratio Optimization

The compression ratio (CR = P_discharge / P_suction) directly impacts compressor efficiency. Each unit increase in CR reduces COP by approximately 3–5%.

**Optimization strategies:**
- Maintain condenser cleanliness to minimize discharge pressure.
- Optimize suction pressure setpoint: raising suction pressure by 0.5 bar at constant load can reduce energy consumption by 3–7%.
- Implement floating head pressure control — allow condensing pressure to follow ambient conditions rather than maintaining a fixed setpoint.

### 4.2 Part-Load Operation

Screw compressors operating below 40% capacity load have significantly reduced efficiency. Strategies:
- Use variable frequency drives (VFD) on compressor motors.
- Stage multiple smaller compressors rather than running one large unit at low load.
- Implement thermal storage to shift load to off-peak hours.

---

## 5. Safety Protocols

### 5.1 Ammonia Exposure Limits

| Concentration | Effect |
|---------------|--------|
| 25 ppm | OSHA PEL (8-hour TWA) |
| 35 ppm | OSHA STEL (15-minute) |
| 300 ppm | Immediately Dangerous to Life and Health (IDLH) |
| 5,000 ppm | Flammability lower limit (LFL) |

### 5.2 Emergency Response — Ammonia Leak

1. **Alert:** Activate alarm system. Evacuate non-essential personnel from machine room.
2. **PPE:** Donning SCBA (Self-Contained Breathing Apparatus) is mandatory before entering a contaminated area.
3. **Isolation:** Close manual shutoff valves to isolate the leaking section.
4. **Ventilation:** Activate emergency ventilation (minimum 30 air changes/hour per IIAR 2).
5. **Neutralization:** For small spills, apply water fog (ammonia is highly soluble in water — 1 kg NH₃ dissolves in 0.7 L water at 20°C).
6. **Notification:** Notify local fire department if concentration exceeds IDLH.

### 5.3 Regulatory Compliance

- **NR-13 (Brazil):** Pressure vessel inspection requirements for receivers and vessels.
- **NR-36 (Brazil):** Safety requirements for food processing facilities using ammonia refrigeration.
- **IIAR 2:** American standard for safe design of ammonia refrigeration systems.
- **NBR 16069:** Brazilian standard for ammonia refrigeration safety.

---

## 6. Predictive Maintenance Schedule

| Task | Frequency | Key Indicators |
|------|-----------|----------------|
| Oil analysis | Monthly | Metal particles, viscosity, acid number |
| Vibration analysis | Quarterly | Velocity RMS, bearing defect frequencies |
| Condenser inspection | Semi-annually | Approach temperature, tube cleanliness |
| Safety valve test | Annually | Set pressure, seat leakage |
| Leak detection survey | Monthly | Electronic detector sweep, ammonia paper |
| Compressor overhaul | Every 30,000 hrs | Wear patterns, clearances |
