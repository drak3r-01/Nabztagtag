/* The smallest network stack the rescue needs: ARP, DHCP, one HTTP GET over
 * TCP, and the other side of both for the setup page. TCP: One connection, data accepted in order only. Frames are what the Wi-Fi
 * driver exchanges: an LLC/SNAP header (8 bytes, ending in the EtherType) and
 * the packet. */
#ifndef NET_H
#define NET_H
#include <stdint.h>
#include "portal.h"

typedef void (*net_send_fn)(const uint8_t dst[6], const uint8_t *frame, uint32_t len);

/* seed: any value that differs between boots (ports, sequence numbers) */
void net_init(const uint8_t mac[6], net_send_fn send, uint32_t seed);
void net_input(const uint8_t *frame, uint32_t len, const uint8_t src[6], uint32_t now_ms);
void net_poll(uint32_t now_ms); /* at least every 100 ms */
uint32_t net_ip(void);          /* 0 until DHCP has answered */
/* instead of DHCP, right after net_init */
void net_static(uint32_t ip, uint32_t mask, uint32_t gw);

/* Fetches http://server:port/path into body. path starts with '/'. */
void net_get(uint32_t server, uint16_t port, const char *path,
             uint8_t *body, uint32_t cap);
/* 0: in progress, 1: done (*len bytes), -1: failed */
int net_get_result(uint32_t *len);

/* The setup page, on a network of our own: we are 192.168.1.1, hand out
 * 192.168.1.2 and answer HTTP. buf (cap bytes) holds a request being received.
 * Call after net_init. */
void net_portal(uint8_t *buf, uint32_t cap);
/* 1 once the form has been accepted */
int net_portal_result(struct settings *s);
#endif
