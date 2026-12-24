# State of the PLC program (holding registers on the real board).
uint8 READY = 0
uint8 RUNNING = 1
uint8 ALARM = 2

uint8 NO_ALARM = 0
uint8 ESTOP = 1            # E-STOP pressed (DI7)
uint8 VISION_LOST = 2      # no heartbeat from the vision computer
uint8 PUSHER_JAM = 3       # pusher not back at its home switch (DI2)
uint8 REJECT_FAILED = 4    # NG item pushed but not seen in the NG chute (DI4)
uint8 POWER_LOST = 5       # 24 V gone (PF on DI8); PLC and vision live on the supercaps of the protection board

builtin_interfaces/Time stamp
uint8 state
uint8 alarm
bool vision_ok      # heartbeat of the vision computer is present
uint32 ok           # items passed
uint32 ng           # items pushed out, no_result included
uint32 no_result    # items pushed out because the vision did not answer in time
uint32 tracked      # items between camera and pusher
