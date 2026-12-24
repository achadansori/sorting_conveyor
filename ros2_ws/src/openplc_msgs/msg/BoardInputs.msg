# Input image of the board at the start of one PLC scan.
builtin_interfaces/Time stamp
bool[8] din      # din[0] = DI1 ... din[7] = DI8, terminal J8
int32 encoder    # TIM1 counter: channel A on DI1, both edges count, extended to 32 bits
