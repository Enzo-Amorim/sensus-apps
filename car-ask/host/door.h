/* SPDX-License-Identifier: MIT
 * The way from an app to the module that the head unit is wired to: one address, one port, for as long as one
 * conversation lasts. Everything here is called on one thread. */
#pragma once
enum { WAY_AS_IT_IS, WAY_THIS_PROGRAM, WAY_ANY_PROGRAM, WAYS };      /* what the unit's firewall was asked for before the connection */
int door_open(int way);                               /* 0, or an error of the network (10013: the firewall says no) */
int door_send(const unsigned char *p, unsigned n);
int door_recv(unsigned char *p, unsigned room, unsigned ms);
void door_close(void);                                /* says goodbye, waits for the other side for half a second, and takes the permit back */
