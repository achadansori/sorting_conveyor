# Output image of the board at the end of one PLC scan.
builtin_interfaces/Time stamp
bool[8] dout       # dout[0] = DO1 ... dout[7] = DO8, terminal J10
bool trigger       # TRIG, camera trigger, terminal J11
bool strobe        # STB, bar lights through SSR K2, terminal J11
bool relay         # K1, machine enable, terminal J13
float32[2] aout    # AO1, AO2 in volts (0 - 10), terminal J12
