# Ask the Car

A small test for a parked car with a Sensus head unit (IHU 3.2). It answers one question: **when the centre screen asks
the car for engine data, does the car answer?**

**Not run in a car yet.** Everything below was seen on a PC and in an ARM simulator only.

## What it does

One tap, about ten seconds:

1. It opens a connection to the module the head unit is wired to (`198.18.32.1`, port 13400, the standard door for
   diagnostics over the network). If the unit's own firewall says no, it asks the firewall for a permit for that one
   address and that one port, and gives it back at the end.
2. It asks to be let in, as a tester does.
3. It reads the speed. If the car moves, it stops there.
4. It reads engine speed, coolant, manifold pressure, hybrid battery charge and the 12 V supply.
5. For five seconds it reads speed and engine speed in turn, to see how many answers a second a dashboard could have.
6. It says goodbye and closes.

The screen says how far it came and why it ended. The log (folder `AskTheCar`) has the same with the raw numbers, and
nothing that tells one car from another.

## What it cannot do

It only reads. The six values are a list that is fixed when the program is built, all from one address, with the one
service "read this value". There is no code in it to write, clear fault codes, change a session, unlock anything or go
around a refusal. If the module or the engine's computer says no, that is the answer.

It has no part that runs by itself, and it asks nothing before the button is tapped.

## Before you tap

- Parked, ignition on, nothing plugged into the OBD port: the car talks to one tester at a time.
- **Remote start may stay off until the next drive.** Another owner saw that after a session over the OBD port that only
  read values. Whether this way does the same is not known.
- If the connection breaks without a goodbye, the car may refuse testers for about five minutes.

## What the answers mean

| The screen says | It means |
|---|---|
| It answers | The way is open. The number of answers a second says what a dashboard could show |
| this door is shut (10061) | The module is there and does not take testers from this side |
| does not answer at this door (10060) | Nothing came back at all |
| does not accept a question from the centre screen | It speaks, and refuses this tester |
| does not pass the question on | It lets us in and keeps the engine to itself |
| answers, and says no | The engine's computer was reached and refuses |

## Build

    make test                      # the conversation against a hostile make-believe car, chance, the screens
    make unit                      # the ARM program (clang, lld)
    make sim                       # that program in the ARM simulator, with a make-believe car behind it
    make package                   # folder, zip and repository files under build/package

MIT, see [LICENSE](LICENSE) and [THIRD-PARTY.md](THIRD-PARTY.md). Not affiliated with Volvo Cars.
