from pathlib import Path
import tkinter as tk
from tkinter import ttk
from typing import Optional
from gui.timeline_player import BuildingSnapshot, PassengerVisual, SimulationTimeline
from models.request import Request
from simulator.simulation_facade import SimulationFacade
from simulator.simulation_models import SimulationResult

class ElevatorSimulatorGUI:
    """
    Clean 3D Isometric Side-by-Side 'Elevator Race' visualization (Assignment Requirement #8).
    Compares FCFS vs SmartDD simultaneously on the exact same building and passenger workload,
    with a human-readable 'ELEVATOR RACE' HUD card in the bottom-right corner.
    """

    FRAME_INTERVAL_MS = 33  # ~30 FPS smooth animation
    PERSON_COLORS = [
        "#60A5FA",  # Sky blue
        "#F472B6",  # Pink
        "#FBBF24",  # Amber
        "#34D399",  # Emerald
        "#A78BFA",  # Violet
        "#FB923C",  # Orange
        "#38BDF8",  # Cyan
    ]

    def __init__(
        self,
        root: tk.Tk,
        default_config_path: str | Path,
        facade: Optional[SimulationFacade] = None,
        requests: Optional[list[Request]] = None,
        results: Optional[dict[str, SimulationResult]] = None,
    ):
        self.root = root
        self.root.title("3D Elevator Race — FCFS vs Smart Destination Dispatch")
        self.root.geometry("1360x820")
        self.root.minsize(1040, 660)
        self.root.configure(bg="#16213E")

        self.config_path = Path(default_config_path)
        self.facade = facade if facade is not None else SimulationFacade(self.config_path)
        self.requests = (
            requests
            if requests is not None
            else self.facade.generate_requests(
                source_type="rush_hour",
                num_requests=40,
                duration_s=180.0,
            )
        )

        if results is not None:
            self.results = results
        else:
            output_dir = self.config_path.parents[1] / "output"
            self.results, _ = self.facade.run_benchmark(
                algorithm_names=["fcfs", "smart_dd"],
                requests=self.requests,
                output_dir=output_dir,
            )

        self.timelines: dict[str, SimulationTimeline] = {
            algo_key: SimulationTimeline(self.facade.config.building, res)
            for algo_key, res in self.results.items()
        }
        self.race_duration_s: float = max(
            tl.duration_s for tl in self.timelines.values()
        )

        self.speed_var = tk.DoubleVar(value=2.0)
        self.is_playing = True
        self.current_time_s = 0.0
        self._scrubber_dragging = False

        self._build_minimal_controls()
        self.canvas = tk.Canvas(self.root, bg="#1B2845", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda _: self._render_frame())

        self._render_frame()
        self._schedule_tick()
    def _build_minimal_controls(self) -> None:
        bar = tk.Frame(self.root, bg="#0F172A", height=44)
        bar.pack(fill=tk.X, side=tk.TOP)
        bar.pack_propagate(False)

        tk.Label(
            bar,
            text=f"  {self.facade.config.building.name}  •  {len(self.requests)} Passengers",
            bg="#0F172A",
            fg="#E2E8F0",
            font=("Segoe UI", 11, "bold"),
        ).pack(side=tk.LEFT, padx=(8, 16))

        self.play_btn = tk.Button(
            bar,
            text="⏸ Pause",
            bg="#F59E0B",
            fg="#0F172A",
            font=("Segoe UI", 9, "bold"),
            width=9,
            relief="flat",
            cursor="hand2",
            command=self._toggle_play,
        )
        self.play_btn.pack(side=tk.LEFT, padx=4, pady=7)

        tk.Button(
            bar,
            text="⏮ Restart",
            bg="#334155",
            fg="#F8FAFC",
            font=("Segoe UI", 9, "bold"),
            width=9,
            relief="flat",
            cursor="hand2",
            command=self._restart_race,
        ).pack(side=tk.LEFT, padx=4, pady=7)

        tk.Label(
            bar,
            text="Speed:",
            bg="#0F172A",
            fg="#94A3B8",
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.LEFT, padx=(14, 4))

        for spd in (1.0, 2.0, 5.0):
            tk.Radiobutton(
                bar,
                text=f"{int(spd)}x",
                variable=self.speed_var,
                value=spd,
                bg="#0F172A",
                fg="#E2E8F0",
                selectcolor="#1E293B",
                activebackground="#0F172A",
                activeforeground="#38BDF8",
                font=("Segoe UI", 9, "bold"),
            ).pack(side=tk.LEFT, padx=3)

        self.time_label = tk.Label(
            bar,
            text="0.0s",
            bg="#0F172A",
            fg="#FBBF24",
            font=("Consolas", 11, "bold"),
            width=10,
        )
        self.time_label.pack(side=tk.RIGHT, padx=(8, 14))

        style = ttk.Style()
        style.theme_use("clam")
        self.scrubber = ttk.Scale(
            bar,
            from_=0.0,
            to=self.race_duration_s,
            orient=tk.HORIZONTAL,
            command=self._on_scrub,
        )
        self.scrubber.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=12)
        self.scrubber.bind("<ButtonPress-1>", lambda _: setattr(self, "_scrubber_dragging", True))
        self.scrubber.bind("<ButtonRelease-1>", self._on_scrub_release)

    def _toggle_play(self) -> None:
        if not self.is_playing and self.current_time_s >= self.race_duration_s:
            self.current_time_s = 0.0
        self.is_playing = not self.is_playing
        if self.is_playing:
            self.play_btn.config(text="⏸ Pause", bg="#F59E0B")
        else:
            self.play_btn.config(text="▶ Play", bg="#10B981")

    def _restart_race(self) -> None:
        self.current_time_s = 0.0
        self.scrubber.set(0.0)
        self.is_playing = True
        self.play_btn.config(text="⏸ Pause", bg="#F59E0B")
        self._render_frame()

    def _on_scrub(self, val: str) -> None:
        if self._scrubber_dragging:
            self.current_time_s = float(val)
            self._render_frame()

    def _on_scrub_release(self, _event: tk.Event) -> None:
        self._scrubber_dragging = False
        self.current_time_s = float(self.scrubber.get())
        self._render_frame()

    def _schedule_tick(self) -> None:
        if self.is_playing and not self._scrubber_dragging:
            dt = (self.FRAME_INTERVAL_MS / 1000.0) * self.speed_var.get()
            self.current_time_s += dt
            if self.current_time_s >= self.race_duration_s:
                self.current_time_s = self.race_duration_s
                self.is_playing = False
                self.play_btn.config(text="▶ Replay", bg="#10B981")
            self.scrubber.set(self.current_time_s)
            self._render_frame()

        self.root.after(self.FRAME_INTERVAL_MS, self._schedule_tick)

    def _person_color(self, request_id: str) -> str:
        idx = sum(ord(ch) for ch in request_id) % len(self.PERSON_COLORS)
        return self.PERSON_COLORS[idx]

    def _draw_3d_stage(self, width: int, height: int) -> None:
        """Draw the 3D perspective floor plane and grid inspired by the assignment visual."""
        c = self.canvas
        horizon_y = int(height * 0.66)

        # Sky gradient bands
        c.create_rectangle(0, 0, width, horizon_y, fill="#1B2845", outline="")
        c.create_rectangle(0, horizon_y, width, height, fill="#24355B", outline="")
        c.create_line(0, horizon_y, width, horizon_y, fill="#334B7A", width=2)

        # Perspective horizontal floor lines
        rows = 8
        for r in range(1, rows + 1):
            t = (r / rows) ** 1.45
            y = horizon_y + t * (height - horizon_y)
            c.create_line(0, y, width, y, fill="#2D4270", width=1)

        # Perspective converging depth lines
        vp_x = width * 0.5
        cols = 14
        for i in range(-cols, cols + 1):
            bottom_x = vp_x + i * (width / 8.0)
            top_x = vp_x + i * (width / 26.0)
            c.create_line(top_x, horizon_y, bottom_x, height, fill="#2D4270", width=1)

    def _draw_person_sprite(
        self,
        cx: float,
        foot_y: float,
        person: PassengerVisual,
        scale: float,
    ) -> None:
        """Draw a 3D-styled passenger figure with a floating destination floor badge."""
        c = self.canvas
        shirt = self._person_color(person.request_id)

        body_w = max(5.0, 9.0 * scale)
        body_h = max(8.0, 14.0 * scale)
        head_r = max(2.5, 4.0 * scale)
        badge_r = max(5.5, 7.5 * scale)

        # Ground shadow
        c.create_oval(
            cx - body_w * 0.7,
            foot_y - 2,
            cx + body_w * 0.7,
            foot_y + 2,
            fill="#0F172A",
            outline="",
        )
        # Torso capsule
        c.create_rectangle(
            cx - body_w / 2,
            foot_y - body_h,
            cx + body_w / 2,
            foot_y - 1,
            fill=shirt,
            outline="#1E293B",
            width=1,
        )
        # Head
        head_cy = foot_y - body_h - head_r - 1
        c.create_oval(
            cx - head_r,
            head_cy - head_r,
            cx + head_r,
            head_cy + head_r,
            fill="#FDE68A",
            outline="#1E293B",
            width=1,
        )
        # Floating black destination circle above head
        badge_cy = head_cy - head_r - badge_r - 2
        c.create_oval(
            cx - badge_r,
            badge_cy - badge_r,
            cx + badge_r,
            badge_cy + badge_r,
            fill="#0F172A",
            outline="#F8FAFC",
            width=1,
        )
        font_sz = max(6, int(7.5 * scale))
        c.create_text(
            cx,
            badge_cy,
            text=f"{person.dst}",
            fill="#FFFFFF",
            font=("Segoe UI", font_sz, "bold"),
        )

    def _draw_3d_building(
        self,
        center_x: float,
        top_y: float,
        bottom_y: float,
        building_width: float,
        title: str,
        accent_color: str,
        badge_bg: str,
        snap: BuildingSnapshot,
        floors: list[int],
    ) -> None:
        """Render a single 3D isometric building with floor slabs, glass shafts, and riders."""
        c = self.canvas
        num_floors = len(floors)
        if num_floors == 0:
            return

        floor_to_rank = {f: idx for idx, f in enumerate(floors)}
        total_h = bottom_y - top_y
        row_h = total_h / num_floors
        sprite_scale = max(0.55, min(1.05, row_h / 30.0))

        # 3D isometric extrusion vector (up and right)
        iso_dx = min(26.0, building_width * 0.08)
        iso_dy = -min(14.0, row_h * 0.45)

        elevators = self.facade.config.building.elevators
        num_elev = max(len(elevators), 1)

        # Horizontal proportions: [Left Lobby Slabs] | [Glass Elevator Shafts] | [Right Core Wall + Floor Badges]
        lobby_w = building_width * 0.42
        shafts_w = building_width * 0.42
        core_w = building_width * 0.16

        left_x = center_x - building_width * 0.5
        shaft_start_x = left_x + lobby_w
        core_start_x = shaft_start_x + shafts_w
        right_x = core_start_x + core_w

        # Title above the 3D building
        c.create_text(
            center_x + iso_dx * 0.4,
            top_y - 26,
            text=title,
            fill=accent_color,
            font=("Segoe UI", 13, "bold"),
        )

        # 1. Right Core Wall (3D box: front face + right depth face + top roof)
        # Front face of core wall
        c.create_rectangle(
            core_start_x,
            top_y,
            right_x,
            bottom_y,
            fill="#E2E8F0",
            outline="#CBD5E1",
        )
        # Right 3D side wall
        c.create_polygon(
            right_x, top_y,
            right_x + iso_dx, top_y + iso_dy,
            right_x + iso_dx, bottom_y + iso_dy,
            right_x, bottom_y,
            fill="#CBD5E1",
            outline="#94A3B8",
        )
        # Roof cap across shafts + core
        c.create_polygon(
            shaft_start_x, top_y,
            shaft_start_x + iso_dx, top_y + iso_dy,
            right_x + iso_dx, top_y + iso_dy,
            right_x, top_y,
            fill=accent_color,
            outline="#F8FAFC",
        )

        # 2. Back wall behind glass shafts
        c.create_rectangle(
            shaft_start_x,
            top_y,
            core_start_x,
            bottom_y,
            fill="#334155",
            outline="#475569",
        )

        # 3. Floor slabs (lobbies) + Floor number badges on right core + Waiting passengers
        for f in floors:
            r = floor_to_rank[f]
            y_bot = bottom_y - r * row_h
            y_top = y_bot - row_h
            y_mid = (y_top + y_bot) * 0.5

            # 3D isometric floor slab sticking out to the left
            slab_dx = iso_dx * 0.75
            slab_dy = iso_dy * 0.75
            # Top surface of floor slab
            c.create_polygon(
                left_x, y_bot,
                left_x + slab_dx, y_bot + slab_dy,
                shaft_start_x + slab_dx, y_bot + slab_dy,
                shaft_start_x, y_bot,
                fill="#F1F5F9",
                outline="#CBD5E1",
            )
            # Front edge thickness of floor slab
            c.create_rectangle(
                left_x,
                y_bot,
                shaft_start_x,
                y_bot + 3,
                fill="#94A3B8",
                outline="",
            )

            # Floor badge on right core wall (like 1F..8F in reference image)
            badge_pad_x = max(3.0, core_w * 0.16)
            badge_h = min(row_h * 0.68, 18.0)
            c.create_rectangle(
                core_start_x + badge_pad_x,
                y_mid - badge_h / 2,
                right_x - badge_pad_x,
                y_mid + badge_h / 2,
                fill=badge_bg,
                outline="",
            )
            c.create_text(
                (core_start_x + right_x) * 0.5,
                y_mid,
                text=f"{f}F",
                fill="#FFFFFF",
                font=("Segoe UI", max(6, int(7.5 * sprite_scale)), "bold"),
            )

            # Waiting passengers standing on this 3D floor slab
            waiting = snap.waiting_by_floor.get(f, [])
            if waiting:
                max_visible = 5
                spacing = min(18.0 * sprite_scale, (lobby_w - 16.0) / max(len(waiting[:max_visible]), 1))
                for idx_p, wp in enumerate(waiting[:max_visible]):
                    px = shaft_start_x - 14.0 - idx_p * spacing
                    py = y_bot - 1.0
                    self._draw_person_sprite(px, py, wp, sprite_scale)

                if len(waiting) > max_visible:
                    c.create_text(
                        left_x + 14,
                        y_mid,
                        text=f"+{len(waiting) - max_visible}",
                        fill="#FBBF24",
                        font=("Segoe UI", 8, "bold"),
                    )

        # 4. Glass Elevator Shafts & Moving Cabins with Onboard Riders
        single_shaft_w = shafts_w / num_elev
        for idx_e, elev in enumerate(elevators):
            sx0 = shaft_start_x + idx_e * single_shaft_w + 3
            sx1 = shaft_start_x + (idx_e + 1) * single_shaft_w - 3
            scx = (sx0 + sx1) * 0.5

            # Subtle horizontal floor dividers inside glass shaft
            for f in floors:
                r = floor_to_rank[f]
                y_bot = bottom_y - r * row_h
                c.create_line(sx0, y_bot, sx1, y_bot, fill="#475569", width=1)

            # Interpolate cabin vertical position
            esnap = snap.elevators[elev.id]
            f_low = int(esnap.current_floor)
            f_high = min(f_low + 1, floors[-1])
            frac = esnap.current_floor - f_low
            r_low = floor_to_rank.get(f_low, 0)
            r_high = floor_to_rank.get(f_high, r_low)
            interp_rank = r_low + (r_high - r_low) * frac

            car_bot = bottom_y - interp_rank * row_h
            car_top = car_bot - row_h * 0.92

            # Cabin interior back & floor
            c.create_rectangle(
                sx0 + 2,
                car_top,
                sx1 - 2,
                car_bot,
                fill="#1E293B",
                outline=accent_color,
                width=2,
            )

            # Draw onboard passengers standing inside the elevator cabin
            riders = snap.onboard_by_elevator.get(elev.id, [])
            if riders:
                max_in_car = 4
                car_inner_w = (sx1 - sx0) - 8
                r_step = car_inner_w / max(len(riders[:max_in_car]), 1)
                for idx_r, rider in enumerate(riders[:max_in_car]):
                    rx = sx0 + 4 + (idx_r + 0.5) * r_step
                    self._draw_person_sprite(rx, car_bot - 1.5, rider, sprite_scale * 0.9)

            # Translucent glass front overlay & door indicator
            if esnap.status == "DOORS_OPEN":
                # Open doors: green side panels
                door_w = (sx1 - sx0) * 0.16
                c.create_rectangle(sx0 + 2, car_top, sx0 + 2 + door_w, car_bot, fill="#10B981", outline="")
                c.create_rectangle(sx1 - 2 - door_w, car_top, sx1 - 2, car_bot, fill="#10B981", outline="")
            else:
                # Closed glass door center seam
                c.create_line(scx, car_top, scx, car_bot, fill="#94A3B8", width=1)

            # Glass shaft outer steel rails
            c.create_rectangle(sx0, top_y, sx1, bottom_y, outline="#94A3B8", width=2)

            # Small elevator label at base of shaft
            c.create_text(
                scx,
                bottom_y + 14,
                text=f"{elev.id}: {int(round(esnap.current_floor))}F",
                fill="#E2E8F0",
                font=("Consolas", 9, "bold"),
            )

    def _draw_race_hud(
        self,
        width: int,
        height: int,
        fcfs_snap: BuildingSnapshot,
        smart_snap: BuildingSnapshot,
    ) -> None:
        """Draw the clean bottom-right 'ELEVATOR RACE' summary card."""
        c = self.canvas
        card_w = 470
        card_h = 168
        x1 = width - 18
        y1 = height - 18
        x0 = x1 - card_w
        y0 = y1 - card_h

        c.create_rectangle(x0 + 4, y0 + 4, x1 + 4, y1 + 4, fill="#090D16", outline="")
        c.create_rectangle(x0, y0, x1, y1, fill="#0F172A", outline="#334155", width=2)

        c.create_text(
            x0 + 14,
            y0 + 20,
            text="ELEVATOR RACE",
            anchor=tk.W,
            fill="#F8FAFC",
            font=("Segoe UI", 10, "bold"),
        )
        c.create_text(
            x0 + 138,
            y0 + 20,
            text=f"Capacity: {self.facade.config.building.elevators[0].max_persons}p",
            anchor=tk.W,
            fill="#F59E0B",
            font=("Segoe UI", 9, "bold"),
        )
        c.create_text(
            x1 - 14,
            y0 + 20,
            text=f"Clock: {self.current_time_s:.1f}s",
            anchor=tk.E,
            fill="#FBBF24",
            font=("Consolas", 10, "bold"),
        )

        fcfs_final = self.results["fcfs"].metrics
        smart_final = self.results["smart_dd"].metrics

        rows = [
            (
                "First Come, First Served",
                "#F87171",
                fcfs_snap,
                fcfs_final,
                y0 + 54,
            ),
            (
                "Smart Destination Dispatch",
                "#34D399",
                smart_snap,
                smart_final,
                y0 + 94,
            ),
        ]

        for label, color, snap, final_m, ry in rows:
            c.create_text(
                x0 + 14,
                ry,
                text=label,
                anchor=tk.W,
                fill=color,
                font=("Segoe UI", 9, "bold"),
            )

            bar_x0 = x0 + 185
            bar_x1 = x0 + 280
            c.create_rectangle(bar_x0, ry - 6, bar_x1, ry + 6, fill="#1E293B", outline="#475569")

            pct = snap.completed_count / max(snap.total_requests, 1)
            fill_w = (bar_x1 - bar_x0) * pct
            if fill_w > 1:
                c.create_rectangle(bar_x0, ry - 6, bar_x0 + fill_w, ry + 6, fill=color, outline="")

            wait_display = (
                final_m.avg_wait_time_s
                if self.current_time_s >= self.race_duration_s
                else snap.live_avg_wait_s
            )
            c.create_text(
                bar_x1 + 10,
                ry,
                text=f"{snap.completed_count}/{snap.total_requests} | AvgWait {wait_display:.1f}s",
                anchor=tk.W,
                fill="#E2E8F0",
                font=("Consolas", 8, "bold"),
            )

        wait_saved_pct = (
            (fcfs_final.avg_wait_time_s - smart_final.avg_wait_time_s)
            / max(fcfs_final.avg_wait_time_s, 1e-6)
        ) * 100.0
        stops_saved = fcfs_final.total_stops - smart_final.total_stops

        c.create_line(x0 + 14, y0 + 122, x1 - 14, y0 + 122, fill="#1E293B", width=1)
        c.create_text(
            x0 + 14,
            y0 + 142,
            text=(
                f"SmartDD Saves:  -{wait_saved_pct:.0f}% Passenger Wait  •  "
                f"-{stops_saved} Stops  •  -{fcfs_final.total_floors_traveled - smart_final.total_floors_traveled} Floors"
            ),
            anchor=tk.W,
            fill="#38BDF8",
            font=("Segoe UI", 8, "bold"),
        )

    def _render_frame(self) -> None:
        width = max(self.canvas.winfo_width(), 900)
        height = max(self.canvas.winfo_height(), 600)
        self.canvas.delete("all")

        self.time_label.config(text=f"{self.current_time_s:.1f}s")
        self._draw_3d_stage(width, height)

        floors = self.timelines["smart_dd"].sorted_floors
        fcfs_snap = self.timelines["fcfs"].get_snapshot_at(self.current_time_s)
        smart_snap = self.timelines["smart_dd"].get_snapshot_at(self.current_time_s)

        top_y = 58.0
        bottom_y = height - 185.0  # Leaves clean space for the bottom-right HUD card
        building_w = min(380.0, width * 0.36)

        # Left Building: FCFS
        self._draw_3d_building(
            center_x=width * 0.28,
            top_y=top_y,
            bottom_y=bottom_y,
            building_width=building_w,
            title="First Come, First Served (FCFS)",
            accent_color="#F87171",
            badge_bg="#991B1B",
            snap=fcfs_snap,
            floors=floors,
        )

        # Right Building: SmartDD
        self._draw_3d_building(
            center_x=width * 0.72,
            top_y=top_y,
            bottom_y=bottom_y,
            building_width=building_w,
            title="Smart Destination Dispatch (SmartDD)",
            accent_color="#6EE7B7",
            badge_bg="#065F46",
            snap=smart_snap,
            floors=floors,
        )

        # Bottom-right Elevator Race HUD
        self._draw_race_hud(width, height, fcfs_snap, smart_snap)