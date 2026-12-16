# PLC-Controlled Smart EV Battery Assembly System – Digital Twin

## Project Overview

A PLC-controlled digital twin of an automated Electric Vehicle (EV) battery assembly line, integrating CoppeliaSim, Mitsubishi GX Works3, GX Simulator3 and Python.

The project replicates an industrial manufacturing environment where PLC ladder logic controls production operations, assembly sequencing, quality verification, product sorting and system safety. A Python-based communication bridge enables bidirectional data exchange between the virtual PLC and the simulated manufacturing environment.

An interactive dashboard provides real-time production monitoring, operational control and product traceability.

## Project Objectives

- Develop a virtual representation of an automated EV battery manufacturing line.
- Integrate PLC ladder logic with a 3D simulation environment.
- Establish bidirectional communication between the PLC and digital twin.
- Implement automated quality inspection and product classification.
- Enable real-time production monitoring and traceability.
- Demonstrate Industry 4.0 and smart manufacturing concepts.

## Key Features

### Automated Battery Assembly
- Multi-stage battery assembly process.
- Automated conveyor and assembly station sequencing.
- Support for NMC-48V and LFP-72V battery variants.
- Sensor-based production stage transitions.

### PLC-Based Industrial Automation
- Mitsubishi PLC ladder logic developed using GX Works3.
- Virtual PLC execution using GX Simulator3.
- Sequential control using PLC inputs, outputs and internal memory registers.
- Start, stop, reset and emergency-stop functionality.

### Automated Quality Inspection
- Cell voltage verification.
- Battery Management System (BMS) communication verification.
- Insulation testing.
- Cell count verification.
- Cover alignment inspection.
- Automatic segregation of accepted and rejected battery packs.

### Real-Time Production Dashboard
- Live production status monitoring.
- Accepted and rejected product counts.
- Production throughput and cycle-time monitoring.
- Work-in-progress tracking.
- Inventory monitoring.
- Interactive system control.

### Production Traceability
- Individual battery serial numbers.
- Batch identification.
- Battery variant tracking.
- Quality inspection results.
- Rejection reason recording.
- CSV-based production logging.

## Technology Stack

| Technology | Application |
|---|---|
| Python 3.10 | Communication, control and dashboard development |
| CoppeliaSim | 3D industrial simulation and digital twin |
| Mitsubishi GX Works3 | PLC ladder logic development |
| GX Simulator3 | Virtual PLC execution |
| Mitsubishi R04ENCPU | Simulated PLC configuration |
| MC Protocol | PLC communication |
| pymcprotocol | Python-to-PLC communication |
| Tkinter | Interactive production dashboard |
| JSON | Runtime data exchange |
| CSV | Production traceability |

## System Architecture

The system consists of four interconnected components:

1. **CoppeliaSim Digital Twin:** Simulates the manufacturing environment, battery packs, conveyors, assembly stations and virtual sensors.
2. **Python Communication Bridge:** Exchanges sensor information, PLC commands and system control signals.
3. **Virtual PLC:** Executes ladder logic, manages production sequencing and determines actuator commands.
4. **Production Dashboard:** Displays manufacturing statistics and enables operator control.

The simulated sensor information is transmitted to the virtual PLC through the Python bridge. The PLC processes the inputs using ladder logic and returns output commands that control the digital twin.

## Manufacturing Workflow

1. Battery pack feeding
2. First-stage assembly
3. Second-stage assembly
4. Electrical and functional testing
5. Quality inspection
6. Acceptance or rejection
7. Production logging and batch tracking

Battery packs that satisfy the required quality conditions are directed to the acceptance area, while defective packs are directed to the rejection area.

## PLC Communication

The Python bridge communicates with the virtual Mitsubishi PLC using MC Protocol.

- Host: `127.0.0.1`
- Port: `5511`
- Communication library: `pymcprotocol`

PLC inputs represent simulated sensor conditions, while PLC outputs control manufacturing operations and actuator states.

Runtime communication is supported through shared JSON files:

| File | Purpose |
|---|---|
| EV_Battery_Status.json | Simulation status and production telemetry |
| EV_Battery_Control.json | Dashboard control commands |
| EV_Battery_PLC_Command.json | PLC output commands |
| EV_Battery_Traceability.csv | Production history and quality records |

## Repository Structure

- **simulation/**
  - EV_Battery_Assembly.ttt
  - build_ev_scene.py
  - ev_controller.py
- **plc/**
  - ev_batter_assembly_V1.gx3
- **bridge/**
  - coppelia_plc_bridge_dashboard_control_fixed.py
- **dashboard/**
  - dashboard_PLC_control.py
- **tests/**
  - plc_bridge_test.py
  - plc_full_test.py
  - plc_reject_test.py
  - test_plc.py
- **requirements.txt**
- **.gitignore**
- **README.md**

## Installation and Setup

### Prerequisites

- Windows operating system
- Python 3.10
- CoppeliaSim
- Mitsubishi GX Works3
- GX Simulator3

### Clone the Repository

```bash
git clone https://github.com/agrawalkhushi0804-tech/PLC-Controlled-EV-Battery-Assembly-Digital-Twin.git
cd PLC-Controlled-EV-Battery-Assembly-Digital-Twin
```

### Install Python Dependencies

```bash
python -m pip install -r requirements.txt
```

### Running the Project

1. Open the provided GX Works3 project from the `plc` directory.
2. Start GX Simulator3 and configure the virtual PLC communication.
3. Open the provided CoppeliaSim scene from the `simulation` directory.
4. Launch the Python PLC communication bridge.

```bash
python bridge/coppelia_plc_bridge_dashboard_control_fixed.py
```

5. Launch the production dashboard in a separate terminal.

```bash
python dashboard/dashboard_PLC_control.py
```

6. Start the CoppeliaSim simulation and operate the system through the dashboard.

The virtual PLC must be accessible at the configured communication address and port.

## Testing and Validation

The project includes dedicated PLC communication and functional testing scripts covering:

- PLC connectivity
- Input and output communication
- Manufacturing stage transitions
- Production sequencing
- Quality inspection
- Product rejection handling

The original integrated system was tested using CoppeliaSim and GX Simulator3. The reorganized repository has passed Python syntax compilation but has not been independently retested end to end.

## Industrial Applications

- Smart manufacturing
- EV battery production
- Industrial process automation
- Virtual commissioning
- Digital twin development
- Manufacturing execution and monitoring
- Automated quality control
- Production traceability

## Project Limitations

- The manufacturing environment is simulation-based.
- Battery measurements and sensor conditions are virtually generated.
- Physical PLC and hardware integration are outside the current scope.
- The system requires compatible CoppeliaSim and Mitsubishi simulation software.

## Future Scope

- Integration with physical industrial PLCs and sensors.
- AI-based predictive maintenance.
- Computer vision-based defect detection.
- Industrial IoT and cloud connectivity.
- Manufacturing process optimization.
- Integration with Manufacturing Execution Systems (MES).

## Author

**Khushi Agrawal**

B.Tech – Robotics and Automation Engineering  
Symbiosis Institute of Technology, Pune

GitHub: [agrawalkhushi0804-tech](https://github.com/agrawalkhushi0804-tech)

---

Developed as an engineering project demonstrating the integration of robotics simulation, PLC programming, industrial automation and digital twin technology.
