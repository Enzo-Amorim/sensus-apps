/* SPDX-License-Identifier: MIT
 * What host.cpp calls: the app's logic with the unit behind it. All on the GUI thread. */
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
void glue_start(void);                    /* once, after the log is open */
void glue_tick(void);                     /* every 20 ms: nothing to do in this app */
void glue_beat(int shown);                /* twice a second, and right after the app has come to the screen */
void glue_command(int what, int value);   /* what main.qml asks for: 1 ask the car now */
/* The state for main.qml as JSON, *n characters; 0 while it is the same as the last time. */
const wchar_t *glue_state(unsigned *n);
void glue_end(void);                      /* the unit closes the app */
#ifdef __cplusplus
}
#endif
