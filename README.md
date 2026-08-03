# Wumpus World (4x4)

A playable desktop implementation of the classic AI textbook game — navigate
a 4x4 cave grid, avoid the pits and the Wumpus, grab the gold, and climb back
out to win. Built with Python and PyQt6.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![PyQt6](https://img.shields.io/badge/GUI-PyQt6-green)

## Features

- **4x4 randomly generated world** — pits, a Wumpus, and gold placed fresh
  every game.
- **Fog of war** — only cells you've actually visited reveal their percepts.
  Unvisited cells show `?` until the game ends, at which point the full map
  is revealed.
- **Percepts**: `B` (breeze — a pit is adjacent), `S` (stench — the Wumpus is
  adjacent), `~` (glitter — gold is on this tile), shown large and clearly on
  each cell.
- **Full action set**: move forward, turn left/right (90°), shoot your one
  arrow in a straight line, grab gold, and climb out at the entrance.
- **Scoring**: -1 per action, -10 for shooting, -1000 for dying (pit or
  Wumpus), +1000 for escaping with the gold.
- **Real-time move log** — every action and its result is logged live in the
  side panel as you play.
- **New Game** — instantly generates a brand new random world.
- **Save Steps** — exports the full move history, world seed, and final
  score to a timestamped JSON file for later review.
- Keyboard shortcuts for fast play (see below).

## Requirements

- Python 3.10+
- [PyQt6](https://pypi.org/project/PyQt6/)

```bash
pip install PyQt6
```

## Running

```bash
python wumpus_world.py
```

## How to play

You start in the bottom-left corner of the cave (0,0), facing east. The cave
contains:

- **Pits** — step into one and you fall to your death.
- **The Wumpus** — a monster that will eat you if you walk into its cell (or
  you can shoot it with your one arrow if you're lined up with it).
- **Gold** — grab it, then climb back out at (0,0) to win.

Adjacent cells warn you before you step in them: a **breeze** means a pit is
next door, a **stench** means the Wumpus is next door. Use those clues to
plot a safe route.

### Controls

| Action | Button | Keyboard |
|---|---|---|
| Move forward | ↑ Move Forward | `↑` |
| Turn left (90°) | ↶ Turn Left | `←` |
| Turn right (90°) | ↷ Turn Right | `→` |
| Shoot arrow | 🏹 Shoot Arrow | `Space` |
| Grab gold | 💰 Grab Gold | `G` |
| Climb out (win/exit) | 🚪 Climb Out | `C` |
| New game | 🆕 New Game | `N` |
| Save move log | 💾 Save Steps | — |

## Saved logs

Clicking **Save Steps** writes a JSON file to `saves/` containing:

- the world's random seed (so the exact layout can be reconstructed)
- every action taken, in order, with its result
- final score and win/loss outcome

## License

MIT
