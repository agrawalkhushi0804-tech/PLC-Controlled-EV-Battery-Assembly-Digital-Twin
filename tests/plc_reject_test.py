import time
import pymcprotocol

PLC_IP = "127.0.0.1"
PLC_PORT = 5511

plc = pymcprotocol.Type3E()


def write_x(device, value):
    plc.batchwrite_bitunits(device, [1 if value else 0])


def read(device):
    return plc.batchread_bitunits(device, 1)[0]


def wait_for(device, expected=1, timeout=15):
    start = time.time()

    while time.time() - start < timeout:
        if read(device) == expected:
            return True
        time.sleep(0.1)

    return False


def show(label):
    print(f"\n--- {label} ---")
    for d in [
        "M0", "M10", "M11", "M12", "M13", "M14",
        "M20", "M21", "M22", "M23", "M30", "M31",
        "Y0", "Y1", "Y2", "Y3", "Y4", "Y5", "Y6", "Y7",
        "Y10", "Y11", "Y12", "Y13"
    ]:
        print(f"{d:4} = {read(d)}")


try:
    print("======================================")
    print("    FULL PLC LADDER TEST - BAD UNIT")
    print("======================================")

    plc.connect(PLC_IP, PLC_PORT)
    print("\nConnected to GX Simulator3")

    # ------------------------------------------------
    # FORCE ALL INPUTS OFF FIRST
    # ------------------------------------------------

    print("\nClearing all inputs...")

    for x in [
        "X0", "X1", "X2", "X3",
        "X16", "X17",
        "X32", "X33", "X34",
        "X35", "X36"
    ]:
        write_x(x, 0)

    # RESET pulse
    write_x("X2", 1)
    time.sleep(0.3)
    write_x("X2", 0)

    time.sleep(0.5)

    show("AFTER RESET")

    # ------------------------------------------------
    # START
    # ------------------------------------------------

    print("\n[1] START SYSTEM")

    write_x("X0", 1)

    if wait_for("M0"):
        print("✓ M0 SYSTEM RUN = ON")
    else:
        raise RuntimeError("START failed")

    # ------------------------------------------------
    # FEED
    # ------------------------------------------------

    print("\n[2] FEED")

    write_x("X16", 1)

    if wait_for("M10"):
        print("✓ M10 FEED ACTIVE = ON")
    else:
        raise RuntimeError("FEED failed")

    write_x("X16", 0)

    # ------------------------------------------------
    # ASM1
    # ------------------------------------------------

    print("\n[3] ASM1")

    write_x("X17", 1)

    if wait_for("M11"):
        print("✓ M11 ASM1 ACTIVE = ON")
    else:
        raise RuntimeError("ASM1 failed")

    write_x("X17", 0)

    # ------------------------------------------------
    # ASM1 → ASM2
    # ------------------------------------------------

    print("\n[4] WAITING FOR ASM1 → ASM2")

    if wait_for("M12", timeout=10):
        print("✓ M12 ASM2 ACTIVE = ON")
    else:
        raise RuntimeError("ASM2 transition failed")

    # ------------------------------------------------
    # ASM2 → TEST
    # ------------------------------------------------

    print("\n[5] WAITING FOR ASM2 → TEST")

    if wait_for("M13", timeout=10):
        print("✓ M13 TEST ACTIVE = ON")
    else:
        raise RuntimeError("TEST transition failed")

    # ------------------------------------------------
    # BAD TEST CONDITION
    #
    # X32 = OFF  ← CELL VOLTAGE BAD
    # X33 = ON   ← BMS OK
    # X34 = ON   ← INSULATION OK
    # ------------------------------------------------

    print("\n[6] CREATING TEST FAILURE")

    write_x("X32", 0)   # BAD CELL VOLTAGE
    write_x("X33", 1)   # BMS OK
    write_x("X34", 1)   # INSULATION OK

    print("X32 Cell Voltage = OFF  ← FAILURE")
    print("X33 BMS Comm     = ON")
    print("X34 Insulation   = ON")

    # ------------------------------------------------
    # TEST → INSPECTION
    # ------------------------------------------------

    print("\n[7] WAITING FOR TEST TIMER")

    if wait_for("M14", timeout=10):
        print("✓ M14 INSPECTION ACTIVE = ON")
    else:
        raise RuntimeError("Inspection transition failed")

    # IMPORTANT:
    # M21 should now be ON

    if read("M21") == 1:
        print("✓ M21 TEST FAIL = ON")
    else:
        raise RuntimeError("M21 TEST FAIL was not set")

    show("TEST FAILED / INSPECTION ACTIVE")

    # ------------------------------------------------
    # INSPECTION
    #
    # Because M21 = 1, inspection should fail.
    # ------------------------------------------------

    print("\n[8] WAITING FOR INSPECTION")

    # Keep inspection inputs valid.
    # Test already failed, so M21 causes rejection.
    write_x("X35", 1)
    write_x("X36", 1)

    time.sleep(0.2)

    # ------------------------------------------------
    # WAIT FOR M23
    # ------------------------------------------------

    print("\n[9] WAITING FOR INSPECTION FAIL")

    if wait_for("M23", timeout=10):
        print("✓ M23 INSPECTION FAIL = ON")
    else:
        raise RuntimeError("M23 INSPECTION FAIL was not set")

    show("INSPECTION FAILED")

    # ------------------------------------------------
    # REJECT
    # ------------------------------------------------

    print("\n[10] WAITING FOR REJECT")

    if wait_for("M31", timeout=3):
        print("✓ M31 REJECT = ON")
    else:
        raise RuntimeError("REJECT state failed")

    if read("Y7") == 1:
        print("✓ Y7 REJECT OUTPUT = ON")
    else:
        raise RuntimeError("Y7 REJECT output was not ON")

    show("REJECT ACTIVE")

    # ------------------------------------------------
    # WAIT FOR REJECT TIMER
    # ------------------------------------------------

    print("\n[11] WAITING FOR REJECT TIMER T6")

    time.sleep(1.5)

    show("AFTER REJECT")

    # ------------------------------------------------
    # CLEANUP
    # ------------------------------------------------

    print("\nCleaning inputs...")

    for x in [
        "X0", "X16", "X17",
        "X32", "X33", "X34",
        "X35", "X36"
    ]:
        write_x(x, 0)

    print("\n======================================")
    print("        BAD UNIT TEST COMPLETE")
    print("======================================")

    print("\nExpected result:")
    print("TEST FAIL")
    print("M21 = 1")
    print("INSPECTION FAIL")
    print("M23 = 1")
    print("REJECT")
    print("M31 = 1")
    print("Y7 = 1")

except Exception as e:
    print("\n!!! TEST FAILED !!!")
    print(e)

finally:
    plc.close()
    print("\nPLC connection closed.")