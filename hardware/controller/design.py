#!/usr/bin/env python3
"""OpenPLC Vision Controller Rev A - netlist source of truth.

Run: python3 design.py   -> checks the rules, writes build/design.json and build/bom.csv

Every part is (LCSC code, {pin number: net}). A pin mapped to NC is left open on purpose.
Ground domains: GND (logic, analog, 24V main), GNDO (24V digital outputs),
GND_RS1 / GND_RS2 / GND_CAN (isolated buses), DIn_F (each digital input), PE (chassis).
"""
import csv
import json
import pathlib
import sys
from collections import defaultdict

NC = None
OUT = pathlib.Path(__file__).parent / "build"

# value: (LCSC, short description for the BOM)
R = {
    "10": "C22859", "33": "C23140", "49.9": "C23185", "100": "C22775", "330": "C23138",
    "562": "C23081", "1k": "C21190", "2k": "C22975", "4.7k": "C23162", "5.1k": "C23186",
    "10k": "C25804", "10.2k": "C22772", "12.4k": "C22865", "16.9k": "C25954", "20.5k": "C22910",
    "24k": "C23352", "53.6k": "C23074", "90.9k": "C23129", "100k": "C25803", "243k": "C23351",
    "442k": "C23175", "1M": "C22935", "1M 1206": "C17927", "1k/1206": "C4410",
    "4.7k/1206": "C17936", "10k/1206": "C17902", "120/1206": "C17909", "499/2512": "C5159761",
}
C = {
    "6.8p": "C1679", "18p": "C1647", "33p": "C1663", "47p": "C1671", "1n/100V": "C106247",
    "4.7n": "C106218", "6.8n": "C107097", "10n": "C57112", "10n/100V": "C107059", "22n": "C106222",
    "100n": "C14663", "100n/100V": "C113803", "1u": "C15849", "2.2u": "C23630", "4.7u": "C19666",
    "10u": "C19702", "10u/25V": "C15850", "10u/50V": "C13585", "22u": "C45783", "47u": "C5448950",
    "2.2u/100V": "C55151", "1n/2kV": "C9196", "4.7n/2kV": "C41017",
}

parts = {}          # ref -> dict(code, pins, block)
blocks = []         # (page, title)
_count = defaultdict(int)
_cur = None


def block(page, title):
    global _cur
    _cur = len(blocks)
    blocks.append((page, title))


def add(prefix, code, pins, value=""):
    _count[prefix] += 1
    ref = f"{prefix}{_count[prefix]}"
    parts[ref] = dict(
        code=code, pins={str(k): v for k, v in pins.items()}, block=_cur, value=value
    )
    return ref


def r(v, a, b):
    return add("R", R[v], {1: a, 2: b}, v)


def c(v, a, b="GND"):
    return add("C", C[v], {1: a, 2: b}, v)


def led_g(a, k):
    return add("LED", "C84267", {2: a, 1: k}, "green")


def led_r(a, k):
    return add("LED", "C2286", {1: a, 2: k}, "red")


def seq(nets, start=1):
    return {i: n for i, n in enumerate(nets, start)}


# ---------------------------------------------------------------- P1 power
block("Power", "24V INPUT: FUSE, TVS, CM CHOKE, REVERSE POLARITY")
add("J", "C441205", seq(["VIN_RAW", "0V_IN", "PE"]), "24V IN: +24V, 0V, PE")
add("F", "C178991", {1: "VIN_RAW", 2: "VIN_F"}, "3A")
add("D", "C78420", {1: "VIN_F", 2: "0V_IN"}, "SMBJ33CA")
c("4.7n/2kV", "VIN_F", "PE")
c("4.7n/2kV", "0V_IN", "PE")
add("FL", "C76582", {1: "VIN_F", 4: "VIN_C", 2: "0V_IN", 3: "GND"}, "700R 4A")
add("Q", "C154901", {1: "VIN_G", 2: "VIN_C", 4: "VIN_C", 3: "VIN"}, "DMP6023LE")
r("100k", "VIN_G", "GND")
add("D", "C2104", {1: "VIN", 2: "VIN_G"}, "BZT52C15")
add("C", "C51953411", {1: "VIN", 2: "GND"}, "100u/63V")
add("C", "C51953411", {1: "VIN", 2: "GND"}, "100u/63V")
r("100k", "VIN", "VIN_SENSE")
r("10k", "VIN_SENSE", "GND")
c("100n", "VIN_SENSE")
r("1M 1206", "GND", "PE")
c("1n/2kV", "GND", "PE")

block("Power", "BUCK 24V -> 5V 5A (TPS54560, 400 kHz)")
add(
    "U",
    "C1850354",
    {
        1: "BST", 2: "VIN", 3: "BUCK_EN", 4: "BUCK_RT", 5: "BUCK_FB", 6: "BUCK_COMP", 7: "GND",
        8: "SW", 9: "GND",
    },
    "TPS54560B",
)
for _ in range(4):
    c("2.2u/100V", "VIN")
c("100n/100V", "VIN")
c("100n", "BST", "SW")
r("442k", "VIN", "BUCK_EN")
r("90.9k", "BUCK_EN", "GND")
r("243k", "BUCK_RT", "GND")
r("16.9k", "BUCK_COMP", "COMP_RC")
c("4.7n", "COMP_RC")
c("47p", "BUCK_COMP")
add("D", "C85100", {1: "SW", 2: "GND"}, "B560C")
add("L", "C408485", {1: "SW", 2: "+5V"}, "6.8uH 12A")
for _ in range(3):
    c("47u", "+5V")
c("100n", "+5V")
r("53.6k", "+5V", "BUCK_FB")
r("10.2k", "BUCK_FB", "GND")

block("Power", "3.3V LOGIC")
add("U", "C6186", {1: "GND", 2: "+3V3", 4: "+3V3", 3: "+5V"}, "AMS1117-3.3")
c("10u", "+5V")
c("22u", "+3V3")
c("100n", "+3V3")
r("1k", "+3V3", "LED_PWR")
led_g("LED_PWR", "GND")

block("Power", "SWITCHED 5V FOR SBC (default ON, STM32 can power-cycle)")
add(
    "Q",
    "C2841482",
    {
        1: "+5V", 2: "+5V", 3: "+5V", 4: "SBC_G", 5: "+5V_SBC", 6: "+5V_SBC", 7: "+5V_SBC",
        8: "+5V_SBC",
    },
    "AO4407A",
)
r("10k", "+5V", "SBC_G")
c("100n", "+5V", "SBC_G")
r("1k", "SBC_G", "SBC_GD")
add("Q", "C20917", {1: "SBC_PWR_EN", 2: "GND", 3: "SBC_GD"}, "AO3400A")
r("100k", "+3V3", "SBC_PWR_EN")
c("47u", "+5V_SBC")
add("D", "C78423", {1: "+5V_SBC", 2: "GND"}, "SMBJ5.0A")
add("J", "C441204", seq(["+5V_SBC", "GND"]), "5V OUT TO SBC")

# ---------------------------------------------------------------- P2 MCU
# STM32F407VGT6 (LQFP-100): easy to buy in Indonesia and used on the STM32F4 Discovery board, so
# others can copy this
# design. The clock is the Discovery one (8 MHz crystal), so the Arduino core board DISCO_F407VG
# runs unchanged.
# STM32F407VET6 (512 KB flash) has the same pinout.
block("MCU", "STM32F407VGT6 (same chip as the STM32F4 Discovery board)")
mcu = {
    # supplies
    11: "+3V3",
    19: "+3V3",
    28: "+3V3",
    50: "+3V3",
    75: "+3V3",
    100: "+3V3",
    10: "GND",
    27: "GND",
    74: "GND",
    99: "GND",
    20: "GND",
    22: "+3V3A",
    21: "VREF",
    6: "VBAT",
    49: "VCAP1",
    73: "VCAP2",
    # clock, reset, debug
    12: "HSE_IN",
    13: "HSE_OUT",
    8: "LSE_IN",
    9: "LSE_OUT",
    14: "NRST",
    94: "BOOT0",
    37: "BOOT1",
    72: "SWDIO",
    76: "SWCLK",
    89: "SWO",
    # digital inputs PE9, PE11, PE13, PE14 (TIM1 CH1-CH4, encoder on DI1/DI2), PE7, PE8, PE10, PE12
    40: "DI1",
    42: "DI2",
    44: "DI3",
    45: "DI4",
    38: "DI5",
    39: "DI6",
    41: "DI7",
    43: "DI8",
    # digital outputs PE15, PB10, PB11, PB12, PB13, PB15, PD10, PD15; enable PC8, fault PC9
    46: "DO1_C",
    47: "DO2_C",
    48: "DO3_C",
    51: "DO4_C",
    52: "DO5_C",
    54: "DO6_C",
    57: "DO7_C",
    62: "DO8_C",
    65: "DO_EN",
    66: "DO_FAULT",
    # camera trigger / strobe TIM3 CH1/CH2 (PC6/PC7)
    63: "TRIG_C",
    64: "STB_C",
    # analog in PC0..PC3, supply monitor PA3, analog out PWM PD12/PD13, relay PD11
    15: "AI1_ADC",
    16: "AI2_ADC",
    17: "AI3_ADC",
    18: "AI4_ADC",
    26: "VIN_SENSE",
    59: "AO1_PWM",
    60: "AO2_PWM",
    58: "RELAY",
    # W5500 on SPI1 PA5/PA6/PA7, CS PD14, INT PC4, RST PC5
    30: "ETH_SCK",
    31: "ETH_MISO",
    32: "ETH_MOSI",
    61: "ETH_CS",
    33: "ETH_INT",
    34: "ETH_RST",
    # I2C1 PB8/PB9, USART3 PD8/PD9 (OpenPLC debugger via CH340)
    95: "SCL",
    96: "SDA",
    55: "DBG_TX",
    56: "DBG_RX",
    # RS485-1 USART2 PD5/PD6 + DE PD4, RS485-2 UART4 PC10/PC11 + DE PC12, CAN1 PD0/PD1
    86: "RS1_TX",
    87: "RS1_RX",
    85: "RS1_DE",
    78: "RS2_TX",
    79: "RS2_RX",
    80: "RS2_DE",
    81: "CAN_RX",
    82: "CAN_TX",
    # SBC link USART1 PA9/PA10 (also the ROM bootloader port)
    68: "SBC_TX_M",
    69: "SBC_RX_M",
    1: "SBC_HB_M",
    2: "SBC_SHDN_M",
    3: "SBC_PWR_EN",
    4: "WDI",
    # LEDs PB0, PB7, PB14 and user button PC13
    35: "LED_RUN",
    93: "LED_COM",
    53: "LED_ERR",
    7: "USER_BTN",
    # expansion header (PA11/PA12 are also USB OTG FS D-/D+)
    23: "X_PA0",
    24: "X_PA1",
    25: "X_PA2",
    29: "X_PA4",
    90: "X_PB4",
    91: "X_PB5",
    92: "X_PB6",
    67: "X_PA8",
    70: "X_PA11",
    71: "X_PA12",
}
add("U", "C12345", {p: mcu.get(p, NC) for p in range(1, 101)}, "STM32F407VGT6")

block("MCU", "MCU DECOUPLING, ANALOG SUPPLY, 3.0V REFERENCE")
for _ in range(6):
    c("100n", "+3V3")
_count["C"] += 6  # C30-C35 stay unused so the other designators do not move
c("4.7u", "+3V3")
c("2.2u", "VCAP1")
c("2.2u", "VCAP2")
add("FB", "C1002", {1: "+3V3", 2: "+3V3A"}, "600R")
c("1u", "+3V3A")
c("100n", "+3V3A")
add("U", "C38423", {1: "+3V3A", 2: "VREF", 3: "GND"}, "REF3030")
c("1u", "VREF")
c("100n", "VREF")

block("MCU", "CLOCK: 8 MHz CRYSTAL + RTC WITH BATTERY")
add("X", "C106809", {1: "HSE_IN", 2: "HSE_X"}, "8MHz 20pF")
c("33p", "HSE_IN")
r("33", "HSE_OUT", "HSE_X")
add("X", "C48615", {1: "LSE_IN", 2: "LSE_OUT"}, "32.768k 7pF")
c("6.8p", "LSE_IN")
c("6.8p", "LSE_OUT")
parts["C30"] = dict(code=C["33p"], pins={"1": "HSE_X", "2": "GND"}, block=_cur, value="33p")
add("BT", "C5239862", {1: "BAT_P", 2: "GND"}, "CR2032")
r("1k", "BAT_P", "BAT_R")
add("D", "C37704", {1: "+3V3", 2: "BAT_R", 3: "VBAT"}, "BAT54C")
c("100n", "VBAT")

block("MCU", "RESET, WATCHDOG, BOOT, SWD, STATUS")
add("U", "C20032", {1: "NRST", 2: "GND", 3: "MR_N", 4: "WDI", 5: "+3V3"}, "TPS3828-33")
c("100n", "+3V3")
r("10k", "+3V3", "NRST")
c("100n", "NRST")
add("SW", "C139797", {1: "MR_N", 2: "MR_N", 3: "GND", 4: "GND"}, "RESET")
add("SW", "C139797", {1: "+3V3", 2: "+3V3", 3: "BOOT0", 4: "BOOT0"}, "BOOT0")
r("10k", "BOOT0", "GND")
r("10k", "BOOT1", "GND")
add("SW", "C139797", {1: "+3V3", 2: "+3V3", 3: "USER_BTN", 4: "USER_BTN"}, "USER")
r("10k", "USER_BTN", "GND")
add("J", "C32713272", seq(["+3V3", "SWCLK", "GND", "SWDIO", "NRST", "SWO"]), "SWD")
r("1k", "LED_RUN", "LED_RUN_A")
led_g("LED_RUN_A", "GND")
r("1k", "LED_COM", "LED_COM_A")
led_g("LED_COM_A", "GND")
r("1k", "LED_ERR", "LED_ERR_A")
led_r("LED_ERR_A", "GND")

block("MCU", "EXPANSION HEADER")
add(
    "J",
    "C68234",
    seq(
        [
            "+3V3", "+5V", "GND", "GND", "SCL", "SDA", "X_PA0", "X_PA1", "X_PA2", "X_PA4", "X_PB4",
            "X_PB5", "X_PB6", "X_PA8", "X_PA11", "X_PA12",
        ]
    ),
    "EXPANSION",
)

# ---------------------------------------------------------------- P3 local interfaces
block("Interfaces", "ETHERNET W5500 (WIZnet reference with integrated magnetics)")
w = {
    1: "ETH_TXN", 2: "ETH_TXP", 3: "GND", 4: "+3V3E", 5: "ETH_RXN", 6: "ETH_RXP", 7: NC,
    8: "+3V3E", 9: "GND", 10: "ETH_EXRES", 11: "+3V3E", 12: NC, 13: NC, 14: "GND", 15: "+3V3E",
    16: "GND", 17: "+3V3E", 18: NC, 19: "GND", 20: "ETH_TOCAP", 21: "+3V3E", 22: "ETH_1V2",
    23: "GND", 24: NC, 25: "ETH_LINK", 26: NC, 27: "ETH_ACT", 28: "+3V3", 29: "GND", 30: "ETH_XI",
    31: "ETH_XO", 32: "ETH_CS", 33: "ETH_SCK", 34: "ETH_MISO", 35: "ETH_MOSI", 36: "ETH_INT",
    37: "ETH_RST", 38: NC, 39: NC, 40: NC, 41: NC, 42: NC, 43: NC, 44: NC, 45: NC, 46: NC, 47: NC,
    48: "GND",
}
add("U", "C32843", w, "W5500")
add(
    "J",
    "C12074",
    {
        1: "ETH_TXP", 2: "ETH_TXN", 3: "ETH_RDP", 4: "ETH_TCT", 5: "ETH_RCT", 6: "ETH_RDN", 7: NC,
        8: "PE", 9: "+3V3", 10: "ETH_LINK_K", 11: "ETH_ACT_K", 12: "+3V3", "SH1": "PE",
        "SH2": "PE",
    },
    "HR911105A",
)
r("49.9", "+3V3E", "ETH_TXP")
r("49.9", "+3V3E", "ETH_TXN")
r("10", "+3V3E", "ETH_TCT")
c("22n", "ETH_TCT")
c("6.8n", "ETH_RXP", "ETH_RDP")
c("6.8n", "ETH_RXN", "ETH_RDN")
r("49.9", "ETH_RXP", "ETH_RCT")
r("49.9", "ETH_RXN", "ETH_RCT")
c("10n", "ETH_RCT")
r("12.4k", "ETH_EXRES", "GND")
c("4.7u", "ETH_TOCAP")
c("10n", "ETH_1V2")
add("X", "C9006", {1: "ETH_XI", 3: "ETH_XO", 2: "GND", 4: "GND"}, "25MHz")
r("1M", "ETH_XI", "ETH_XO")
c("18p", "ETH_XI")
c("18p", "ETH_XO")
r("330", "ETH_LINK", "ETH_LINK_K")
r("330", "ETH_ACT", "ETH_ACT_K")
add("FB", "C1002", {1: "+3V3", 2: "+3V3E"}, "600R")
for _ in range(6):
    c("100n", "+3V3E")
c("10u", "+3V3E")
c("100n", "+3V3")
r("10k", "+3V3", "ETH_CS")
r("10k", "+3V3", "ETH_RST")
r("10k", "+3V3", "ETH_INT")

block("Interfaces", "USB-C: OPENPLC PROGRAMMING / DEBUG (CH340C)")
add(
    "J",
    "C165948",
    {
        "A1B12": "GND", "B1A12": "GND", "A4B9": "VBUS", "B4A9": "VBUS", "A5": "USB_CC1",
        "B5": "USB_CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN", "A8": NC,
        "B8": NC, 1: "PE", 2: "PE", 3: "PE", 4: "PE",
    },
    "USB-C",
)
r("5.1k", "USB_CC1", "GND")
r("5.1k", "USB_CC2", "GND")
add(
    "D",
    "C7519",
    {1: "USB_DP", 6: "USB_DP", 3: "USB_DN", 4: "USB_DN", 2: "GND", 5: "VBUS"},
    "USBLC6-2SC6",
)
c("1u", "VBUS")
add(
    "U",
    "C84681",
    {
        1: "GND", 2: "DBG_RX", 3: "DBG_TX", 4: "+3V3", 5: "USB_DP", 6: "USB_DN", 7: NC, 8: NC,
        9: NC, 10: NC, 11: NC, 12: NC, 13: NC, 14: NC, 15: NC, 16: "+3V3",
    },
    "CH340C",
)
c("100n", "+3V3")

block("Interfaces", "SBC LINK: UART, HEARTBEAT, SHUTDOWN, REMOTE FLASH")
add(
    "J",
    "C2977596",
    seq(
        [
            "GND", "GND", "SBC_RXD", "SBC_TXD", "SBC_HB", "SBC_SHDN", "SBC_NRST", "SBC_BOOT",
            "+5V_SBC", "GND",
        ]
    ),
    "SBC LINK",
)
r("100", "SBC_TX_M", "SBC_RXD")
r("100", "SBC_RX_M", "SBC_TXD")
r("100", "SBC_HB_M", "SBC_HB")
r("100", "SBC_SHDN_M", "SBC_SHDN")
r("100k", "SBC_HB_M", "GND")
r("1k", "SBC_NRST", "NRST")
r("1k", "SBC_BOOT", "BOOT0")

block("Interfaces", "FRAM 64 kbit + BOARD TEMPERATURE")
add(
    "U",
    "C9829",
    {1: "GND", 2: "GND", 3: "GND", 4: "GND", 5: "SDA", 6: "SCL", 7: "GND", 8: "+3V3"},
    "FM24CL64B",
)
add(
    "U",
    "C725792",
    {1: "SDA", 2: "SCL", 3: NC, 4: "GND", 5: "GND", 6: "GND", 7: "GND", 8: "+3V3"},
    "LM75BD",
)
c("100n", "+3V3")
c("100n", "+3V3")
r("4.7k", "+3V3", "SCL")
r("4.7k", "+3V3", "SDA")

# ---------------------------------------------------------------- P4 digital inputs
block("Digital Inputs", "8x ISOLATED 24V INPUT, PNP/NPN BY COM TERMINAL (DI1-DI4 FAST)")
add(
    "J",
    "C441179",
    seq(
        ["DI1_T", "DI2_T", "DI3_T", "DI4_T", "COM_A", "DI5_T", "DI6_T", "DI7_T", "DI8_T", "COM_B"]
    ),
    "DI1-4, COM A, DI5-8, COM B",
)
for i in (1, 3, 5, 7):
    a, b = f"DI{i}", f"DI{i + 1}"
    add(
        "U",
        "C2859667",
        {
            1: "GND", 2: "+3V3", 3: "+3V3", 4: a, 5: b, 6: NC, 7: NC, 8: "GND", 9: b + "_F",
            10: b + "_I", 11: b + "_S", 12: NC, 13: NC, 14: a + "_F", 15: a + "_I", 16: a + "_S",
        },
        "ISO1212",
    )
    c("100n", "+3V3")
for i in range(1, 9):
    n = f"DI{i}"
    add(
        "BR",
        "C2488",
        {1: n + "_P", 2: n + "_F", 3: "COM_A" if i < 5 else "COM_B", 4: n + "_T"},
        "MB10S",
    )
    r("1k/1206", n + "_P", n + "_S")
    r("562", n + "_S", n + "_I")
    c("1n/100V" if i < 5 else "10n/100V", n + "_S", n + "_F")
    r("1k", n, n + "_L")
    led_g(n + "_L", "GND")

# ---------------------------------------------------------------- P5 digital outputs
block("Digital Outputs", "24V OUTPUT SUPPLY (separate, isolated from logic)")
add("J", "C441204", seq(["24VDO_RAW", "GNDO"]), "24V DO SUPPLY")
add("F", "C178993", {1: "24VDO_RAW", 2: "24VDO_F"}, "5A")
add("D", "C78417", {1: "24VDO_F", 2: "GNDO"}, "SMBJ28CA")
add("Q", "C154901", {1: "24VDO_G", 2: "24VDO_F", 4: "24VDO_F", 3: "24VDO"}, "DMP6023LE")
r("100k", "24VDO_G", "GNDO")
add("D", "C2104", {1: "24VDO", 2: "24VDO_G"}, "BZT52C15")
add("C", "C51953411", {1: "24VDO", 2: "GNDO"}, "100u/63V")
c("2.2u/100V", "24VDO", "GNDO")
c("2.2u/100V", "24VDO", "GNDO")
r("10", "24VDO", "24VDO_L")
c("10u/50V", "24VDO_L", "GNDO")
add("U", "C132202", {1: "24VDO_L", 2: NC, 3: "GNDO", 4: "GNDO", 5: "+5VDO"}, "TPS7B6950")
c("10u", "+5VDO", "GNDO")
c("4.7n/2kV", "GNDO", "PE")
r("1M 1206", "GNDO", "PE")

block("Digital Outputs", "ISOLATORS (default LOW = outputs OFF)")
for k in (0, 4):
    add(
        "U",
        "C2836462",
        {
            1: "+3V3",
            2: "GND",
            3: f"DO{k + 1}_C",
            4: f"DO{k + 2}_C",
            5: f"DO{k + 3}_C",
            6: f"DO{k + 4}_C",
            7: NC,
            8: "GND",
            9: "GNDO",
            10: "DO_ENB",
            11: f"DO{k + 4}_I",
            12: f"DO{k + 3}_I",
            13: f"DO{k + 2}_I",
            14: f"DO{k + 1}_I",
            15: "GNDO",
            16: "+5VDO",
        },
        "CA-IS3740LW",
    )
add(
    "U",
    "C428891",
    {
        1: "+3V3", 2: "GND", 3: "TRIG_C", 4: "STB_C", 5: "DO_EN", 6: "DO_FAULT", 7: "+3V3",
        8: "GND", 9: "GNDO", 10: "+5VDO", 11: "DO_FLT_I", 12: "DO_ENB", 13: "STB_I", 14: "TRIG_I",
        15: "GNDO", 16: "+5VDO",
    },
    "CA-IS3741LW",
)
for _ in range(3):
    c("100n", "+3V3")
    c("100n", "+5VDO", "GNDO")

block("Digital Outputs", "8x HIGH-SIDE 24V 0.5A, CURRENT LIMIT 1A (TPS4H160B)")
for k in (0, 4):
    s = "A" if k == 0 else "B"
    d = [f"DO{k + j}" for j in (1, 2, 3, 4)]
    add(
        "U",
        "C471053",
        {
            1: "GNDO",
            2: NC,
            3: d[0] + "_G",
            4: d[1] + "_G",
            5: d[2] + "_G",
            6: d[3] + "_G",
            7: "GNDO",
            8: "GNDO",
            9: "DO_FLT_I",
            10: "CS_" + s,
            11: "CL_" + s,
            12: "GNDO",
            13: "GNDO",
            14: "DIAG_" + s,
            15: d[3],
            16: d[3],
            17: d[2],
            18: d[2],
            19: NC,
            20: "24VDO",
            21: "24VDO",
            22: "24VDO",
            23: "24VDO",
            24: NC,
            25: d[1],
            26: d[1],
            27: d[0],
            28: d[0],
            29: "GNDO",
        },
        "TPS4H160B",
    )
    r("1k", "CS_" + s, "GNDO")
    r("2k", "CL_" + s, "GNDO")
    r("10k", "+5VDO", "DIAG_" + s)
    c("2.2u/100V", "24VDO", "GNDO")
    c("100n/100V", "24VDO", "GNDO")
r("10k", "+5VDO", "DO_FLT_I")
for i in range(1, 9):
    n = f"DO{i}"
    r("4.7k", n + "_I", n + "_G")
    add("D", "C15874", {1: n, 2: "GNDO"}, "SS310")
    c("10n/100V", n, "GNDO")
    r("10k/1206", n, n + "_L")
    led_g(n + "_L", "GNDO")
add("J", "C441179", seq([f"DO{i}" for i in range(1, 9)] + ["GNDO", "GNDO"]), "DO1-8, 0V, 0V")

block("Digital Outputs", "FAST OUTPUTS: CAMERA TRIGGER + STROBE (sink, 50 mA)")
for n in ("TRIG", "STB"):
    r("100", n + "_I", n + "_GT")
    r("10k", n + "_GT", "GNDO")
    add("Q", "C37130", {1: n + "_GT", 2: "GNDO", 3: n + "_D"}, "AO3422")
    r("4.7k/1206", "24VDO", n + "_D")
    add("F", "C7542924", {1: n + "_D", 2: n + "_T"}, "PTC 50mA")
    add("D", "C115251", {1: n + "_T", 2: "GNDO"}, "SMAJ33CA")
add("F", "C5373994", {1: "24VDO", 2: "24V_CAM"}, "PTC 200mA")
add("J", "C441184", seq(["24V_CAM", "TRIG_T", "STB_T", "GNDO"]), "24V, TRIG, STROBE, 0V")

# ---------------------------------------------------------------- P6 analog + relay
block("Analog + Relay", "4x ANALOG INPUT 0-10V / 4-20mA (jumper = current mode)")
for i in range(1, 5):
    n = f"AI{i}"
    add("D", "C115251", {1: n + "_T", 2: "GND"}, "SMAJ33CA")
    add("JP", "C32713268", {1: n + "_T", 2: n + "_SH"}, "4-20mA")
    r("499/2512", n + "_SH", "GND")
    r("24k", n + "_T", n + "_D")
    r("10k", n + "_D", "GND")
    c("100n", n + "_D")
    add("D", "C47546", {1: "GND", 2: "+3V3A", 3: n + "_D"}, "BAT54S")
    r("100", n + "_O", n + "_ADC")
    c("10n", n + "_ADC")
add(
    "U",
    "C7378",
    {
        1: "AI1_O", 2: "AI1_O", 3: "AI1_D", 4: "+3V3A", 5: "AI2_D", 6: "AI2_O", 7: "AI2_O",
        8: "AI3_O", 9: "AI3_O", 10: "AI3_D", 11: "GND", 12: "AI4_D", 13: "AI4_O", 14: "AI4_O",
    },
    "MCP6004",
)
c("100n", "+3V3A")

block("Analog + Relay", "2x ANALOG OUTPUT 0-10V (filtered PWM)")
r("1k/1206", "VIN", "+15VA")
add("D", "C2104", {1: "+15VA", 2: "GND"}, "BZT52C15")
c("10u/25V", "+15VA")
c("100n", "+15VA")
add(
    "U",
    "C1849421",
    {
        1: "AO1_O", 2: "AO1_FB", 3: "AO1_F2", 4: "GND", 5: "AO2_F2", 6: "AO2_FB", 7: "AO2_O",
        8: "+15VA",
    },
    "LM358BA",
)
for i in (1, 2):
    n = f"AO{i}"
    r("10k", n + "_PWM", n + "_F1")
    c("1u", n + "_F1")
    r("10k", n + "_F1", n + "_F2")
    c("1u", n + "_F2")
    r("10k", n + "_FB", "GND")
    r("20.5k", n + "_P", n + "_FB")
    r("100", n + "_O", n + "_P")
    add("D", "C113957", {1: n + "_P", 2: "GND"}, "SMAJ12A")
    add("F", "C7542924", {1: n + "_P", 2: n + "_T"}, "PTC 50mA")
add("F", "C5373994", {1: "VIN", 2: "24V_LOOP"}, "PTC 200mA")
add(
    "J",
    "C441179",
    seq(["24V_LOOP", "AI1_T", "AI2_T", "AI3_T", "AI4_T", "GND", "GND", "AO1_T", "AO2_T", "GND"]),
    "24V LOOP, AI1-4, 0V, 0V, AO1-2, 0V",
)

block("Analog + Relay", "RELAY OUTPUT: MACHINE ENABLE (30 VDC max on this board)")
add("K", "C165255", {1: "+5V", 6: "RLY_D", 2: "RLY_A", 3: "RLY_B"}, "HF46F-G 5V")
add("Q", "C20917", {1: "RELAY_G", 2: "GND", 3: "RLY_D"}, "AO3400A")
r("100", "RELAY", "RELAY_G")
r("10k", "RELAY_G", "GND")
add("D", "C8598", {1: "+5V", 2: "RLY_D"}, "B5819W")
r("1k", "+5V", "RLY_L")
led_g("RLY_L", "RLY_D")
add("J", "C441204", seq(["RLY_A", "RLY_B"]), "RELAY NO")

# ---------------------------------------------------------------- P7 fieldbus
block("Fieldbus", "2x ISOLATED RS485 (Modbus RTU)")
for i in (1, 2):
    n, g = f"RS{i}", f"GND_RS{i}"
    add(
        "U",
        "C7422574",
        {
            1: "+5V", 2: "GND", 3: n + "_RX", 4: n + "_DE", 5: n + "_DE", 6: n + "_TX", 7: "+3V3",
            8: "GND", 9: g, 10: n + "_ISO", 11: NC, 12: n + "_A", 13: n + "_B", 14: n + "_ISO",
            15: g, 16: n + "_ISO",
        },
        "CA-IS3092VW",
    )
    c("10u", "+5V")
    c("100n", "+5V")
    c("1u", "+3V3")
    c("10u", n + "_ISO", g)
    c("100n", n + "_ISO", g)
    c("1u", n + "_ISO", g)
    r("10k", "+3V3", n + "_RX")
    r("10k", n + "_DE", "GND")
    add("D", "C32677", {1: n + "_A", 2: n + "_B", 3: g}, "PSM712")
    add("JP", "C32713268", {1: n + "_A", 2: n + "_TERM"}, "120R TERM")
    r("120/1206", n + "_TERM", n + "_B")
    c("4.7n/2kV", g, "PE")
    r("1M 1206", g, "PE")
add(
    "J",
    "C441186",
    seq(["RS1_A", "RS1_B", "GND_RS1", "RS2_A", "RS2_B", "GND_RS2"]),
    "RS485: A1 B1 G1 A2 B2 G2",
)

block("Fieldbus", "ISOLATED CAN")
add(
    "U",
    "C5338808",
    {
        1: "+5V", 2: "GND", 3: "CAN_TX", 4: NC, 5: "CAN_RX", 6: NC, 7: "+3V3", 8: "GND",
        9: "GND_CAN", 10: "GND_CAN", 11: "CAN_ISO", 12: "CANL", 13: "CANH", 14: NC, 15: "GND_CAN",
        16: "CAN_ISO",
    },
    "CA-IS3062VW",
)
c("10u", "+5V")
c("100n", "+5V")
c("1u", "+3V3")
c("10u", "CAN_ISO", "GND_CAN")
c("100n", "CAN_ISO", "GND_CAN")
c("1u", "CAN_ISO", "GND_CAN")
r("10k", "+3V3", "CAN_TX")
add("D", "C284078", {1: "CANH", 2: "CANL", 3: "GND_CAN"}, "PESD2CAN")
add("JP", "C32713268", {1: "CANH", 2: "CAN_TERM"}, "120R TERM")
r("120/1206", "CAN_TERM", "CANL")
c("4.7n/2kV", "GND_CAN", "PE")
r("1M 1206", "GND_CAN", "PE")
add("J", "C441184", seq(["CANH", "CANL", "GND_CAN", "PE"]), "CAN: H L G PE")


# ---------------------------------------------------------------- checks
def check():
    errors = []
    nets = defaultdict(list)
    for ref, p in parts.items():
        for pin, net in p["pins"].items():
            if net is not NC:
                nets[net].append(f"{ref}.{pin}")
    for net, pins in sorted(nets.items()):
        if len(pins) < 2:
            errors.append(f"net with one pin: {net} ({pins[0]})")

    # Ground domains may only meet inside an isolator or across a Y-cap / 1M bleeder to PE.
    grounds = {"GND", "GNDO", "GND_RS1", "GND_RS2", "GND_CAN", "PE"} | {
        f"DI{i}_F" for i in range(1, 9)
    }
    isolators = {
        "ISO1212", "CA-IS3740LW", "CA-IS3741LW", "CA-IS3092VW", "CA-IS3062VW", "HR911105A"
    }
    parent = {n: n for n in nets}

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    for ref, p in parts.items():
        used = [n for n in p["pins"].values() if n is not NC]
        bridge = "PE" in used and p["value"] in ("1n/2kV", "4.7n/2kV", "1M 1206")
        relay = p["value"].startswith("HF46F")
        if ref[0] == "J" or p["value"] in isolators or bridge:
            continue
        groups = [["+5V", "RLY_D"], ["RLY_A", "RLY_B"]] if relay else [used]
        for g in groups:
            for n in g[1:]:
                parent[find(n)] = find(g[0])
    seen = defaultdict(set)
    for g in grounds:
        seen[find(g)].add(g)
    for s in seen.values():
        if len(s) > 1:
            # DI channels of one group legitimately share COM through the bridge rectifiers
            if all(x.startswith("DI") for x in s):
                continue
            errors.append(f"ground domains joined: {sorted(s)}")
    return errors, nets


if __name__ == "__main__":
    errors, nets = check()
    OUT.mkdir(exist_ok=True)
    (OUT / "design.json").write_text(
        json.dumps(dict(blocks=blocks, parts=parts), separators=(",", ":"))
    )
    bom = defaultdict(list)
    for ref, p in parts.items():
        bom[(p["code"], p["value"])].append(ref)
    with open(OUT / "bom.csv", "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["LCSC", "Value", "Qty", "Designators"])
        for (code, val), refs in sorted(bom.items()):
            out.writerow([code, val, len(refs), " ".join(refs)])
    pages = defaultdict(int)
    for p in parts.values():
        pages[blocks[p["block"]][0]] += 1
    codes = {p["code"] for p in parts.values()}
    print(f"{len(parts)} parts, {len(codes)} unique codes, {len(nets)} nets")
    print(dict(pages))
    for e in errors:
        print("ERROR", e)
    sys.exit(1 if errors else 0)
