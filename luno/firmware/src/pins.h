// Le brochage. Le schéma de câblage dit la même chose : changer les deux ensemble.
#pragma once
#include <Arduino.h>

namespace pins {
// Moteurs 28BYJ-48, par leurs cartes ULN2003 (IN1 à IN4)
const int LEFT_EAR[4] = {4, 5, 6, 7};
const int RIGHT_EAR[4] = {15, 16, 17, 18};
// Capteurs d'angle AS5600 : tous deux à l'adresse 0x36, donc un bus chacun
const int SDA_LEFT = 1, SCL_LEFT = 2;    // et le lecteur de puces, et les extensions
const int SDA_RIGHT = 42, SCL_RIGHT = 41;
const int LEDS = 48;                     // ruban WS2812B, par le 74AHCT125
const int TOUCH = 38;                    // TTP223, sous le crâne
// Haut-parleur : MAX98357A
const int AMP_BCLK = 40, AMP_LRC = 39, AMP_DIN = 47;
// Micro : INMP441
const int MIC_SCK = 14, MIC_WS = 21, MIC_SD = 3;
// Écrans : GC9A01 ou ST7789
const int LCD_SCLK = 12, LCD_MOSI = 11, LCD_DC = 46, LCD_CS_LEFT = 10, LCD_CS_RIGHT = 9, LCD_LIGHT = 8;
const int PRESENCE = 13;                 // sortie OUT du LD2410C
// Libres : 43 et 44 (la prise USB « UART » s'en sert), 0, 45, 19 et 20 (la prise « USB »).
// 46 doit rester basse pour flasher : n'y brancher qu'une entrée, comme DC.
}  // namespace pins
