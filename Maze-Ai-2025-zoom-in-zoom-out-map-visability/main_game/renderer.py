import math
import tkinter as tk
from PIL import Image, ImageTk, ImageDraw, ImageFont, ImageFilter
import random  # starfield
import time
import os

SPACE_COLORS = {
    "bg": "#0b0f1a",          # deep space
    "path": "#121826",        # corridor floor
    "path_outline": "#1a2232",
    "wall": "#2b3040",        # hull/asteroid walls
    "wall_outline": "#3a4153",
    "star1": "#cbd5e1",
    "star2": "#94a3b8",
    "star3": "#facc15",
}


class MazeRenderer:
    def __init__(self, canvas, width, height, cell_size, player_sprite_path="assets/ufoBlue.png"):
        self.canvas = canvas
        self.width = width
        self.height = height
        self.original_cell_size = cell_size
        self.cell_size = cell_size

        # Camera/viewport for zoomed gameplay
        self.camera_x = 0
        self.camera_y = 0
        self.zoom_factor = 2.0  # 2x zoom for gameplay
        self.parallax = 0.2     # background moves slower than foreground

        # View modes
        self.is_full_map_view = False
        self.canvas_width = canvas.winfo_reqwidth()
        self.canvas_height = canvas.winfo_reqheight()
        self.canvas.configure(bg=SPACE_COLORS["bg"])
        self._stars = []
        self._stars_for_size = None

        # --- background (galaxy) ---
        self.bg_image_path = self._safe_path("assets/galaxy.png")
        self._bg_image = None          # PIL image original
        self._bg_scaled = None         # PIL image scaled to canvas
        self._bg_photo = None          # PhotoImage for canvas
        self._bg_for_size = None       # cache key (w,h,path)
        self._load_bg_image()

        # --- player sprite ---
        self.player_sprite_path = self._safe_path(player_sprite_path)
        self._load_player_image()

        # --- teleporter (galaxy) sprite ---
        self.teleport_sprite_path = self._safe_path("assets/galaxy.png")
        self._load_teleport_image()

        # --- bomb (trap) sprite ---
        self.bomb_sprite_path = self._safe_path("assets/bomb.gif")
        self._load_bomb_image()

        # --- key sprite ---
        self.key_sprite_path = self._safe_path("assets/key.png")
        self._load_key_image()

        # --- pixel banner text (retro side labels) ---
        # Yellow with glow; size will auto-scale with canvas height
        self.pixel_font_path = self._safe_path("assets/fonts/PressStart2P.ttf")
        self.pixel_font_size = 22  # placeholder; updated in get_canvas_dimensions()
        self._glyph_cache = {}   # (char, fill, glow, size) -> PhotoImage
        self._banner_imgs = []   # keep references per frame to avoid GC

    # ---------- path helper ----------
    def _safe_path(self, p):
        try:
            base = os.path.dirname(os.path.abspath(__file__))
            pp = os.path.join(base, p)
            return pp if os.path.exists(pp) else p
        except Exception:
            return p

    # ---------- background helpers ----------
    def _load_bg_image(self):
        """Load galaxy background (optional)."""
        try:
            if self.bg_image_path and os.path.exists(self.bg_image_path):
                self._bg_image = Image.open(self.bg_image_path).convert("RGB")
            else:
                self._bg_image = None
        except Exception:
            self._bg_image = None
        self._bg_scaled = None
        self._bg_photo = None
        self._bg_for_size = None

    def set_background_image(self, path):
        """Swap background at runtime (call draw afterwards)."""
        self.bg_image_path = self._safe_path(path)
        self._load_bg_image()

    def _ensure_scaled_background(self):
        """Scale background to cover current canvas once per size or when image changes."""
        if self._bg_image is None:
            self._bg_scaled = None
            self._bg_photo = None
            self._bg_for_size = None
            return

        key = (self.canvas_width, self.canvas_height, self.bg_image_path)
        if self._bg_for_size == key and self._bg_photo is not None:
            return

        cw, ch = max(1, self.canvas_width), max(1, self.canvas_height)
        iw, ih = self._bg_image.size
        # scale to cover canvas (like CSS background-size: cover)
        scale = max(cw / iw, ch / ih)
        new_size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
        try:
            scaled = self._bg_image.resize(new_size, Image.LANCZOS)
        except Exception:
            scaled = self._bg_image.resize(new_size)

        self._bg_scaled = scaled
        self._bg_photo = ImageTk.PhotoImage(self._bg_scaled)
        self._bg_for_size = key

    def _draw_background_full(self):
        """Center the scaled background behind everything in full map view."""
        if not self._bg_photo:
            return
        iw, ih = self._bg_scaled.size
        x = (self.canvas_width - iw) // 2
        y = (self.canvas_height - ih) // 2
        self.canvas.create_image(x, y, image=self._bg_photo, anchor=tk.NW)

    def _draw_background_zoomed(self):
        """
        Draw background with parallax based on camera position.
        """
        if not self._bg_photo:
            return
        iw, ih = self._bg_scaled.size
        base_x = (self.canvas_width - iw) // 2
        base_y = (self.canvas_height - ih) // 2
        off_x = int(-self.camera_x * self.cell_size * self.parallax)
        off_y = int(-self.camera_y * self.cell_size * self.parallax)
        self.canvas.create_image(base_x + off_x, base_y + off_y,
                                 image=self._bg_photo, anchor=tk.NW)

    # ---------- starfield ----------
    def _ensure_starfield(self):
        """Generate star positions once per canvas size."""
        size_key = (self.canvas_width, self.canvas_height)
        if self._stars_for_size == size_key and self._stars:
            return
        self._stars = []
        area = self.canvas_width * self.canvas_height
        n = max(80, min(300, area // 7000))  # scale with canvas size
        for _ in range(n):
            x = random.randint(0, self.canvas_width - 1)
            y = random.randint(0, self.canvas_height - 1)
            r = random.choice([1, 1, 1, 2])  # mostly 1px points
            c = random.choice(
                [SPACE_COLORS["star1"], SPACE_COLORS["star2"], SPACE_COLORS["star3"]])
            self._stars.append((x, y, r, c))
        self._stars_for_size = size_key

    def _draw_starfield(self):
        """Draw small star dots on top of background (adds sparkle)."""
        for (x, y, r, c) in self._stars:
            self.canvas.create_oval(
                x, y, x + r, y + r, outline=c, fill=c, width=0)

    # ---------- sprite helpers (player) ----------
    def _load_player_image(self):
        img = Image.open(self.player_sprite_path).resize(
            (self.cell_size, self.cell_size), Image.NEAREST
        )
        self.player_image_original = img
        self.player_photo = ImageTk.PhotoImage(img)

    def set_player_sprite(self, path: str):
        self.player_sprite_path = self._safe_path(path)
        self._load_player_image()

    def _rebuild_player_image_for_current_cell(self):
        img = Image.open(self.player_sprite_path).resize(
            (self.cell_size, self.cell_size), Image.NEAREST
        )
        self.player_image_original = img
        self.player_photo = ImageTk.PhotoImage(img)

    # ---------- sprite helpers (teleporter / galaxy) ----------
    def _load_teleport_image(self):
        img = Image.open(self.teleport_sprite_path).resize(
            (self.cell_size, self.cell_size), Image.NEAREST
        )
        self.teleport_image_original = img
        self.teleport_photo = ImageTk.PhotoImage(img)

    def _rebuild_teleport_image_for_current_cell(self):
        img = Image.open(self.teleport_sprite_path).resize(
            (self.cell_size, self.cell_size), Image.NEAREST
        )
        self.teleport_image_original = img
        self.teleport_photo = ImageTk.PhotoImage(img)

    # ---------- sprite helpers (bomb / trap) ----------
    def _load_bomb_image(self):
        img = Image.open(self.bomb_sprite_path).resize(
            (self.cell_size, self.cell_size), Image.NEAREST
        )
        self.bomb_image_original = img
        self.bomb_photo = ImageTk.PhotoImage(img)

    def _rebuild_bomb_image_for_current_cell(self):
        img = Image.open(self.bomb_sprite_path).resize(
            (self.cell_size, self.cell_size), Image.NEAREST
        )
        self.bomb_image_original = img
        self.bomb_photo = ImageTk.PhotoImage(img)

    # ---------- sprite helpers (key) ----------
    def _load_key_image(self):
        img = Image.open(self.key_sprite_path).resize(
            (self.cell_size, self.cell_size), Image.NEAREST
        )
        self.key_image_original = img
        self.key_photo = ImageTk.PhotoImage(img)

    def _rebuild_key_image_for_current_cell(self):
        img = Image.open(self.key_sprite_path).resize(
            (self.cell_size, self.cell_size), Image.NEAREST
        )
        self.key_image_original = img
        self.key_photo = ImageTk.PhotoImage(img)

    # ---------- view mode ----------
    def toggle_view_mode(self):
        """Toggle between zoomed gameplay and full map view"""
        self.is_full_map_view = not self.is_full_map_view

        if self.is_full_map_view:
            # Calculate cell size to fit entire maze in canvas
            max_cell_width = max(1, self.canvas_width // self.width)
            max_cell_height = max(1, self.canvas_height // self.height)
            self.cell_size = min(
                max_cell_width, max_cell_height, self.original_cell_size)
        else:
            # Return to original cell size for zoomed gameplay
            self.cell_size = self.original_cell_size

        # Rebuild images for the new cell size
        self._rebuild_player_image_for_current_cell()
        self._rebuild_teleport_image_for_current_cell()
        self._rebuild_bomb_image_for_current_cell()
        self._rebuild_key_image_for_current_cell()

        return self.is_full_map_view

    # ---------- core draw ----------
    def draw_maze(
        self,
        maze,
        player_pos,
        visibility_radius,
        map_revealed,
        has_flashlight,
        flashlight_start,
        flashlight_duration,
        keys,
        teleporters,
        traps,
        enemy_pos,
        end_pos,
        keys_collected,
        required_keys,
    ):
        """Draw the maze with dynamic zoom system"""
        self.canvas.delete("all")
        # Ensure assets sized for current canvas
        self._ensure_scaled_background()

        px, py = player_pos
        vision_range = visibility_radius

        # Extend vision if flashlight is active
        if has_flashlight and flashlight_start:
            elapsed = time.time() - flashlight_start
            if elapsed < flashlight_duration:
                vision_range = 8

        if self.is_full_map_view:
            # Background first
            self._draw_background_full()
            # Full map contents
            self._draw_full_map(
                maze, player_pos, keys, teleporters, traps, enemy_pos, end_pos,
                keys_collected, required_keys
            )
        else:
            # Background with parallax
            self._draw_background_zoomed()
            # Zoomed contents
            self._draw_zoomed_view(
                maze, player_pos, vision_range, map_revealed, keys, teleporters, traps,
                enemy_pos, end_pos, keys_collected, required_keys
            )

        # Stars on top for subtle sparkle
        self._draw_starfield()

    def _draw_full_map(
        self,
        maze,
        player_pos,
        keys,
        teleporters,
        traps,
        enemy_pos,
        end_pos,
        keys_collected,
        required_keys,
    ):
        """Draw the complete maze in full map view"""
        # Center the maze in canvas
        maze_width = self.width * self.cell_size
        maze_height = self.height * self.cell_size
        offset_x = (self.canvas_width - maze_width) // 2
        offset_y = (self.canvas_height - maze_height) // 2

        # Draw neon side banners behind the grid (only meaningful when margins exist)
        self._draw_side_banners(offset_x, offset_y, maze_width, maze_height)

        # Cells
        for y in range(self.height):
            for x in range(self.width):
                screen_x = offset_x + x * self.cell_size
                screen_y = offset_y + y * self.cell_size
                x1, y1 = screen_x, screen_y
                x2, y2 = x1 + self.cell_size, y1 + self.cell_size

                if maze[y][x] == 1:
                    self.canvas.create_rectangle(
                        x1, y1, x2, y2,
                        fill=SPACE_COLORS["wall"], outline=SPACE_COLORS["wall_outline"]
                    )
                else:
                    self.canvas.create_rectangle(
                        x1, y1, x2, y2,
                        fill=SPACE_COLORS["path"], outline=SPACE_COLORS["path_outline"]
                    )

        # Specials
        self._draw_special_items_full_map(
            offset_x, offset_y, keys, teleporters, traps, enemy_pos, end_pos,
            keys_collected, required_keys
        )

        # Player
        self._draw_player_full_map(player_pos, offset_x, offset_y)

    def _draw_zoomed_view(
        self,
        maze,
        player_pos,
        vision_range,
        map_revealed,
        keys,
        teleporters,
        traps,
        enemy_pos,
        end_pos,
        keys_collected,
        required_keys,
    ):
        """Draw the zoomed gameplay view"""
        px, py = player_pos

        # Viewport
        viewport_width = max(
            1, int(self.canvas_width / (self.cell_size * self.zoom_factor)))
        viewport_height = max(
            1, int(self.canvas_height / (self.cell_size * self.zoom_factor)))

        # Camera center on player
        self.camera_x = max(
            0, min(self.width - viewport_width, px - viewport_width // 2))
        self.camera_y = max(
            0, min(self.height - viewport_height, py - viewport_height // 2))

        # Cells
        for y in range(self.camera_y, min(self.camera_y + viewport_height, self.height)):
            for x in range(self.camera_x, min(self.camera_x + viewport_width, self.width)):
                screen_x = (x - self.camera_x) * self.cell_size
                screen_y = (y - self.camera_y) * self.cell_size
                x1, y1 = screen_x, screen_y
                x2, y2 = x1 + self.cell_size, y1 + self.cell_size

                distance = math.sqrt((x - px) ** 2 + (y - py) ** 2)
                is_visible = map_revealed or distance <= vision_range

                if is_visible:
                    if maze[y][x] == 1:  # wall
                        self.canvas.create_rectangle(
                            x1, y1, x2, y2,
                            fill=SPACE_COLORS["wall"], outline=SPACE_COLORS["wall_outline"]
                        )
                    else:  # path
                        self.canvas.create_rectangle(
                            x1, y1, x2, y2,
                            fill=SPACE_COLORS["path"], outline=SPACE_COLORS["path_outline"]
                        )
                else:
                    # Let background show through by painting dark space
                    self.canvas.create_rectangle(
                        x1, y1, x2, y2,
                        fill=SPACE_COLORS["bg"], outline=SPACE_COLORS["bg"]
                    )

        # Specials
        self._draw_special_items_zoomed(
            px, py, vision_range, map_revealed, keys, teleporters, traps,
            enemy_pos, end_pos, keys_collected, required_keys
        )

        # Player
        self._draw_player_zoomed(player_pos)

    # ---------- glow / pulse helpers ----------
    def _pulse(self, speed=2.0, minv=0.35, maxv=1.0):
        """Returns pulsing value 0..1 for animations."""
        t = time.time() * speed
        v = (math.sin(t) + 1) * 0.5
        return minv + (maxv - minv) * v

    def _draw_glow_orb(self, cx, cy, r, color_hex):
        """(kept for future use) Draw a pulsing glow orb at center (cx,cy)."""
        pulse = self._pulse()
        halo_r = int(r * (1.5 + 0.1 * pulse))
        self.canvas.create_oval(cx - halo_r, cy - halo_r, cx + halo_r, cy + halo_r,
                                outline=color_hex, width=1, stipple="gray50")
        halo2_r = int(r * (1.2 + 0.05 * pulse))
        self.canvas.create_oval(cx - halo2_r, cy - halo2_r, cx + halo2_r, cy + halo2_r,
                                outline=color_hex, width=1)
        core_r = max(3, int(r * (0.6 + 0.1 * pulse)))
        self.canvas.create_oval(cx - core_r, cy - core_r, cx + core_r, cy + core_r,
                                fill=color_hex, outline=color_hex)

    def _get_pixel_glyph(self, ch: str, fill_color: str, glow_color: str) -> ImageTk.PhotoImage:
        """
        Render a single character using the pixel font with a soft glow behind it.
        Cached by (char, fill, glow, size).
        """
        key = (ch, fill_color, glow_color, self.pixel_font_size)
        if key in self._glyph_cache:
            return self._glyph_cache[key]

        try:
            font = ImageFont.truetype(
                self.pixel_font_path, self.pixel_font_size)
        except Exception:
            font = ImageFont.load_default()

        try:
            x0, y0, x1, y1 = font.getbbox(ch)
        except Exception:
            tmp = Image.new("L", (1, 1))
            tmp_draw = ImageDraw.Draw(tmp)
            x0, y0, x1, y1 = tmp_draw.textbbox((0, 0), ch, font=font)
        w, h = (x1 - x0), (y1 - y0)

        pad = max(6, self.pixel_font_size // 3)
        img_w, img_h = w + pad * 2, h + pad * 2

        # solid mask
        mask = Image.new("L", (img_w, img_h), 0)
        mdraw = ImageDraw.Draw(mask)
        mdraw.text((pad - x0, pad - y0), ch, font=font, fill=255)

        # STRONGER glow (scaled by font size)
        blur_radius = max(4, self.pixel_font_size // 3)
        blurred = mask.filter(ImageFilter.GaussianBlur(blur_radius))

        gc = glow_color.lstrip("#")
        gr, gg, gb = int(gc[0:2], 16), int(gc[2:4], 16), int(gc[4:6], 16)
        glow_alpha = 180  # stronger than before

        glow = Image.new("RGBA", (img_w, img_h), (gr, gg, gb, 0))
        glow.putalpha(blurred.point(lambda a: min(glow_alpha, a)))

        # foreground
        fc = fill_color.lstrip("#")
        fr, fg_, fb = int(fc[0:2], 16), int(fc[2:4], 16), int(fc[4:6], 16)
        fg_img = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
        fdraw = ImageDraw.Draw(fg_img)
        fdraw.text((pad - x0, pad - y0), ch,
                   font=font, fill=(fr, fg_, fb, 255))

        out = Image.alpha_composite(glow, fg_img)
        photo = ImageTk.PhotoImage(out)
        self._glyph_cache[key] = photo
        return photo

    def _draw_side_banners(self, offset_x: int, offset_y: int, maze_w: int, maze_h: int):
        """Draw vertical 'SPACE' and 'MAZE' in BIG yellow with glow."""
        self._banner_imgs = []  # drop old refs so GC can collect

        left_margin_w = offset_x
        right_margin_x = offset_x + maze_w
        right_margin_w = self.canvas_width - right_margin_x

        # Only draw if we have some side margin (full map mode usually)
        if left_margin_w < 30 and right_margin_w < 30:
            return

        # Yellow text + warm-yellow glow
        fill_color = "#f6c431"   # golden yellow
        glow_color = "#ffd166"   # warm neon glow
        spacing = int(self.pixel_font_size * 1.15)

        def draw_column(letters: str, x_center: int):
            total_h = len(letters) * spacing
            start_y = (self.canvas_height - total_h) // 2
            for i, ch in enumerate(letters):
                glyph = self._get_pixel_glyph(ch, fill_color, glow_color)
                self._banner_imgs.append(glyph)  # keep reference
                y = start_y + i * spacing
                self.canvas.create_image(x_center, y, image=glyph, anchor=tk.N)

        # Left: "SPACE"
        if left_margin_w >= 30:
            x_left = left_margin_w // 2
            draw_column("SPACE", x_left)

        # Right: "MAZE"
        if right_margin_w >= 30:
            x_right = right_margin_x + right_margin_w // 2
            draw_column("MAZE", x_right)

    # ---------- specials: full map ----------
    def _draw_special_items_full_map(
        self,
        offset_x,
        offset_y,
        keys,
        teleporters,
        traps,
        enemy_pos,
        end_pos,
        keys_collected,
        required_keys,
    ):
        for kx, ky in keys:
            screen_x = offset_x + kx * self.cell_size
            screen_y = offset_y + ky * self.cell_size
            self.canvas.create_image(
                screen_x, screen_y, anchor=tk.NW, image=self.key_photo)

        for pos1, pos2 in teleporters:
            for tx, ty in [pos1, pos2]:
                screen_x = offset_x + tx * self.cell_size
                screen_y = offset_y + ty * self.cell_size
                self.canvas.create_image(screen_x, screen_y, anchor=tk.NW,
                                         image=self.teleport_photo, tags="teleporter")

        for trap_x, trap_y in traps:
            screen_x = offset_x + trap_x * self.cell_size
            screen_y = offset_y + trap_y * self.cell_size
            self.canvas.create_image(
                screen_x, screen_y, anchor=tk.NW, image=self.bomb_photo)

        if enemy_pos:
            ex, ey = enemy_pos
            screen_x = offset_x + ex * self.cell_size
            screen_y = offset_y + ey * self.cell_size
            x1, y1 = screen_x + 1, screen_y + 1
            x2, y2 = x1 + self.cell_size - 2, y1 + self.cell_size - 2
            self.canvas.create_rectangle(
                x1, y1, x2, y2, fill="red", outline="darkred")
            font_size = max(8, self.cell_size // 4)
            self.canvas.create_text(
                screen_x + self.cell_size // 2, screen_y + self.cell_size // 2,
                text="👹", font=("Arial", font_size),
            )

        # Start
        screen_x = offset_x + 1 * self.cell_size
        screen_y = offset_y + 1 * self.cell_size
        x1, y1 = screen_x + 1, screen_y + 1
        x2, y2 = x1 + self.cell_size - 2, y1 + self.cell_size - 2
        self.canvas.create_rectangle(
            x1, y1, x2, y2, fill="lightgreen", outline="green")
        font_size = max(4, self.cell_size // 8)
        self.canvas.create_text(
            screen_x + self.cell_size // 2, screen_y + self.cell_size // 2,
            text="START", fill="darkgreen", font=("Arial", font_size),
        )

        # Exit
        end_x, end_y = end_pos
        screen_x = offset_x + end_x * self.cell_size
        screen_y = offset_y + end_y * self.cell_size
        x1, y1 = screen_x + 1, screen_y + 1
        x2, y2 = x1 + self.cell_size - 2, y1 + self.cell_size - 2
        font_size = max(4, self.cell_size // 8)
        if keys_collected >= required_keys:
            self.canvas.create_rectangle(
                x1, y1, x2, y2, fill="lightcoral", outline="red")
            self.canvas.create_text(
                screen_x + self.cell_size // 2, screen_y + self.cell_size // 2,
                text="EXIT", fill="darkred", font=("Arial", font_size),
            )
        else:
            self.canvas.create_rectangle(
                x1, y1, x2, y2, fill="gray", outline="darkgray")
            self.canvas.create_text(
                screen_x + self.cell_size // 2, screen_y + self.cell_size // 2,
                text="LOCKED", fill="white", font=("Arial", font_size),
            )

    # ---------- specials: zoomed ----------
    def _draw_special_items_zoomed(
        self,
        px,
        py,
        vision_range,
        map_revealed,
        keys,
        teleporters,
        traps,
        enemy_pos,
        end_pos,
        keys_collected,
        required_keys,
    ):
        view_w = max(1, int(self.canvas_width /
                     (self.cell_size * self.zoom_factor)))
        view_h = max(1, int(self.canvas_height /
                     (self.cell_size * self.zoom_factor)))

        for kx, ky in keys:
            if self.camera_x <= kx < self.camera_x + view_w and self.camera_y <= ky < self.camera_y + view_h:
                distance = math.sqrt((kx - px) ** 2 + (ky - py) ** 2)
                if map_revealed or distance <= vision_range:
                    screen_x = (kx - self.camera_x) * self.cell_size
                    screen_y = (ky - self.camera_y) * self.cell_size
                    self.canvas.create_image(
                        screen_x, screen_y, anchor=tk.NW, image=self.key_photo)

        for pos1, pos2 in teleporters:
            for tx, ty in [pos1, pos2]:
                if self.camera_x <= tx < self.camera_x + view_w and self.camera_y <= ty < self.camera_y + view_h:
                    distance = math.sqrt((tx - px) ** 2 + (ty - py) ** 2)
                    if map_revealed or distance <= vision_range:
                        screen_x = (tx - self.camera_x) * self.cell_size
                        screen_y = (ty - self.camera_y) * self.cell_size
                        self.canvas.create_image(screen_x, screen_y, anchor=tk.NW,
                                                 image=self.teleport_photo, tags="teleporter")

        if map_revealed:
            for trap_x, trap_y in traps:
                if self.camera_x <= trap_x < self.camera_x + view_w and self.camera_y <= trap_y < self.camera_y + view_h:
                    screen_x = (trap_x - self.camera_x) * self.cell_size
                    screen_y = (trap_y - self.camera_y) * self.cell_size
                    self.canvas.create_image(
                        screen_x, screen_y, anchor=tk.NW, image=self.bomb_photo)

        if enemy_pos:
            ex, ey = enemy_pos
            if self.camera_x <= ex < self.camera_x + view_w and self.camera_y <= ey < self.camera_y + view_h:
                distance = math.sqrt((ex - px) ** 2 + (ey - py) ** 2)
                if map_revealed or distance <= vision_range:
                    screen_x = (ex - self.camera_x) * self.cell_size
                    screen_y = (ey - self.camera_y) * self.cell_size
                    x1, y1 = screen_x + 1, screen_y + 1
                    x2, y2 = x1 + self.cell_size - 2, y1 + self.cell_size - 2
                    self.canvas.create_rectangle(
                        x1, y1, x2, y2, fill="red", outline="darkred")
                    self.canvas.create_text(
                        screen_x + self.cell_size // 2, screen_y + self.cell_size // 2,
                        text="👹", font=("Arial", 10),
                    )

        # Start
        if self.camera_x <= 1 < self.camera_x + view_w and self.camera_y <= 1 < self.camera_y + view_h:
            screen_x = (1 - self.camera_x) * self.cell_size
            screen_y = (1 - self.camera_y) * self.cell_size
            x1, y1 = screen_x + 2, screen_y + 2
            x2, y2 = x1 + self.cell_size - 4, y1 + self.cell_size - 4
            self.canvas.create_rectangle(
                x1, y1, x2, y2, fill="lightgreen", outline="green")
            self.canvas.create_text(
                screen_x + self.cell_size // 2, screen_y + self.cell_size // 2,
                text="START", fill="darkgreen", font=("Arial", 6),
            )

        # Exit
        end_x, end_y = end_pos
        if self.camera_x <= end_x < self.camera_x + view_w and self.camera_y <= end_y < self.camera_y + view_h:
            screen_x = (end_x - self.camera_x) * self.cell_size
            screen_y = (end_y - self.camera_y) * self.cell_size
            x1, y1 = screen_x + 2, screen_y + 2
            x2, y2 = x1 + self.cell_size - 4, y1 + self.cell_size - 4
            if keys_collected >= required_keys:
                self.canvas.create_rectangle(
                    x1, y1, x2, y2, fill="lightcoral", outline="red")
                self.canvas.create_text(
                    screen_x + self.cell_size // 2, screen_y + self.cell_size // 2,
                    text="EXIT", fill="darkred", font=("Arial", 6),
                )
            else:
                self.canvas.create_rectangle(
                    x1, y1, x2, y2, fill="gray", outline="darkgray")
                self.canvas.create_text(
                    screen_x + self.cell_size // 2, screen_y + self.cell_size // 2,
                    text="LOCKED", fill="white", font=("Arial", 5),
                )

    # ---------- player draw ----------
    def _draw_player_zoomed(self, player_pos):
        self.canvas.delete("player")
        px, py = player_pos
        screen_x = (px - self.camera_x) * self.cell_size
        screen_y = (py - self.camera_y) * self.cell_size
        self.canvas.create_image(
            screen_x, screen_y, anchor=tk.NW, image=self.player_photo, tags="player")

    def _draw_player_full_map(self, player_pos, offset_x, offset_y):
        self.canvas.delete("player")
        px, py = player_pos
        screen_x = offset_x + px * self.cell_size
        screen_y = offset_y + py * self.cell_size
        self.canvas.create_image(
            screen_x, screen_y, anchor=tk.NW, image=self.player_photo, tags="player")

    # ---------- solution path / misc ----------
    def draw_solution_path(self, path):
        if not path or not self.is_full_map_view:
            return
        self.canvas.delete("solution")
        self.canvas.delete("solution_arrow")

        maze_width = self.width * self.cell_size
        maze_height = self.height * self.cell_size
        offset_x = (self.canvas_width - maze_width) // 2
        offset_y = (self.canvas_height - maze_height) // 2

        for i in range(len(path) - 1):
            x1, y1 = path[i]
            x2, y2 = path[i + 1]
            center1_x = offset_x + x1 * self.cell_size + self.cell_size // 2
            center1_y = offset_y + y1 * self.cell_size + self.cell_size // 2
            center2_x = offset_x + x2 * self.cell_size + self.cell_size // 2
            center2_y = offset_y + y2 * self.cell_size + self.cell_size // 2
            line_width = max(2, self.cell_size // 10)
            self.canvas.create_line(center1_x, center1_y, center2_x, center2_y,
                                    fill="orange", width=line_width, tags="solution")

        # Start highlight
        sx, sy = path[0]
        sxs = offset_x + sx * self.cell_size
        sys = offset_y + sy * self.cell_size
        hlw = max(2, self.cell_size // 15)
        self.canvas.create_oval(sxs + 1, sys + 1, sxs + self.cell_size - 1,
                                sys + self.cell_size - 1, outline="lime", width=hlw, tags="solution")

        # End highlight
        ex, ey = path[-1]
        exs = offset_x + ex * self.cell_size
        eys = offset_y + ey * self.cell_size
        self.canvas.create_oval(exs + 1, eys + 1, exs + self.cell_size - 1,
                                eys + self.cell_size - 1, outline="red", width=hlw, tags="solution")

    def clear_solution(self):
        self.canvas.delete("solution")
        self.canvas.delete("solution_arrow")

    def set_zoom_factor(self, zoom_factor):
        self.zoom_factor = zoom_factor

    def get_canvas_dimensions(self):
        self.canvas.update()
        self.canvas_width = max(1, self.canvas.winfo_width())
        self.canvas_height = max(1, self.canvas.winfo_height())

        # Auto-scale banner font based on canvas height (BIG!)
        desired_size = max(36, min(128, self.canvas_height // 8))
        if desired_size != self.pixel_font_size:
            self.pixel_font_size = desired_size
            self._glyph_cache.clear()  # refresh cached glyphs at new size

        self._ensure_starfield()
        # If canvas changed, rescale background once
        self._ensure_scaled_background()
        return self.canvas_width, self.canvas_height
