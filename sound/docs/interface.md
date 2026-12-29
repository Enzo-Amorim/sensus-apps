# Sound: how the logic, the host and the screen talk

State, one JSON line from host/glue.c to QML (`stateJson`), sent when it changes:
{"v":1,"ready":1,"busy":0,"job":0,"end":1,"bands":5,"preset":0,"first":1,"moved":0,"level":[0,0,0,0,0,0,0,0,0],"begin":[9 numbers],"own":[[9 numbers],[],[]],"build":1}
- ready 1: the saved file was read. job: 0 read, 1 try, 2 set (enum snd_job of the last or running job). end: enum snd_end (0 while none ran). bands 0 = not known yet.
- first 1: `begin` holds the values from before this app changed anything. moved 1: the one-step try worked once in this car (kept in the file).
- own: three places; [] = empty; else `bands` numbers.
- boost: the step that is on. toned 1: `plain` holds bass and subwoofer without the boost (kept in the file). toneread 1: `tone` was read since the start. deaf: bit 0 the bass, bit 1 the subwoofer does nothing in this car. job 3 reads them, 4 is the boost.
Commands, `command(what, value)`:
1 READ   2 TRY   3 SET (send the wish)   4 BACK (wish = begin, then set)   5 WISH band: value = band * 64 + level + 12, band from 0
6 KEEP own place `value` (0 to 2) = the present wish   7 USE own place `value` (wish = that place, then set)
8 TONE: only reads bass and subwoofer   9 BOOST: value = the step, 0 off, 1 low, 2 medium, 3 high
A command while busy is dropped, except 5. 9 with a step does nothing while moved is 0. 4 switches the boost off first. 3 and 7 do nothing while moved is 0. 4 works whenever first is 1: after a try that failed the way back is needed most.
File: `data/sound.txt` in the app's own data folder, text, one line per thing: `v 1`, `bands n`, `moved 0|1`, `tone step bass subwoofer` (from the first boost on; the two values without it), `begin ...`, `own0 ...`, `own1 ...`, `own2 ...`. Written to a second name, then renamed. A line that cannot be read counts as missing.
