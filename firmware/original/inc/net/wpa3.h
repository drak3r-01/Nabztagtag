/* WPA3 personal (SAE) and protected management frames, station side. Built with
 * -DWPA3: the application has it, the rescue has no room for it. */
#ifndef WPA3_H
#define WPA3_H
#include <stdint.h>

#define WPA3_AKM_SAE  0x08
#define WPA3_F_SAE    1 /* what a scan saw of an access point */
#define WPA3_F_PSK    2
#define WPA3_F_H2E    4

extern uint8_t ieee80211_sae_active; /* this association is WPA3 */
extern uint8_t ieee80211_sae_h2e;

/* the passphrase, up to 64 bytes: SAE cannot start from the PMK */
void ieee80211_sae_password(const uint8_t *password);
void wpa3_seen(const uint8_t *bssid, uint8_t flags);
int wpa3_begin(void);       /* 1 if it took over the authentication */
void wpa3_input_auth(uint16_t seq, uint16_t status, const uint8_t *body, uint32_t length);
void wpa3_poll(void);       /* main loop: the arithmetic takes seconds */
void wpa3_connected(void);
void wpa3_reset(void);
void wpa3_install_igtk(const uint8_t *kde, uint32_t length);
int wpa3_mgmt_ok(const uint8_t *frame, uint32_t length); /* may it disconnect us? */

/* in ieee80211.c */
int ieee80211_send_sae(uint16_t seq, uint16_t status, const uint8_t *body, uint32_t length);
void ieee80211_associate(void);
#endif
