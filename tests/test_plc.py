import pymcprotocol

plc = pymcprotocol.Type3E()

try:
    plc.connect("127.0.0.1", 5511)
    print("CONNECTED")

    plc.batchwrite_bitunits("X0", [1])

    print("X0 =", plc.batchread_bitunits("X0", 1))
    print("M0 =", plc.batchread_bitunits("M0", 1))
    print("Y0 =", plc.batchread_bitunits("Y0", 1))

finally:
    plc.close()