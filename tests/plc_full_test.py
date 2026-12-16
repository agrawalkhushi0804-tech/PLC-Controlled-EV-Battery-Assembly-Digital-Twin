import time
import pymcprotocol

PLC_IP = "127.0.0.1"
PLC_PORT = 5511

plc = pymcprotocol.Type3E()


def write_x(device, value):
    plc.batchwrite_bitunits(device, [1 if value else 0])


def read_m(device):
    return plc.batchread_bitunits(device, 1)[0]


def show_state(label):
    print(f"\n--- {label} ---")
    print("M0  System Run       :", read_m("M0"))
    print("M10 Feed Active     :", read_m("M10"))
    print("M11 ASM1 Active     :", read_m("M11"))
    print("M12 ASM2 Active     :", read_m("M12"))
    print("M13 Test Active     :", read_m("M13"))
    print("M14 Inspection      :", read_m("M14"))
    print("M20 Test PASS       :", read_m("M20"))
    print("M21 Test FAIL       :", read_m("M21"))
    print("M22 Inspection PASS :", read_m("M22"))
    print("M23 Inspection FAIL :", read_m("M23"))
    print("M30 ACCEPT          :", read_m("M30"))
    print("M31 REJECT          :", read_m("M31"))

    print("Y0 Conveyor         :", read_m("Y0"))
    print("Y1 Feed             :", read_m("Y1"))
    print("Y2 ASM1             :", read_m("Y2"))
    print("Y3 ASM2             :", read_m("Y3"))
    print("Y4 Test             :", read_m("Y4"))
    print("Y5 Inspection       :", read_m("Y5"))
    print("Y6 ACCEPT           :", read_m("Y6"))
    print("Y7 REJECT           :", read_m("Y7"))
    print("Y10 Green           :", read_m("Y10"))
    print("Y11 Yellow          :", read_m("Y11"))
    print("Y12 Red             :", read_m("Y12"))


def wait_for(device, expected=1, timeout=15):
    start = time.time()

    while time.time() - start < timeout:
        if read_m(device) == expected:
            return True
        time.sleep(0.1)

    return False


try:
    print("======================================")
    print("   FULL PLC LADDER TEST - GOOD UNIT")
    print("======================================")

    plc.connect(PLC_IP, PLC_PORT)
    print("\nConnected to GX Simulator3")

    # -------------------------------------------------
    # RESET EVERYTHING
    # -------------------------------------------------

    print("\nResetting ladder...")

    write_x("X2", 1)
    time.sleep(0.3)
    write_x("X2", 0)

    # Make sure all sensor inputs start OFF
    for x in ["X16", "X17", "X32", "X33", "X34", "X35", "X36"]:
        write_x(x, 0)

    time.sleep(0.5)

    show_state("AFTER RESET")

    # -------------------------------------------------
    # START SYSTEM
    # -------------------------------------------------

    print("\n[1] START SYSTEM")

    write_x("X0", 1)

    if wait_for("M0"):
        print("✓ M0 SYSTEM RUN = ON")
    else:
        print("✗ M0 did not turn ON")
        raise RuntimeError("START failed")

    show_state("SYSTEM RUNNING")

    # -------------------------------------------------
    # FEED
    # -------------------------------------------------

    print("\n[2] FEED SENSOR X16")

    write_x("X16", 1)

    if wait_for("M10"):
        print("✓ M10 FEED ACTIVE = ON")
    else:
        raise RuntimeError("FEED failed")

    show_state("FEED ACTIVE")

    # X16 OFF after feed is detected
    write_x("X16", 0)

    # -------------------------------------------------
    # ASM1
    # -------------------------------------------------

    print("\n[3] ASM1 SENSOR X17")

    write_x("X17", 1)

    if wait_for("M11"):
        print("✓ M11 ASM1 ACTIVE = ON")
    else:
        raise RuntimeError("ASM1 failed")

    show_state("ASM1 ACTIVE")

    # X17 OFF
    write_x("X17", 0)

    # -------------------------------------------------
    # WAIT FOR ASM1 → ASM2
    # T0 = K50
    # -------------------------------------------------

    print("\n[4] WAITING FOR ASM1 TIMER T0")

    if wait_for("M12", timeout=10):
        print("✓ M12 ASM2 ACTIVE = ON")
    else:
        raise RuntimeError("ASM1 timer / ASM2 transition failed")

    show_state("ASM2 ACTIVE")

    # -------------------------------------------------
    # WAIT FOR ASM2 → TEST
    # T1 = K40
    # -------------------------------------------------

    print("\n[5] WAITING FOR ASM2 TIMER T1")

    if wait_for("M13", timeout=10):
        print("✓ M13 TEST ACTIVE = ON")
    else:
        raise RuntimeError("ASM2 timer / TEST transition failed")

    show_state("TEST ACTIVE")

    # -------------------------------------------------
    # GOOD TEST CONDITIONS
    # X32 X33 X34 = ALL OK
    # -------------------------------------------------

    print("\n[6] SETTING TEST PASS CONDITIONS")

    write_x("X32", 1)   # Cell voltage OK
    write_x("X33", 1)   # BMS communication OK
    write_x("X34", 1)   # Insulation OK

    print("X32 Cell Voltage   = ON")
    print("X33 BMS Comm       = ON")
    print("X34 Insulation     = ON")

    # -------------------------------------------------
    # WAIT FOR TEST → INSPECTION
    # T2 = K40
    # -------------------------------------------------

    print("\n[7] WAITING FOR TEST TIMER T2")

    if wait_for("M14", timeout=10):
        print("✓ M14 INSPECTION ACTIVE = ON")
    else:
        raise RuntimeError("TEST timer / INSPECTION transition failed")

    show_state("INSPECTION ACTIVE")

    # -------------------------------------------------
    # INSPECTION PASS
    # X35 X36 = OK
    # -------------------------------------------------

    print("\n[8] SETTING INSPECTION PASS CONDITIONS")

    write_x("X35", 1)   # Cell count OK
    write_x("X36", 1)   # Cover alignment OK

    print("X35 Cell Count     = ON")
    print("X36 Cover Alignment = ON")

    # -------------------------------------------------
    # WAIT FOR INSPECTION RESULT
    # T3 = K30
    # -------------------------------------------------

    print("\n[9] WAITING FOR INSPECTION TIMER T3")

    if wait_for("M22", timeout=10):
        print("✓ M22 INSPECTION PASS = ON")
    else:
        raise RuntimeError("Inspection PASS failed")

    show_state("INSPECTION PASSED")

    # -------------------------------------------------
    # ACCEPT
    # -------------------------------------------------

    print("\n[10] WAITING FOR ACCEPT")

    if wait_for("M30", timeout=3):
        print("✓ M30 ACCEPT = ON")
    else:
        raise RuntimeError("ACCEPT state failed")

    print("✓ Y6 ACCEPT OUTPUT =", read_m("Y6"))

    show_state("ACCEPT ACTIVE")

    # -------------------------------------------------
    # WAIT FOR ACCEPT TIMER T5
    # -------------------------------------------------

    print("\n[11] WAITING FOR ACCEPT TIMER T5")

    time.sleep(1.5)

    show_state("AFTER ACCEPT")

    # -------------------------------------------------
    # CLEANUP
    # -------------------------------------------------

    print("\nCleaning sensor inputs...")

    for x in ["X16", "X17", "X32", "X33", "X34", "X35", "X36"]:
        write_x(x, 0)

    print("\n======================================")
    print("        GOOD UNIT TEST COMPLETE")
    print("======================================")

    print("\nExpected result:")
    print("PASS")
    print("Y6 ACCEPT should have activated")
    print("M30 ACCEPT should have activated")
    print("T5 should complete")
    print("M40 replenishment should activate")

except Exception as e:
    print("\n!!! TEST FAILED !!!")
    print(e)

finally:
    plc.close()
    print("\nPLC connection closed.")