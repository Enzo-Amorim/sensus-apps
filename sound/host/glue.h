/* SPDX-License-Identifier: MIT
 * What host.cpp calls: the app's logic with the unit behind it. All on the GUI thread. */
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
void glue_start(const wchar_t *base);     /* once, after the log is open; base: the app's folder, with "\" at the end. Only reads the app's file */
void glue_tick(void);                     /* every 20 ms: nothing to do in this app */
void glue_beat(int shown);                /* twice a second, and right after the app has come to the screen */
void glue_command(int what, int value);   /* what main.qml asks for: 1 read, 2 try, 3 set, 4 back, 5 wish, 6 keep, 7 use */
/* The state for main.qml as JSON, *n characters; 0 while it is the same as the last time. */
const wchar_t *glue_state(unsigned *n);
void glue_end(void);                      /* the unit closes the app: waits until the bands are back, six seconds at the most */
#ifdef __cplusplus
}
#endif
