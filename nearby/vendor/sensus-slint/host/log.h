/* SPDX-License-Identifier: MIT
 * log.c: the log, in the folder that the homebrew apps of a unit share. The same for every app here. */
#pragma once
#include <ihu/ihu.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Once, at the start. base: "\HDD3\Qt\0x000000B5\"; app: letters and digits, never to be changed; program: view, or held for guard.h */
void log_start(const wchar_t *base, const wchar_t *app, const wchar_t *program);
/* One line, from any thread; %d %u %x %s %%. Nothing private: other apps can read it and may send it on. */
void app_log(const wchar_t *format, ...);
void log_to_sticks(void);                                /* now */
void log_news(void);                                     /* every ten seconds: only if a stick is new or the log has grown */
void log_drop_held(void);
void log_urgent(const wchar_t *line);                    /* for crash.c: a whole line with its end, even if another thread never ends its own */
void crash_watch(const wchar_t *version);                /* crash.c, once, after log_start: from then on an error of the program is written down */
#ifdef __cplusplus
}
#endif
#define ihu_log app_log                                  /* the SDK's own knows neither runs nor a largest size */
