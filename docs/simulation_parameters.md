# 6. Simulation Parameters & JSON Configuration

To ensure full interoperability across all student implementations, simulators, traffic generators, and the ESP32 hardware controller, the system is governed by a strict, class-agreed JSON contract (`CONTRACT.md`). Decoupling the physical building topology and kinematic parameters from the source code enables deterministic, reproducible benchmarking across identical scenarios.

## 6.1 Global Conventions & Units
All configuration and telemetry messages obey the following shared conventions:
- **Simulation Time (`time_s`):** Non-negative floating-point seconds elapsed since simulation start ($t = 0.0$), not wall-clock time.
- **Discrete Floors:** Signed integers where negative values represent basement levels (e.g., `-2`, `-1`), `0` represents the ground/lobby level, and positive integers represent upper stories.
- **Kinematics & Payload:** Velocity is measured in $\text{floors/s}$, acceleration/deceleration in $\text{floors/s}^2$, and payload mass in $\text{kg}$.
- **Strict Schema Validation:** All JSON keys use `snake_case`, and `additionalProperties: false` is enforced on every object—any unrecognized key invalidates the configuration.

## 6.2 Detailed Parameter Specification

### Root Object (`SimulationConfig`)
Loaded once at system initialization (`t = 0`) and shared identically with the simulator, request generator, and allocation algorithm.

| Parameter | Type | Required | Constraints & Description |
| :--- | :--- | :---: | :--- |
| `seed` | `integer` | Yes | Deterministic PRNG seed initializing all stochastic processes (such as passenger boarding durations) so different algorithms can be compared on identical random realizations. |
| `building` | `Building` | Yes | Root physical definition of the building layout, metadata, and elevator fleet. |

### Floor Set Representation (`Floors`)
Used to specify both the building's served floors and each elevator's accessible floor subset. Supports two representations:
- **Contiguous Range Object:** `{"min": integer, "max": integer}` where `max >= min` (all integer floors from `min` to `max` inclusive).
- **Explicit Floor Array:** `[integer, ...]` with at least 1 unique integer (used for express or zoned elevators that skip intermediate floors).

### Building & Metadata (`Building` & `BuildingMetadata`)

| Parameter | Type | Required | Constraints & Description |
| :--- | :--- | :---: | :--- |
| `name` | `string` | Yes | Non-empty human-readable building identifier (`minLength: 1`). |
| `address` | `string` | No | Physical street address (informational metadata only). |
| `floors` | `Floors` | Yes | Complete set of valid floors in the building. |
| `metadata` | `BuildingMetadata` | No | Optional domain hints (`building_type` $\in$ `{"office", "residential", "hotel", "hospital", "mixed"}`, `lobby_floor`, `occupants >= 0`, IANA `timezone`, and free-text `notes`). |
| `elevators` | `Elevator[]` | Yes | Non-empty array (`minItems: 1`) of physical elevator definitions. |

### Static Elevator Parameters (`Elevator`)
Each elevator follows a symmetric trapezoidal/triangular velocity profile (constant acceleration up to `max_speed_floors_per_s`, cruise phase, and equal-magnitude deceleration) and samples per-passenger boarding/alighting durations from a truncated normal distribution (`max(min, Normal(mean, std))`).

| Parameter | Type | Required | Constraints & Description |
| :--- | :--- | :---: | :--- |
| `id` | `string` | Yes | Unique elevator identifier within the building (e.g., `"E1"`). |
| `floors` | `Floors` | Yes | Subset of building floors served by this elevator. |
| `initial_floor` | `integer` | Yes | Starting floor at $t = 0$ (stationary with doors closed). |
| `max_weight_kg` | `number` | Yes | Maximum cabin payload mass in $\text{kg}$ (`> 0`). |
| `max_persons` | `integer` | Yes | Maximum simultaneous passenger occupancy (`>= 1`). |
| `door_open_s` | `number` | Yes | Time in seconds from cabin stop until doors are fully open (`>= 0`). |
| `door_close_s` | `number` | Yes | Time in seconds from door-close initiation until cabin motion begins (`>= 0`). |
| `max_speed_floors_per_s` | `number` | Yes | Peak cruising speed in $\text{floors/s}$ (`> 0`). |
| `acceleration_floors_per_s2` | `number` | Yes | Constant acceleration and braking rate in $\text{floors/s}^2$ (`> 0`). |
| `boarding_time_s` | `object` | Yes | Stochastic per-passenger boarding/alighting distribution: `{"mean": > 0, "std": >= 0, "min": >= 0}` with `min <= mean`. |

### Programmatic Semantic Invariants (Beyond JSON Schema)
In addition to structural JSON Schema validation, `SimulationConfig.from_json()` enforces the following domain rules:
1. All elevator `id` strings within `building.elevators` must be unique.
2. Every elevator's `floors` set must be a non-empty subset of `building.floors`.
3. Each elevator's `initial_floor` must belong to its own `floors` set.
4. If `metadata.lobby_floor` is specified, it must belong to `building.floors`.
5. Every passenger request must satisfy `src != dst`, with at least one elevator serving both `src` and `dst`.

## 6.3 Class-Agreed JSON Parameter Schema (`elevator-contract.schema.json`)
To satisfy the requirement that all simulation parameters be formally specified in JSON format, the system validates input configurations against the following JSON Schema (Draft 2020-12):

```json
{
  "$schema": "[https://json-schema.org/draft/2020-12/schema](https://json-schema.org/draft/2020-12/schema)",
  "title": "Smart Elevator Allocation - Simulation Parameters Schema",
  "$ref": "#/$defs/SimulationConfig",
  "$defs": {
    "Floors": {
      "oneOf": [
        {
          "type": "object",
          "properties": {
            "min": { "type": "integer" },
            "max": { "type": "integer" }
          },
          "required": ["min", "max"],
          "additionalProperties": false
        },
        {
          "type": "array",
          "items": { "type": "integer" },
          "minItems": 1,
          "uniqueItems": true
        }
      ]
    },
    "SimulationConfig": {
      "type": "object",
      "properties": {
        "seed": { "type": "integer" },
        "building": { "$ref": "#/$defs/Building" }
      },
      "required": ["seed", "building"],
      "additionalProperties": false
    },
    "Building": {
      "type": "object",
      "properties": {
        "name": { "type": "string", "minLength": 1 },
        "address": { "type": "string" },
        "floors": { "$ref": "#/$defs/Floors" },
        "metadata": { "$ref": "#/$defs/BuildingMetadata" },
        "elevators": {
          "type": "array",
          "items": { "$ref": "#/$defs/Elevator" },
          "minItems": 1
        }
      },
      "required": ["name", "floors", "elevators"],
      "additionalProperties": false
    },
    "BuildingMetadata": {
      "type": "object",
      "properties": {
        "building_type": {
          "enum": ["office", "residential", "hotel", "hospital", "mixed"]
        },
        "lobby_floor": { "type": "integer" },
        "occupants": { "type": "integer", "minimum": 0 },
        "timezone": { "type": "string" },
        "notes": { "type": "string" }
      },
      "additionalProperties": false
    },
    "Elevator": {
      "type": "object",
      "properties": {
        "id": { "type": "string", "minLength": 1 },
        "floors": { "$ref": "#/$defs/Floors" },
        "initial_floor": { "type": "integer" },
        "max_weight_kg": { "type": "number", "exclusiveMinimum": 0 },
        "max_persons": { "type": "integer", "minimum": 1 },
        "door_open_s": { "type": "number", "minimum": 0 },
        "door_close_s": { "type": "number", "minimum": 0 },
        "max_speed_floors_per_s": { "type": "number", "exclusiveMinimum": 0 },
        "acceleration_floors_per_s2": { "type": "number", "exclusiveMinimum": 0 },
        "boarding_time_s": {
          "type": "object",
          "properties": {
            "mean": { "type": "number", "exclusiveMinimum": 0 },
            "std": { "type": "number", "minimum": 0 },
            "min": { "type": "number", "minimum": 0 }
          },
          "required": ["mean", "std", "min"],
          "additionalProperties": false
        }
      },
      "required": [
        "id", "floors", "initial_floor", "max_weight_kg", "max_persons",
        "door_open_s", "door_close_s", "max_speed_floors_per_s",
        "acceleration_floors_per_s2", "boarding_time_s"
      ],
      "additionalProperties": false
    }
  }
}