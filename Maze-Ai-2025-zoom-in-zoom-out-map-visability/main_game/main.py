from path_finding import PathFinder
from maze_generator import MazeGenerator
from game_objects import GameObjects
from config import GameConfig
from renderer import MazeRenderer
from tkinter import ttk
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
import os
import time

# --- Safe paths ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")


class HardMazeGame:
    def __init__(self, width=35, height=35):
        # Core game properties
        self.width = width
        self.height = height
        self.cell_size = GameConfig.CELL_SIZE

        # Modules
        self.maze_generator = MazeGenerator(width, height)
        self.path_finder = PathFinder()
        self.game_objects = GameObjects(width, height)

        # State
        self.maze = []
        self.game_running = False   # replaces start_time usage for timer
        self.moves_count = 0
        self.max_moves = None
        self._modal_open = False  # prevent popup spam

        # Main window
        self.root = tk.Tk()
        self.root.title("HARD Maze Game - Survival Mode with Dynamic Zoom")

        # Optional app icon from galaxy.png if available
        galaxy_icon_path = os.path.join(ASSETS_DIR, "galaxy.png")
        try:
            if os.path.exists(galaxy_icon_path):
                _ico_img = ImageTk.PhotoImage(Image.open(galaxy_icon_path))
                self.root.iconphoto(True, _ico_img)
                self._ico_ref = _ico_img  # keep ref
        except Exception:
            pass

        # Start maximized where supported
        try:
            self.root.state("zoomed")
        except Exception:
            pass

        # Layout constants
        SIDEBAR_W = 260
        MARGIN = 24

        # Compute canvas size
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        canvas_width = sw - SIDEBAR_W - MARGIN * 2
        canvas_height = sh - MARGIN * 3

        # Choose cell size so full maze could fit (for full map view)
        self.cell_size = max(
            16, min(canvas_width // self.width, canvas_height // self.height)
        )

        # --- main 2-column layout ---
        root_frame = tk.Frame(self.root, bg="black")
        root_frame.pack(fill=tk.BOTH, expand=True)

        # Left: canvas
        canvas_frame = tk.Frame(root_frame, bg="black")
        canvas_frame.grid(row=0, column=0, sticky="nsew",
                          padx=(MARGIN, 8), pady=(MARGIN, MARGIN))

        self.canvas = tk.Canvas(
            canvas_frame,
            width=canvas_width,
            height=canvas_height,
            bg="black",
            highlightthickness=0,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Right: sidebar
        self.sidebar = tk.Frame(root_frame, width=SIDEBAR_W, bg="#1a1f2b")
        self.sidebar.grid(row=0, column=1, sticky="ns",
                          padx=(8, MARGIN), pady=(MARGIN, MARGIN))

        # Make the canvas column expand
        root_frame.columnconfigure(0, weight=1)
        root_frame.columnconfigure(1, weight=0)
        root_frame.rowconfigure(0, weight=1)

        # Renderer
        self.renderer = MazeRenderer(
            self.canvas, self.width, self.height, self.cell_size
        )

        # --- UFO skins (picker support) ---
        self.ufo_choices = [
            ("Blue",   os.path.join(ASSETS_DIR, "ufoBlue.png")),
            ("Green",  os.path.join(ASSETS_DIR, "ufoGreen.png")),
            ("Red",    os.path.join(ASSETS_DIR, "ufoRed.png")),
            ("Yellow", os.path.join(ASSETS_DIR, "ufoYellow.png")),
        ]
        self.selected_ufo_path = os.path.join(ASSETS_DIR, "ufoBlue.png")
        self._ufo_thumbs = []  # keep references so thumbnails don't get GC'd

        # Update renderer with actual canvas dimensions
        self.canvas.update()
        self.renderer.get_canvas_dimensions()

        # Redraw maze on canvas resize
        def _on_canvas_resize(event):
            self.renderer.get_canvas_dimensions()
            self.draw_maze()

        self.canvas.bind("<Configure>", _on_canvas_resize)

        # UI
        self.create_ui()

        # Bind keyboard events (movement only)
        self.root.bind("<Key>", self.on_key_press)
        self.root.focus_set()

        # Initialize game
        self.generate_maze()
        self.setup_difficulty_features()
        self.game_running = True               # use boolean flag instead of timer
        self._ensure_full_map_view()           # start in FULL MAP
        self.draw_maze()
        self.update_info()
        self.game_loop()

    # ------------ helpers ------------
    def _ensure_full_map_view(self):
        """Force renderer into full map view and reveal the map."""
        if not self.renderer.is_full_map_view:
            self.renderer.toggle_view_mode()
        self.game_objects.map_revealed = True

    # ------------ UI ------------
    def create_ui(self):
        # ----- ttk theme + styles -----
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        SIDEBAR_BG = "#1a1f2b"

        # Labels
        style.configure("Dark.TLabel",  background=SIDEBAR_BG,
                        foreground="#e6eefc", font=("Arial", 10))
        style.configure("Warn.TLabel",  background=SIDEBAR_BG,
                        foreground="#ff6b6b", font=("Arial", 11))
        style.configure("Info.TLabel",  background=SIDEBAR_BG,
                        foreground="#a3b8ff", font=("Arial", 11))
        style.configure("Gold.TLabel",  background=SIDEBAR_BG,
                        foreground="#f6c431", font=("Arial", 11))
        style.configure("Hint.TLabel",  background=SIDEBAR_BG,
                        foreground="#ffb86c", font=("Arial", 9))

        # Buttons
        style.configure("Dark.TButton",  background="#2b3245",
                        foreground="#e6eefc", font=("Arial", 10), padding=(10, 6))
        style.map("Dark.TButton",
                  background=[("active", "#3b4156"), ("disabled", "#2b3245")],
                  foreground=[("disabled", "#8a93ad")])

        style.configure("Solve.TButton",  background="#365942",
                        foreground="#e6eefc", font=("Arial", 10), padding=(10, 6))
        style.map("Solve.TButton",  background=[("active", "#3f6d4d")])

        # Combobox — force dark even on macOS
        style.configure(
            "Dark.TCombobox",
            foreground="#e6eefc",
            fieldbackground="#2b3245",
            background="#2b3245",
            selectbackground="#3b4156",
            selectforeground="#e6eefc",
            arrowsize=14,
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", "#2b3245"),
                             ("!readonly", "#2b3245")],
            foreground=[("readonly", "#e6eefc"), ("!readonly", "#e6eefc")],
            background=[("readonly", "#2b3245"), ("active",
                                                  "#2b3245"), ("!readonly", "#2b3245")],
        )
        self.root.option_add("*TCombobox*Listbox.background", "#0f1420")
        self.root.option_add("*TCombobox*Listbox.foreground", "#e6eefc")
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#3b4156")
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#e6eefc")

        # ----- sidebar content -----
        info = ttk.Frame(self.sidebar, style="Dark.TLabel")
        info.pack(fill=tk.X, pady=(0, 10))

        # (Removed the Time label entirely)

        ttk.Label(info, text="Moves: 0", style="Info.TLabel").pack(
            anchor="w", pady=2)
        self.moves_label = info.winfo_children()[-1]

        ttk.Label(info, text="Keys: 0/3",
                  style="Gold.TLabel").pack(anchor="w", pady=2)
        self.keys_label = info.winfo_children()[-1]

        # (Removed the 'F: Flashlight' label entirely)

        # Buttons
        ttk.Button(self.sidebar, text="New Maze", command=self.generate_new_maze, style="Dark.TButton")\
            .pack(fill=tk.X, pady=6)
        ttk.Button(self.sidebar, text="Reset", command=self.reset_game, style="Dark.TButton")\
            .pack(fill=tk.X, pady=6)
        ttk.Button(self.sidebar, text="Hint (-10 moves)", command=self.show_hint, style="Dark.TButton")\
            .pack(fill=tk.X, pady=6)

        ttk.Button(self.sidebar, text="🔍 SOLVE", command=self.show_solution, style="Solve.TButton")\
            .pack(fill=tk.X, pady=6)

        box = ttk.Frame(self.sidebar, style="Dark.TLabel")
        box.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(box, text="Algo:", style="Dark.TLabel").pack(side=tk.LEFT)

        self.solver_var = tk.StringVar(value="BFS")
        solver_options = ["BFS", "UCS", "DFS", "DLS", "IDS", "Bidirectional"]
        algo = ttk.Combobox(box, textvariable=self.solver_var, values=solver_options,
                            state="readonly", style="Dark.TCombobox")
        algo.pack(side=tk.RIGHT, padx=4, fill=tk.X, expand=True)

        ttk.Button(self.sidebar, text="Compare", command=self.compare_algorithms, style="Dark.TButton")\
            .pack(fill=tk.X, pady=6)

    # ---------- UFO picker ----------
    def open_ufo_picker(self, on_done=None):
        """Open a modal window to choose a UFO sprite. Calls on_done() after selection."""
        choices = [(name, path)
                   for (name, path) in self.ufo_choices if os.path.exists(path)]
        if not choices:
            self._info(
                "No UFOs", "No UFO sprites found in assets/. Using default.")
            if on_done:
                on_done()
            return

        top = tk.Toplevel(self.root)
        top.title("Choose your UFO")
        top.transient(self.root)
        top.grab_set()                     # modal
        top.configure(bg="#1a1f2b")
        top.resizable(False, False)
        top.bind("<Escape>", lambda e: (
            top.destroy(), on_done() if on_done else None))

        ttk.Label(
            top, text="Select your UFO", font=("Arial", 14, "bold"),
            foreground="#e6eefc", background="#1a1f2b"
        ).pack(pady=(12, 8))

        grid = tk.Frame(top, bg="#1a1f2b")
        grid.pack(padx=16, pady=10)

        self._ufo_thumbs.clear()
        thumb_size = max(28, self.renderer.cell_size)
        cols = 4

        def choose(path):
            self._pick_ufo_and_close(path, top, on_done)

        def make_card(parent, name, path, colrow):
            try:
                img = Image.open(path).resize(
                    (thumb_size, thumb_size), Image.NEAREST)
                photo = ImageTk.PhotoImage(img)
            except Exception:
                return
            self._ufo_thumbs.append(photo)

            card = tk.Frame(parent, bg="#2b3245",
                            highlightthickness=1, highlightbackground="#59607a")
            pic = tk.Label(card, image=photo, bg="#2b3245")
            txt = tk.Label(card, text=name, bg="#2b3245",
                           fg="#e6eefc", font=("Arial", 10, "bold"))

            pic.pack(padx=10, pady=(10, 6))
            txt.pack(padx=10, pady=(0, 10))

            for w in (card, pic, txt):
                w.bind("<Button-1>", lambda e, p=path: choose(p))
                w.bind("<Enter>", lambda e, c=card, p=pic, t=txt: (
                    c.configure(bg="#3b4156"), p.configure(
                        bg="#3b4156"), t.configure(bg="#3b4156")
                ))
            r, c = colrow
            card.grid(row=r, column=c, padx=10, pady=10, sticky="n")

        for idx, (name, path) in enumerate(choices):
            r, c = divmod(idx, cols)
            make_card(grid, name, path, (r, c))

        ttk.Button(
            top, text="Cancel", style="Dark.TButton",
            command=lambda: (top.destroy(), on_done() if on_done else None)
        ).pack(pady=(6, 14))

        top.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - top.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - top.winfo_height()) // 2
        top.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _pick_ufo_and_close(self, path, window, on_done):
        self.selected_ufo_path = path
        try:
            self.renderer.set_player_sprite(self.selected_ufo_path)
        except Exception:
            pass
        window.destroy()
        if on_done:
            on_done()

    # ---------- Game logic ----------
    def generate_maze(self):
        self.maze = self.maze_generator.generate_maze()

    def setup_difficulty_features(self):
        self.game_objects.setup_objects(self.maze)
        # Set move limit based on optimal path + buffer
        optimal_path, _, _ = self.path_finder.find_path(
            self.game_objects.player_pos, self.game_objects.end_pos, "BFS", self.maze
        )
        if optimal_path:
            self.max_moves = len(optimal_path) * 3

    def draw_maze(self):
        self.renderer.draw_maze(
            self.maze,
            self.game_objects.player_pos,
            self.game_objects.visibility_radius,
            self.game_objects.map_revealed,
            self.game_objects.has_flashlight,     # harmless even if unused
            self.game_objects.flashlight_start,
            GameConfig.FLASHLIGHT_DURATION,
            self.game_objects.keys,
            self.game_objects.teleporters,
            self.game_objects.traps,
            self.game_objects.enemy_pos,
            self.game_objects.end_pos,
            self.game_objects.keys_collected,
            GameConfig.REQUIRED_KEYS,
        )

    def on_key_press(self, event):
        """Movement only. All other keys do nothing."""
        if not self.game_running:
            return

        key = event.keysym.lower()
        new_x, new_y = self.game_objects.player_pos

        if key == "up" or key == "w":
            new_y -= 1
        elif key == "down" or key == "s":
            new_y += 1
        elif key == "left" or key == "a":
            new_x -= 1
        elif key == "right" or key == "d":
            new_x += 1
        else:
            return  # ignore every other key (no flashlight / no map)

        # Check if move is valid
        if (
            0 <= new_x < self.width
            and 0 <= new_y < self.height
            and self.maze[new_y][new_x] == 0
        ):
            self.game_objects.player_pos = [new_x, new_y]
            self.moves_count += 1

            event_result = self.game_objects.handle_player_move(self.maze)

            if event_result == "trap":
                self._warn("Trap!", "You stepped on a trap! Game Over!")
                self.reset_game()
                return
            elif event_result == "enemy":
                self._warn("Caught!", "The enemy caught you! Game Over!")
                self.reset_game()
                return
            elif isinstance(event_result, str) and event_result.startswith("key"):
                self._info("Key Found!", event_result)
            elif isinstance(event_result, str) and event_result.startswith("teleport"):
                self._info("Teleported!", "You've been teleported!")

            self.draw_maze()

            # Win condition
            if (
                self.game_objects.player_pos == self.game_objects.end_pos
                and self.game_objects.keys_collected >= GameConfig.REQUIRED_KEYS
            ):
                self._info(
                    "Victory!",
                    f"Congratulations! You escaped!\nMoves: {self.moves_count}",
                )
                self.game_running = False

                def _after_choice_victory():
                    self.renderer.set_player_sprite(self.selected_ufo_path)
                    self.generate_maze()
                    self.reset_game()
                    self._ensure_full_map_view()
                    self.draw_maze()
                self.open_ufo_picker(on_done=_after_choice_victory)
                return

    def toggle_map_view(self):
        """Keep method (used by buttons if you add them), but not bound to any key."""
        is_full_map = self.renderer.toggle_view_mode()
        self.game_objects.map_revealed = bool(is_full_map)
        self.renderer.clear_solution()
        self.draw_maze()

    def show_solution(self):
        """Show the solution path - only works in full map view"""
        if not self.renderer.is_full_map_view:
            return

        algorithm = self.solver_var.get()
        start_pos = self.game_objects.player_pos[:]

        if (
            self.game_objects.keys_collected < GameConfig.REQUIRED_KEYS
            and self.game_objects.keys
        ):
            target = min(
                self.game_objects.keys,
                key=lambda k: abs(k[0] - start_pos[0]) +
                abs(k[1] - start_pos[1]),
            )
        else:
            target = self.game_objects.end_pos

        path, nodes_explored, search_time = self.path_finder.find_path(
            start_pos,
            target,
            algorithm,
            self.maze,
            self.game_objects.traps,
            self.game_objects.teleporters,
        )

        self.draw_maze()

        if path:
            self.renderer.draw_solution_path(path)
            self._info(
                "🔍 SOLUTION FOUND!",
                f"🧠 {algorithm}\n"
                f"📏 {len(path)} steps\n"
                f"🔍 {nodes_explored} nodes\n"
                f"⏱️ {search_time:.4f}s\n\n"
                f"🟠 Orange line = optimal path",
            )
        else:
            self._warn("❌ No Solution", f"No path found using {algorithm}!")

    def compare_algorithms(self):
        algorithms = ["BFS", "UCS", "DFS", "DLS", "IDS", "Bidirectional"]
        start_pos = self.game_objects.player_pos[:]
        end_pos = self.game_objects.end_pos[:]

        if (
            self.game_objects.keys_collected < GameConfig.REQUIRED_KEYS
            and self.game_objects.keys
        ):
            end_pos = min(
                self.game_objects.keys,
                key=lambda k: abs(k[0] - start_pos[0]) +
                abs(k[1] - start_pos[1]),
            )

        results = []
        for algorithm in algorithms:
            try:
                path, nodes_explored, search_time = self.path_finder.find_path(
                    start_pos, end_pos, algorithm, self.maze,
                    self.game_objects.traps, self.game_objects.teleporters
                )
                if path:
                    results.append(
                        f"{algorithm}: {len(path)} steps, {nodes_explored} nodes, {search_time:.4f}s"
                    )
                else:
                    results.append(f"{algorithm}: No solution found")
            except Exception as e:
                results.append(f"{algorithm}: Error - {str(e)}")

        comparison_text = "Algorithm Comparison:\n" + "\n".join(results)

        comparison_window = tk.Toplevel(self.root)
        comparison_window.title("Search Algorithm Comparison")
        comparison_window.geometry("520x320")
        comparison_window.configure(bg="#1a1f2b")

        text_widget = tk.Text(
            comparison_window, wrap=tk.WORD, padx=10, pady=10,
            bg="#0f1420", fg="#e6eefc", insertbackground="#e6eefc", relief=tk.FLAT
        )
        text_widget.pack(fill=tk.BOTH, expand=True)
        text_widget.insert(tk.END, comparison_text)
        text_widget.config(state=tk.DISABLED)

    def show_hint(self):
        if self.max_moves and (self.moves_count + 10 > self.max_moves):
            self._warn("Not enough moves!",
                       "You don't have enough moves left for a hint!")
            return

        self.moves_count += 10

        target = None
        if self.game_objects.keys:
            target = min(
                self.game_objects.keys,
                key=lambda k: abs(k[0] - self.game_objects.player_pos[0])
                + abs(k[1] - self.game_objects.player_pos[1]),
            )
        elif self.game_objects.keys_collected >= GameConfig.REQUIRED_KEYS:
            target = self.game_objects.end_pos

        if target:
            dx = target[0] - self.game_objects.player_pos[0]
            dy = target[1] - self.game_objects.player_pos[1]
            direction = "RIGHT" if abs(dx) > abs(dy) and dx > 0 else \
                        "LEFT" if abs(dx) > abs(dy) and dx < 0 else \
                        "DOWN" if dy > 0 else "UP"
            self._info("Hint", f"Try going {direction}!")

    def update_info(self):
        """Update the information display (moves & keys only)."""
        self.moves_label.configure(
            text=f"Moves: {self.moves_count}" +
            (f"/{self.max_moves}" if self.max_moves else "")
        )

        if self.max_moves and self.moves_count >= self.max_moves:
            self._warn("Too Many Moves!",
                       "You've used too many moves! Game Over!")
            self.reset_game()
            return

        self.keys_label.configure(
            text=f"Keys: {self.game_objects.keys_collected}/{GameConfig.REQUIRED_KEYS}"
        )

    def game_loop(self):
        """Main game loop (no timer)."""
        if self.game_running:
            self.game_objects.move_enemy()
            self.update_info()
            if self.game_objects.player_pos == self.game_objects.enemy_pos:
                self._warn("Caught!", "The enemy caught you! Game Over!")
                self.reset_game()
                return

        self.root.after(200, self.game_loop)

    def generate_new_maze(self):
        def _after_choice():
            self.renderer.set_player_sprite(self.selected_ufo_path)
            self.generate_maze()
            self.reset_game()
            self._ensure_full_map_view()
            self.draw_maze()
        self.open_ufo_picker(on_done=_after_choice)

    def reset_game(self):
        """Reset the game to initial state (no timer)."""
        self.game_objects.reset()
        self.moves_count = 0
        self.setup_difficulty_features()
        self.game_running = True  # keep loop running

        # Clear any solution paths
        self.renderer.clear_solution()

        # Always return to full map view after a reset
        self._ensure_full_map_view()

        self.draw_maze()

    # --- Popup helpers with spam guard ---
    def _info(self, title, msg):
        if self._modal_open:
            return
        try:
            self._modal_open = True
            messagebox.showinfo(title, msg)
        finally:
            self._modal_open = False

    def _warn(self, title, msg):
        if self._modal_open:
            return
        try:
            self._modal_open = True
            messagebox.showwarning(title, msg)
        finally:
            self._modal_open = False

    def run(self):
        print("HARD Maze Game - Survival Mode with Dynamic Zoom System")
        print("Controls:")
        print("- WASD/Arrow keys: Move")
        print("- Buttons: SOLVE, Compare, Hint, Reset, New Maze")
        print("- Goal: Collect all 3 keys and reach the exit!")
        print("- Avoid traps (invisible) and the red enemy!")
        print("- Purple circles are teleporters")
        print("- No timer. No flashlight shortcuts.")
        self.root.mainloop()


if __name__ == "__main__":
    game = HardMazeGame(width=35, height=35)
    game.run()
