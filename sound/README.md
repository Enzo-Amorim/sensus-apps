# Sound

An equalizer with presets for a Volvo with a Sensus head unit (IHU 3.2). It moves the same bands as the unit's own Sound
menu, in the car's own amplifier: five bands, or nine with the bigger one. Pick a preset, drag a handle, keep three sounds
of your own, and go back to the sound you had before with one tap.

**Beta. It has run in one parked car, once (0.1.0-beta, 28 Dec 2026), and got stuck after its first change. 0.1.1-beta is
the repair and has not run in a car.**

## What is proven

In one car (S60 2020, IHU 3.2, Harman Kardon, five bands), as its owner told it, the log is not read yet: the app reads the
bands, and one change went through. After it the car was on none of its presets, its own equalizer page was empty, and 0.1.0
refused every further change. Personalizado (Custom) in the car's page brought the owner's sound back.

On a PC only:

- The program for the unit runs in an ARM simulator with a make-believe car behind it: reading, the one-step try, setting
  five and nine bands, the way back, and every refusal and fault we could think of (`tests/sim.py`).
- It can send three kinds of message and no other. Two separate locks check that, and both are tested with every message
  they could be given.
- The program holds no function that could write into another program (`tests/test_host.py` reads the built file).

From reading the unit's own programs, not from a car: the form of the messages, where the unit keeps the values that
come back, and that the unit's own menu does it this way.

## Not proven

Everything that needs a car:

- that you hear it: nobody has said yet that the sound itself changed,
- that one change after the other works (the repair in 0.1.1),
- what the car does with such a sound when it is switched off and on again,
- which of the two known builds of that program a car runs, and whether other cars have others,
- how many decibels one step is, and whether the sound of CarPlay goes through the same bands,
- that the unit gives the app the time to put the bands back when it closes it in the middle of a try.

## What it does

1. **It starts and does nothing.** It reads its own file. Nothing is sent and nothing is looked at before you tap.
2. **Read my sound.** It asks the car for its sound settings and its equalizer (two messages that change nothing), and
   reads the answer from the memory of the unit's Player program. It only looks: it cannot change a byte there. First it
   checks that this Player is one of the two builds it knows. If anything is different, it stops and sends nothing.
3. **Try one step.** It writes your present bands to its file, moves the first band one step, looks whether the car has
   it, moves it back, and looks again. Presets open only after this has worked once.
4. **Presets, handles, My 1 to My 3.** It moves the bands that differ, one after the other, about eight a second, and looks
   whether the car has them. If the car shows something else, it puts the bands back.
5. **Your old sound.** The bands from before this app changed anything. They are written down once and never overwritten,
   and the way back is open even when the try did not work.

If the unit closes the app in the middle of a try or a preset, it puts the bands back first. That takes a second or two.

## What it cannot do

It does not reset the sound, change the car's own preset, the volume, the balance or the sound stage, and it never goes
outside the range of the car's menu (12 steps down to 12 steps up). If the car is on one of its own presets (Warm and the
like), the app says so and changes nothing: choose Custom in the car's menu first. While a sound of this app is on, the car's
own equalizer page is empty; Custom (Personalizado) there brings the car's sound back. It has no part that runs by itself and no network.

## Before the first try

- Parked, music on, volume low.
- Take a photo of the equalizer in the car's own Sound menu. If all else fails, set it there again.
- Tap Read, then Try one step. Then look at the car's own menu: it must show what it showed before.
- Save the log with Logs to USB (folder `Sound`). It has every message as it was sent and every value that was read, and
  nothing that tells one car from another.

If something goes wrong: do not open the app again. Save the logs with Logs to USB first, then set the bands in the car's
own menu, and only then remove the app in Homebrew.
The first values stand in `data\sound.txt` in the app's folder, in the line `begin`; removing the app deletes that file.

## Build

    make test                      # the logic, chance, the host's files, the screens
    make unit                      # the ARM program (clang, lld)
    make sim                       # what the program can call, and the program in the ARM simulator with a make-believe car
    make package                   # folder, zip and repository files under build/package, and dist/

| Folder | What |
|---|---|
| `core/` | the logic: the three messages, the order of things, the way back |
| `host/player.c` | the only file that looks into another program |
| `host/send.c` | the only file that sends |
| `host/glue.c` | the second thread, the app's file, what the screen is told |
| `qml/` | the screens |

MIT, see [LICENSE](LICENSE) and [THIRD-PARTY.md](THIRD-PARTY.md). Not affiliated with Volvo Cars or Harman.
