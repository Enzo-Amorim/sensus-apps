/* SPDX-License-Identifier: MIT
 * The way from an app to the module that the head unit is wired to: one address, one port, for as long as one
 * conversation lasts. Everything here is called on one thread. */
#pragma once
enum { WAY_AS_IT_IS, WAY_THIS_PROGRAM, WAY_ANY_PROGRAM, WAYS };      /* what the unit's firewall was asked for before the connection */
int door_open(int way);                               /* 0, or an error of the network (10013: the firewall says no) */
int door_send(const unsigned char *p, unsigned n);
int door_recv(unsigned char *p, unsigned room, unsigned ms);
int door_why(void);                                   /* after a failed send or recv: 0 closed cleanly, else the error */
int door_udp_send(const unsigned char *p, unsigned n);         /* one datagram to the same address and port: 1 if it went */
int door_udp_recv(unsigned char *p, unsigned room, unsigned ms);      /* one datagram; 0 none; -1 an error */
void door_udp_close(void);                            /* takes its permit back. Never while a connection is open */
void door_close(void);                                /* says goodbye, waits for the other side for half a second, and takes the permit back */
