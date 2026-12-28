# Ask the Car

A small test for a parked car with a Sensus head unit (IHU 3.2). It answers one question: **when the centre screen asks
the car for engine data, does the car answer?**

**Version 0.2.0 has not run in a car.**

## What is proven

0.1.0 ran in one car, several times on one day. The connection from the centre screen to `198.18.32.1:13400` opened, with no firewall rule
of ours needed, and the other side closed it within the same second, before it answered the request to be let in. The
car's gateway does the same to a second tester while a session is open, so this does not say whether the line was busy
or callers from inside are not wanted.

During one of these tries the gateway behind the OBD socket was asked for its state four times a second over a cable. It
said "free" all the time, so the question of the centre screen most likely never reached that gateway.

## Not proven

All of 0.2.0 was seen on a PC and in an ARM simulator only. Not known from a car: whether the gateway answers the
datagrams from the centre screen at all, whether the unit's firewall lets them out and the answers in, what it says
about being busy, and whether it ever answers a question.

The gateway says whether it has room, not who holds its line. In the unit's own code another program opens a
connection to the same address and port for workshop testers; whether the gateway counts it as a tester is not known.

## What it does

One tap:

1. It asks the module the head unit is wired to (`198.18.32.1`, port 13400) two standard questions by datagram that
   open no session: who are you (the answer says whether it has room for a tester) and how many lines are open. That
   answer also carries the chassis number: it is wiped unread, never logged, shown or stored.
2. If it says it is busy, the app looks again every 2 seconds for 10 seconds at the most. It goes on only after two
   answers in a row that say free, so that it does not slip in at the moment somebody else's line is being opened again.
   If the line stays busy, it does not connect at all. If nobody answers within 3 seconds, it connects anyway.
3. It opens a connection to the same address and port. If the unit's own firewall says no, it asks the firewall for a
   permit for that one address and that one port, and gives it back.
4. It asks to be let in, as a tester does. If the module closes the line before it answers, the app logs after how long
   and how, asks the gateway its state, waits 10 seconds, asks again and connects once more. Two connections at most.
5. It reads the speed. If the car moves, it stops there.
6. It reads engine speed, coolant, manifold pressure, hybrid battery charge and the 12 V supply.
7. For five seconds it reads speed and engine speed in turn, to see how many answers a second a dashboard could have.
8. It says goodbye and closes.

The screen says how far it came and why it ended. The log (folder `AskTheCar`) has the same with the raw numbers, the
gateway's state (the raw value of its busy byte, open and allowed lines) before the connection, right after it was
closed and 10 s later, and nothing that tells one car from another.

## What it cannot do

It only reads. The six values are a list that is fixed when the program is built, all from one address, with the one
service "read this value". There is no code in it to write, clear fault codes, change a session, unlock anything or go
around a refusal. If the module or the engine's computer says no, that is the answer.

The two datagram questions and these three messages are all it can send. It has no part that runs by itself, and it asks
nothing before the button is tapped.

## Before you tap

- Parked, ignition on, nothing plugged into the OBD port: the car talks to one tester at a time.
- **Remote start may stay off until the next drive.** Another owner saw that after a session over the OBD port that only
  read values. Whether this way does the same is not known.
- If the connection breaks without a goodbye, the car may refuse testers for about five minutes.
- If the screen freezes: unplug the iPhone, wait 2 minutes, then lock the car for 5 minutes.

## What the answers mean

| The screen says | It means |
|---|---|
| It answered | The way is open. The number of answers a second says what a dashboard could show |
| The line is taken | The gateway said busy and did not say free twice in a row, or said busy after it closed the line. It does not say who holds it |
| The line is free, but the car closed the conversation | It closed the line twice while it said it was free |
| The car did not say if the line is free | It closed the line twice and nobody answered the state question: neither can be told |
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
