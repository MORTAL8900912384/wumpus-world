"""
4x4 Wumpus World - playable GUI game (PyQt6)

Classic AI textbook game. Navigate a 4x4 cave grid, avoid pits and the
Wumpus, find the gold, and climb back out of the cave to win.

Run:
    python wumpus_world.py
"""
import json
import random
import sys
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

GRID_SIZE = 4
SAVE_DIR = Path(__file__).parent / "saves"

# Facing directions, ordered counter-clockwise (matches classic Wumpus World
# convention: turning left increases the index, turning right decreases it).
DIRS = ["EAST", "NORTH", "WEST", "SOUTH"]
DIR_VECTORS = {
    "EAST": (1, 0),
    "NORTH": (0, 1),
    "WEST": (-1, 0),
    "SOUTH": (0, -1),
}
DIR_ARROWS = {"EAST": "▶", "NORTH": "▲", "WEST": "◀", "SOUTH": "▼"}

PIT_PROB = 0.2

SCORE_STEP = -1
SCORE_SHOOT = -10
SCORE_DEATH = -1000
SCORE_GOLD = 1000
SCORE_CLIMB_EMPTY = 0


def neighbors(x, y):
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < GRID_SIZE and 0 <= ny < GRID_SIZE:
            yield nx, ny


class World:
    """Holds the hidden ground-truth layout of one Wumpus World map."""

    def __init__(self, seed=None):
        self.seed = seed if seed is not None else random.randrange(1_000_000_000)
        rng = random.Random(self.seed)

        self.pits = set()
        while True:
            self.pits = {
                (x, y)
                for x in range(GRID_SIZE)
                for y in range(GRID_SIZE)
                if (x, y) != (0, 0) and rng.random() < PIT_PROB
            }
            # Never let a pit block the only exit tiles from the start.
            if (1, 0) not in self.pits or (0, 1) not in self.pits:
                break

        free_cells = [
            (x, y)
            for x in range(GRID_SIZE)
            for y in range(GRID_SIZE)
            if (x, y) != (0, 0) and (x, y) not in self.pits
        ]
        self.wumpus = rng.choice(free_cells)

        gold_choices = [c for c in free_cells if c != self.wumpus]
        self.gold = rng.choice(gold_choices)

    def is_pit(self, pos):
        return pos in self.pits

    def is_wumpus(self, pos):
        return pos == self.wumpus


class GameState:
    """Mutable state of one in-progress game session."""

    def __init__(self, world: World):
        self.world = world
        self.agent_pos = (0, 0)
        self.agent_dir = "EAST"
        self.has_arrow = True
        self.wumpus_alive = True
        self.has_gold = False
        self.alive = True
        self.game_over = False
        self.won = False
        self.score = 0
        self.step_count = 0
        self.visited = {(0, 0)}
        self.history = []  # list of {step, action, detail}

    def percepts_at(self, pos):
        breeze = any(self.world.is_pit(n) for n in neighbors(*pos))
        stench = any(self.world.is_wumpus(n) for n in neighbors(*pos))
        glitter = pos == self.world.gold and not self.has_gold
        return {"breeze": breeze, "stench": stench, "glitter": glitter}

    def log(self, action, detail):
        self.step_count += 1
        self.history.append({"step": self.step_count, "action": action, "detail": detail})

    def turn_left(self):
        idx = DIRS.index(self.agent_dir)
        self.agent_dir = DIRS[(idx + 1) % 4]
        self.score += SCORE_STEP
        self.log("TURN_LEFT", f"Now facing {self.agent_dir}.")

    def turn_right(self):
        idx = DIRS.index(self.agent_dir)
        self.agent_dir = DIRS[(idx - 1) % 4]
        self.score += SCORE_STEP
        self.log("TURN_RIGHT", f"Now facing {self.agent_dir}.")

    def move_forward(self):
        dx, dy = DIR_VECTORS[self.agent_dir]
        x, y = self.agent_pos
        nx, ny = x + dx, y + dy
        self.score += SCORE_STEP

        if not (0 <= nx < GRID_SIZE and 0 <= ny < GRID_SIZE):
            self.log("MOVE_FORWARD", "Bump! Wall blocks the way.")
            return "bump"

        self.agent_pos = (nx, ny)
        self.visited.add(self.agent_pos)

        if self.world.is_pit(self.agent_pos):
            self.alive = False
            self.game_over = True
            self.won = False
            self.score += SCORE_DEATH
            self.log("MOVE_FORWARD", "Fell into a pit! You died.")
            return "pit"

        if self.wumpus_alive and self.world.is_wumpus(self.agent_pos):
            self.alive = False
            self.game_over = True
            self.won = False
            self.score += SCORE_DEATH
            self.log("MOVE_FORWARD", "Eaten by the Wumpus! You died.")
            return "wumpus"

        self.log("MOVE_FORWARD", f"Moved to {self.agent_pos}.")
        return "ok"

    def shoot_arrow(self):
        if not self.has_arrow:
            self.log("SHOOT", "No arrow left.")
            return "no_arrow"

        self.has_arrow = False
        self.score += SCORE_SHOOT
        dx, dy = DIR_VECTORS[self.agent_dir]
        x, y = self.agent_pos
        hit = False
        while True:
            x, y = x + dx, y + dy
            if not (0 <= x < GRID_SIZE and 0 <= y < GRID_SIZE):
                break
            if (x, y) == self.world.wumpus:
                hit = True
                break

        if hit and self.wumpus_alive:
            self.wumpus_alive = False
            self.log("SHOOT", "You hear a horrible scream! The Wumpus is dead.")
            return "hit"

        self.log("SHOOT", "The arrow flies into the darkness. You missed.")
        return "miss"

    def grab_gold(self):
        self.score += SCORE_STEP
        if self.agent_pos == self.world.gold and not self.has_gold:
            self.has_gold = True
            self.log("GRAB", "Gold grabbed!")
            return "grabbed"
        self.log("GRAB", "There is nothing to grab here.")
        return "nothing"

    def climb_out(self):
        self.score += SCORE_STEP
        if self.agent_pos != (0, 0):
            self.log("CLIMB", "Can only climb out at the cave entrance (0,0).")
            return "not_entrance"

        self.game_over = True
        if self.has_gold:
            self.won = True
            self.score += SCORE_GOLD
            self.log("CLIMB", "Climbed out with the gold. YOU WIN!")
            return "win"

        self.won = False
        self.score += SCORE_CLIMB_EMPTY
        self.log("CLIMB", "Climbed out empty-handed. Game over.")
        return "empty"


class CellWidget(QFrame):
    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.Shape.Box)
        self.setLineWidth(1)
        self.setMinimumSize(90, 90)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)

        self.top_label = QLabel("")
        self.top_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.top_label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        self.top_label.setStyleSheet("color: #ffd54a;")

        self.main_label = QLabel("")
        self.main_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.main_label.setFont(QFont("Segoe UI", 20))

        self.bottom_label = QLabel("")
        self.bottom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.bottom_label.setFont(QFont("Segoe UI", 9))

        layout.addWidget(self.top_label)
        layout.addWidget(self.main_label)
        layout.addWidget(self.bottom_label)

    def set_content(self, top, main, bottom, bg):
        self.top_label.setText(top)
        self.main_label.setText(main)
        self.bottom_label.setText(bottom)
        self.setStyleSheet(f"background-color: {bg}; border: 1px solid #555;")


class WumpusWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Wumpus World - 4x4")
        self.state: GameState = GameState(World())
        self.logged_steps = 0

        self._build_ui()
        self._wire_shortcuts()
        self.refresh()

    # ---------------------------------------------------------- UI setup --
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)

        # --- grid ---
        grid_frame = QWidget()
        self.grid_layout = QGridLayout(grid_frame)
        self.grid_layout.setSpacing(4)
        self.cells = {}
        for y in range(GRID_SIZE - 1, -1, -1):  # row 0 (north) at top
            for x in range(GRID_SIZE):
                cell = CellWidget()
                self.grid_layout.addWidget(cell, GRID_SIZE - 1 - y, x)
                self.cells[(x, y)] = cell
        root.addWidget(grid_frame, stretch=3)

        # --- side panel ---
        side = QVBoxLayout()
        root.addLayout(side, stretch=2)

        self.status_label = QLabel()
        self.status_label.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.status_label.setWordWrap(True)
        side.addWidget(self.status_label)

        btn_grid = QGridLayout()
        self.btn_forward = QPushButton("↑ Move Forward")
        self.btn_left = QPushButton("↶ Turn Left")
        self.btn_right = QPushButton("↷ Turn Right")
        self.btn_shoot = QPushButton("\U0001F3F9 Shoot Arrow")
        self.btn_grab = QPushButton("\U0001F4B0 Grab Gold")
        self.btn_climb = QPushButton("\U0001F6AA Climb Out")

        for b in (self.btn_forward, self.btn_left, self.btn_right,
                   self.btn_shoot, self.btn_grab, self.btn_climb):
            b.setMinimumHeight(36)

        btn_grid.addWidget(self.btn_forward, 0, 0, 1, 2)
        btn_grid.addWidget(self.btn_left, 1, 0)
        btn_grid.addWidget(self.btn_right, 1, 1)
        btn_grid.addWidget(self.btn_grab, 2, 0)
        btn_grid.addWidget(self.btn_shoot, 2, 1)
        btn_grid.addWidget(self.btn_climb, 3, 0, 1, 2)
        side.addLayout(btn_grid)

        self.btn_forward.clicked.connect(self.on_move_forward)
        self.btn_left.clicked.connect(self.on_turn_left)
        self.btn_right.clicked.connect(self.on_turn_right)
        self.btn_shoot.clicked.connect(self.on_shoot)
        self.btn_grab.clicked.connect(self.on_grab)
        self.btn_climb.clicked.connect(self.on_climb)

        side.addWidget(QLabel("Move log:"))
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        side.addWidget(self.log_box, stretch=1)

        bottom_btns = QHBoxLayout()
        self.btn_new_game = QPushButton("\U0001F195 New Game")
        self.btn_save_log = QPushButton("\U0001F4BE Save Steps")
        bottom_btns.addWidget(self.btn_new_game)
        bottom_btns.addWidget(self.btn_save_log)
        side.addLayout(bottom_btns)

        self.btn_new_game.clicked.connect(self.on_new_game)
        self.btn_save_log.clicked.connect(self.on_save_log)

        legend = QLabel(
            "Legend: \U0001F9CD agent  \U0001F573️ pit  \U0001F479 wumpus  "
            "\U0001F4B0 gold  B=breeze  S=stench  ~=glitter"
        )
        legend.setWordWrap(True)
        legend.setStyleSheet("color: gray;")
        side.addWidget(legend)

        self.resize(900, 620)

    def _wire_shortcuts(self):
        QShortcut(QKeySequence(Qt.Key.Key_Up), self, activated=self.on_move_forward)
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, activated=self.on_turn_left)
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, activated=self.on_turn_right)
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, activated=self.on_shoot)
        QShortcut(QKeySequence(Qt.Key.Key_G), self, activated=self.on_grab)
        QShortcut(QKeySequence(Qt.Key.Key_C), self, activated=self.on_climb)
        QShortcut(QKeySequence(Qt.Key.Key_N), self, activated=self.on_new_game)

    # ------------------------------------------------------------ actions --
    def _after_action(self):
        self.refresh()
        while self.logged_steps < len(self.state.history):
            entry = self.state.history[self.logged_steps]
            self.log_box.append(f"[{entry['step']}] {entry['action']}: {entry['detail']}")
            self.logged_steps += 1
        if self.state.game_over:
            self._show_game_over()

    def on_move_forward(self):
        if self.state.game_over:
            return
        self.state.move_forward()
        self._after_action()

    def on_turn_left(self):
        if self.state.game_over:
            return
        self.state.turn_left()
        self._after_action()

    def on_turn_right(self):
        if self.state.game_over:
            return
        self.state.turn_right()
        self._after_action()

    def on_shoot(self):
        if self.state.game_over:
            return
        self.state.shoot_arrow()
        self._after_action()

    def on_grab(self):
        if self.state.game_over:
            return
        self.state.grab_gold()
        self._after_action()

    def on_climb(self):
        if self.state.game_over:
            return
        self.state.climb_out()
        self._after_action()

    def on_new_game(self):
        self.state = GameState(World())
        self.logged_steps = 0
        self.log_box.clear()
        self.refresh()

    def on_save_log(self):
        SAVE_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = SAVE_DIR / f"wumpus_log_{ts}.json"
        data = {
            "timestamp": ts,
            "world_seed": self.state.world.seed,
            "final_score": self.state.score,
            "steps_taken": self.state.step_count,
            "won": self.state.won,
            "game_over": self.state.game_over,
            "history": self.state.history,
        }
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        QMessageBox.information(self, "Saved", f"Steps saved to:\n{path}")

    # ------------------------------------------------------------ render --
    def _show_game_over(self):
        if self.state.won:
            QMessageBox.information(
                self, "You Win!",
                f"You escaped the cave with the gold!\nFinal score: {self.state.score}"
            )
        else:
            QMessageBox.warning(
                self, "Game Over",
                f"{self.state.history[-1]['detail']}\nFinal score: {self.state.score}"
            )

    def refresh(self):
        s = self.state
        for pos, cell in self.cells.items():
            visited = pos in s.visited or s.game_over
            is_agent = pos == s.agent_pos

            top, main, bottom, bg = "", "", "", "#2b2b2b"

            if visited:
                bg = "#3a3a3a"
                if s.game_over:
                    if s.world.is_pit(pos):
                        main = "\U0001F573️"
                        bg = "#5a1f1f"
                    if s.world.is_wumpus(pos):
                        main = "\U0001F479" if s.wumpus_alive else "\U0001F480"
                        bg = "#5a1f1f"
                    if pos == s.world.gold and not s.has_gold:
                        main = (main + " \U0001F4B0") if main else "\U0001F4B0"
                if pos in s.visited:
                    p = s.percepts_at(pos)
                    tags = []
                    if p["breeze"]:
                        tags.append("B")
                    if p["stench"]:
                        tags.append("S")
                    if p["glitter"]:
                        tags.append("~")
                    top = " ".join(tags)
            else:
                bg = "#202020"
                main = "?"

            if is_agent:
                bg = "#1f4a1f" if s.alive else "#5a1f1f"
                bottom = DIR_ARROWS[s.agent_dir] + " agent"

            cell.set_content(top, main, bottom, bg)

        status = (
            f"Position: {s.agent_pos}   Facing: {s.agent_dir}\n"
            f"Score: {s.score}   Steps: {s.step_count}\n"
            f"Arrow: {'yes' if s.has_arrow else 'used'}   "
            f"Wumpus: {'alive' if s.wumpus_alive else 'dead'}   "
            f"Gold: {'carried' if s.has_gold else 'not carried'}"
        )
        if s.game_over:
            status += "\n" + ("RESULT: YOU WIN!" if s.won else "RESULT: GAME OVER")
        self.status_label.setText(status)

        can_act = not s.game_over
        self.btn_forward.setEnabled(can_act)
        self.btn_left.setEnabled(can_act)
        self.btn_right.setEnabled(can_act)
        self.btn_grab.setEnabled(can_act)
        self.btn_shoot.setEnabled(can_act and s.has_arrow)
        self.btn_climb.setEnabled(can_act)


def main():
    app = QApplication(sys.argv)
    window = WumpusWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
