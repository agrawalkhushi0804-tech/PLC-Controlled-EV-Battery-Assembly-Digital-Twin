import time
import pymcprotocol

PLC_IP = "127.0.0.1"
PLC_PORT = 5511

plc = pymcprotocol.Type3E()

try:
    plc.connect(PLC_IP, PLC_PORT)
    print("Connected to GX Simulator3")

    # Start PLC
    plc.batchwrite_bitunits("X0", [1])
    time.sleep(0.5)

    print("X0 =", plc.batchread_bitunits("X0", 1))
    print("M0 =", plc.batchread_bitunits("M0", 1))
    print("Y0 =", plc.batchread_bitunits("Y0", 1))

    # Feed sensor
    plc.batchwrite_bitunits("X16", [1])
    time.sleep(0.2)

    print("X16 =", plc.batchread_bitunits("X16", 1))
    print("M10 =", plc.batchread_bitunits("M10", 1))
    print("Y1 =", plc.batchread_bitunits("Y1", 1))

finally:
    plc.close()
    print("PLC connection closed")