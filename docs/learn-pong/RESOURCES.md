# Game Programming Resources

## Knowledge

- [Book chapter: "Game Loop" in _Game Programming Patterns_ by Robert Nystrom](https://gameprogrammingpatterns.com/game-loop.html)
  Free online. The clearest explanation of the loop, variable vs fixed time steps, and why. Use for: lesson 1 (loop, dt), lesson 4 (sub-steps).
- [Book chapter: "State" in _Game Programming Patterns_ by Robert Nystrom](https://gameprogrammingpatterns.com/state.html)
  Finite state machines for games, from tangled flags to an enum to state classes. Use for: lesson 2 (Pong's READY/PLAY/POINT/PAUSED/OVER).
- [Article: "Fix Your Timestep!" by Glenn Fiedler (Gaffer On Games, 2004)](https://gafferongames.com/post/fix_your_timestep/)
  The classic article on dt, the accumulator and the "spiral of death". Its final loop caps frame time like Pong caps dt. Use for: lesson 1 aside, lesson 4.
- [Docs: MicroPython `framebuf`](https://docs.micropython.org/en/latest/library/framebuf.html)
  Official docs for the drawing primitives Pong uses (`fill`, `ellipse`, `poly`, `hline`, `text`). Use for: lesson 3 (polygons from tables), lesson 8 (drawing).
- [Docs: MicroPython `time` (`ticks_ms`, `ticks_diff`)](https://docs.micropython.org/en/latest/library/time.html)
  How the main loop measures dt. Use for: lesson 1.

## Wisdom (Communities)

- [r/gamedev](https://www.reddit.com/r/gamedev/)
  Large, active game-development community. Use for: design questions ("how do you make a CPU opponent feel fair?"), showing off a finished game.
- [MicroPython GitHub Discussions](https://github.com/orgs/micropython/discussions)
  Where the MicroPython maintainers and users answer questions. Use for: Pico performance, framebuf, timing questions.

## Gaps
- A gentle, visual refresher on sin/cos and vectors for lessons 3–6 (look for one before lesson 3).
- A good source on designing beatable AI opponents (lesson 7).
