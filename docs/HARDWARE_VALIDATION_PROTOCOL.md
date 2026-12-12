# Hardware bench-validation protocol

**Status:** protocol and evidence logger only. No sensor, radio, power system, enclosure or installed node has been bench-tested or field-commissioned by this repository.

## Critical design checks before powering a prototype

1. Identify the exact module revision. Common JSN-SR04T-2.0 specifications list a 20 cm blind zone, 20–600 cm nominal range and ±1 cm nominal distance accuracy. Variants differ; the exact purchased revision must be identified and tested.
2. Protect the ESP32 interface. Confirm the sensor echo output voltage for the exact board/revision before connecting it to an ESP32 input. ESP32 uses a 3.3 V logic interface; do not assume a 5 V echo signal is safe. Use a properly rated level-translation stage where required and have the interface checked before energising.
3. Power the radio correctly. Ai-Thinker's RA-02 uses the SX1278 and a 3.3 V supply with a substantial transmit-current peak. Verify the exact module datasheet and regulator transient capability. Measure the assembled board; do not use the ESP32 chip's deep-sleep figure as the whole-board budget.
4. Check local radio rules first. RA-02 family variants are listed across 410–525 MHz. Do not transmit until exact frequency, bandwidth, power, antenna and equipment requirements have been checked against the applicable national rules (India: WPC; Bangladesh: BTRC).
5. Separate the wet probe from electronics. The probe's water-resistant claim does not make the controller PCB, connectors, cable glands or enclosure installation waterproof. Assess ingress protection for the assembled installation, not from an enclosure listing alone.

## Required test sequence

### A. Incoming inspection and configuration record
Record manufacturer, exact model, hardware revision, supplier, date received, board photos, firmware commit, sensor lot/serial if present, supply limits and the exact datasheet used. Unidentifiable modules cannot enter the evidence set.

### B. Sensor calibration
- Use a traceable reference distance or surveyed staff-gauge/water-level reference with stated uncertainty.
- Collect at least 30 paired readings over at least three distances spanning the intended operating range.
- Repeat under stable and disturbed target-surface conditions. Record temperature, humidity, target angle, mounting height and surface condition.
- Calculate signed error, absolute error, bias, MAE, RMSE, 95th-percentile absolute error and maximum absolute error.
- Declare the acceptance tolerance before reviewing results. Derive it from the exact sensor revision and pilot safety requirement; do not choose it after seeing the data.
- Survey sensor datum and mounting geometry. Distance-to-water conversion is invalid until reference elevation and sensor offset are surveyed.

### C. Power budget
Measure the complete assembled node in sleep, measurement, radio transmit and radio receive modes. Log voltage, current, mode duration and measurement setup. Calculate daily Wh from measured mode currents and actual planned duty cycle. Only then size battery, controller and panel using local solar conditions, required autonomy, conversion losses and battery chemistry.

### D. Radio link
After regulatory review, record test configuration, antenna, distance, line-of-sight/obstruction, packets sent/received, RSSI, SNR and timestamps at representative distances. Record retransmissions and outages. A successful bench link does not prove roadside coverage.

### E. Data integrity and fail-safe behaviour
Test stale timestamps, feed outage and corrupt payload. Each must produce the declared safe state UNKNOWN and must not create an automatic road closure. Record trigger, expected state, observed state, firmware commit and exported decision log.

### F. Environmental and mounting assessment
Assess probe mounting rigidity, acoustic obstruction, condensation, splash/rain exposure, cable strain, enclosure glands and safe maintenance access. Any test involving water, elevated mounting, roadsides or mains/solar wiring must be planned and supervised by a qualified adult/technician; do not conduct an improvised roadside or floodwater test.

## Machine-readable evidence

Fill data/templates/hardware_validation_observations_template.csv with one row per observation. Preserve raw photos, instrument screenshots, calibration certificates and logs under a versioned evidence directory. Copy the completed CSV to data/validation/hardware_validation_observations.csv, then run:

    uv run --project backend python scripts/audit_hardware_validation.py

The audit computes signed sensor bias, MAE, RMSE, 95th-percentile and maximum absolute error; per-mode daily energy and total daily Wh; packet loss by test distance; and fail-safe scenario counts. It requires all four test types, at least 30 paired sensor readings across three reference distances, three radio-distance records, all four power modes and three fail-safe triggers before returning pass. A pass means the submitted bench record meets its declared limits; it is not field certification.

## Source specifications to verify against exact purchased revisions

- JSN-SR04T-2.0 datasheet: https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2019/10/JSN-SR04T-2.0.pdf
- Espressif ESP32 Series datasheet: https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf
- Ai-Thinker RA-02 documentation: https://docs.ai-thinker.com/en/Ra-02/index.html

These references do not establish that retail components in the indicative BOM are genuine, revision-matched, compatible as an assembly or suitable for permanent outdoor deployment.
