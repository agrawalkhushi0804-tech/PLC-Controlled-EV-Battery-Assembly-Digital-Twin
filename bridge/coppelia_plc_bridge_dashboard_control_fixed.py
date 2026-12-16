"""
EV Battery Assembly - CoppeliaSim <-> GX Simulator3 PLC bridge

Flow:
Dashboard -> EV_Battery_Control.json -> this bridge -> GX Simulator3
        -> actual GX Works3 ladder -> EV_Battery_PLC_Command.json
        -> CoppeliaSim

PLC:
R04ENCPU / GX Simulator3
MC protocol: 127.0.0.1:5511

Dashboard commands:
START    -> X0 pulse
STOP     -> X1 pulse
RESET    -> X2 pulse
EMERGENCY-> X3 pulse

Automatic cycle restart remains enabled after ACCEPT/REJECT unless
the dashboard has issued STOP or EMERGENCY STOP.
"""

import json
import os
import time
import uuid

import pymcprotocol


PLC_IP = "127.0.0.1"
PLC_PORT = 5511
PLC_TYPE = "iQ-R"

HOME = os.path.expanduser("~")
STATUS_FILE = os.path.join(HOME, "EV_Battery_Status.json")
CONTROL_FILE = os.path.join(HOME, "EV_Battery_Control.json")
COMMAND_FILE = os.path.join(HOME, "EV_Battery_PLC_Command.json")

POLL = 0.10
PULSE = 0.20
STALE_COMMAND_SECONDS = 10.0

# Physical ladder I/O
INPUTS = ["X0", "X1", "X2", "X3", "X16", "X17", "X32", "X33", "X34", "X35", "X36"]
OUTPUTS = ["Y0", "Y1", "Y2", "Y3", "Y4", "Y5", "Y6", "Y7", "Y10", "Y11", "Y12", "Y13"]
MEMORY = [
    "M0", "M1", "M10", "M11", "M12", "M13", "M14",
    "M20", "M21", "M22", "M23", "M30", "M31", "M40", "M50"
]


def atomic_write_json(path, payload):
    """Atomic write for files that are not held open by CoppeliaSim."""
    tmp = path + "." + uuid.uuid4().hex + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def write_coppelia_command_json(payload):
    """
    Write the PLC command file that CoppeliaSim reads.

    Windows can reject os.replace() when CoppeliaSim has the JSON file
    open for a moment.  Therefore this particular file is written directly
    with retries instead of using atomic replace. CoppeliaSim already
    tolerates a transient JSON-decode failure while a write is in progress.
    """
    last_error = None
    for _ in range(20):
        try:
            with open(COMMAND_FILE, "w", encoding="utf-8") as f:
                json.dump(payload, f, separators=(",", ":"))
                f.flush()
            return True
        except PermissionError as exc:
            last_error = exc
            time.sleep(0.05)
        except OSError as exc:
            last_error = exc
            time.sleep(0.05)

    print(f"[WARN] Could not update CoppeliaSim command file: {last_error}")
    return False


def read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None


def connect_plc():
    plc = pymcprotocol.Type3E()
    plc.connect(PLC_IP, PLC_PORT)
    return plc


def write_pulse(plc, device, seconds=PULSE):
    plc.batchwrite_bitunits(device, [1])
    time.sleep(seconds)
    plc.batchwrite_bitunits(device, [0])


def read_bits(plc, devices):
    """Read the exact Mitsubishi devices requested.

    X/Y/M lists are not necessarily contiguous, and Y addresses use the
    Mitsubishi device numbering used by the ladder. Reading each requested
    device individually avoids accidentally mapping unrelated bits.
    """
    values = {}
    for device in devices:
        try:
            values[device] = int(plc.batchread_bitunits(headdevice=device, readsize=1)[0])
        except Exception as exc:
            print(f"[WARN] Failed reading {device}: {exc}")
            values[device] = 0
    return values


def process_dashboard_command(
    plc,
    command_data,
    last_command_id,
    auto_run,
):
    """
    Returns:
        last_command_id, auto_run, changed
    """
    if not command_data:
        return last_command_id, auto_run, False

    command_id = str(command_data.get("command_id", ""))
    command = str(command_data.get("command", "")).upper()
    timestamp = command_data.get("timestamp", 0)

    if not command_id or command_id == last_command_id:
        return last_command_id, auto_run, False

    # Never execute an old command after restarting the bridge.
    try:
        age = time.time() - float(timestamp)
        if age > STALE_COMMAND_SECONDS:
            return command_id, auto_run, False
    except (TypeError, ValueError):
        pass

    if command == "START":
        print("[DASHBOARD] START -> X0")
        write_pulse(plc, "X0")
        auto_run = True

    elif command == "STOP":
        print("[DASHBOARD] STOP -> X1")
        write_pulse(plc, "X1")
        auto_run = False

    elif command == "RESET":
        print("[DASHBOARD] RESET -> X2")
        write_pulse(plc, "X2")
        # RESET clears PLC fault/state. It does not automatically start.
        # START can be pressed afterward.
        auto_run = False

    elif command == "EMERGENCY":
        print("[DASHBOARD] EMERGENCY STOP -> X3")
        write_pulse(plc, "X3")
        # X3 latches M1 in the ladder, so a RESET is required to clear it.
        auto_run = False

    else:
        print("[DASHBOARD] Unknown command:", command)

    return command_id, auto_run, True


def get_coppelia_inputs(status):
    """
    Convert CoppeliaSim sensor/inspection information into real PLC X inputs.

    X16 = FEED occupied
    X17 = ASM1 occupied
    X32 = cell voltage OK
    X33 = BMS communication OK
    X34 = insulation OK
    X35 = cell count OK
    X36 = cover alignment OK
    """
    inputs = status.get("plc_inputs", {})

    return {
        "X16": bool(inputs.get("X16", False)),
        "X17": bool(inputs.get("X17", False)),
        "X32": bool(inputs.get("X32", False)),
        "X33": bool(inputs.get("X33", False)),
        "X34": bool(inputs.get("X34", False)),
        "X35": bool(inputs.get("X35", False)),
        "X36": bool(inputs.get("X36", False)),
    }


def write_coppelia_command(outputs, memory, connected=True):
    """
    This file is consumed by the CoppeliaSim controller.
    It contains ONLY the actual PLC outputs/memory read from GX Simulator3.
    """
    payload = {
        "version": 1,
        "timestamp": time.time(),
        "connected": bool(connected),
        "outputs": {k: bool(v) for k, v in outputs.items()},
        "memory": {k: bool(v) for k, v in memory.items()},
    }
    write_coppelia_command_json(payload)


def publish_status_snapshot(outputs, memory, connected=True):
    """
    Add bridge/PLC information to the status file without replacing it.
    CoppeliaSim owns EV_Battery_Status.json, so this function is intentionally
    disabled. Dashboard receives PLC data through the CoppeliaSim status file.
    """
    return


def pulse_reset_start(plc):
    print("[AUTO] RESET -> X2")
    write_pulse(plc, "X2")
    time.sleep(0.15)
    print("[AUTO] START -> X0")
    write_pulse(plc, "X0")


def main():
    print("=" * 65)
    print("EV BATTERY PLC BRIDGE")
    print("CoppeliaSim <-> GX Simulator3 <-> GX Works3 ladder")
    print("=" * 65)

    plc = connect_plc()
    print(f"Connected to GX Simulator3 at {PLC_IP}:{PLC_PORT}")

    # Do not replay a dashboard command that was already present before this
    # bridge started. A new button press gets a new command_id and is handled.
    existing_control = read_json(CONTROL_FILE)
    last_command_id = str(existing_control.get("command_id", "")) if existing_control else ""
    auto_run = True

    # Previous completion state.
    completion_seen = False
    waiting_for_refill = False
    previous_m40 = False

    try:
        while True:
            # -------------------------------------------------------------
            # 1. Dashboard command
            # -------------------------------------------------------------
            control = read_json(CONTROL_FILE)
            last_command_id, auto_run, command_changed = process_dashboard_command(
                plc, control, last_command_id, auto_run
            )

            # -------------------------------------------------------------
            # 2. Read CoppeliaSim sensors
            # -------------------------------------------------------------
            status = read_json(STATUS_FILE) or {}
            sensor_inputs = get_coppelia_inputs(status)

            # -------------------------------------------------------------
            # 3. Write only sensor X inputs.
            #    X0-X3 are reserved for dashboard/automatic pulses.
            # -------------------------------------------------------------
            plc.batchwrite_bitunits(
                "X16",
                [
                    int(sensor_inputs["X16"]),
                    int(sensor_inputs["X17"]),
                ],
            )

            plc.batchwrite_bitunits(
                "X32",
                [
                    int(sensor_inputs["X32"]),
                    int(sensor_inputs["X33"]),
                    int(sensor_inputs["X34"]),
                    int(sensor_inputs["X35"]),
                    int(sensor_inputs["X36"]),
                ],
            )

            # -------------------------------------------------------------
            # 4. Read actual PLC state from GX Simulator3
            # -------------------------------------------------------------
            outputs = read_bits(plc, OUTPUTS)
            memory = read_bits(plc, MEMORY)

            write_coppelia_command(outputs, memory, True)

            # Compact live diagnostic so you can immediately see that the
            # real ladder state is reaching the bridge.
            print(
                f"\r[PLC] M0={int(memory.get('M0', 0))} "
                f"Y0={int(outputs.get('Y0', 0))} "
                f"Y1={int(outputs.get('Y1', 0))} "
                f"Y2={int(outputs.get('Y2', 0))} "
                f"Y3={int(outputs.get('Y3', 0))} "
                f"Y4={int(outputs.get('Y4', 0))} "
                f"Y5={int(outputs.get('Y5', 0))} "
                f"Y6={int(outputs.get('Y6', 0))} "
                f"Y7={int(outputs.get('Y7', 0))}   ",
                end="",
                flush=True,
            )

            # -------------------------------------------------------------
            # 5. Detect completed ACCEPT / REJECT and replenishment
            # -------------------------------------------------------------
            finished = bool(memory.get("M30") or memory.get("M31"))

            if finished:
                completion_seen = True

            m40 = bool(memory.get("M40"))

            if completion_seen and m40 and not previous_m40:
                waiting_for_refill = True
                print("[AUTO] Replenishment started (M40=1)")

            if waiting_for_refill and previous_m40 and not m40:
                waiting_for_refill = False
                completion_seen = False
                print("[AUTO] Replenishment finished (M40=0)")

                # Do not fight manual STOP/E-STOP.
                if auto_run and not memory.get("M50", False) and not memory.get("M1", False):
                    pulse_reset_start(plc)

            previous_m40 = m40

            # -------------------------------------------------------------
            # 6. If PLC is stopped/reset manually and AUTO mode is enabled,
            #    allow the line to resume.
            # -------------------------------------------------------------
            if (
                auto_run
                and not memory.get("M0", False)
                and not memory.get("M1", False)
                and not memory.get("M50", False)
                and not waiting_for_refill
                and not completion_seen
            ):
                # Only start if there is no active dashboard command being
                # handled in this loop.
                if not command_changed:
                    pulse_reset_start(plc)

            time.sleep(POLL)

    except KeyboardInterrupt:
        print("\nBridge stopped by user.")

    finally:
        plc.close()
        print("\nPLC connection closed.")


if __name__ == "__main__":
    main()
