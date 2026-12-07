"""Orbit OffRoad truck physics, in polar coordinates around the planet.

Position: `angle` (degrees, clockwise) and `radius` (distance from the
planet centre). On the ground the truck follows the surface with `speed`
(px/s along it). In the air it is a free body: gravity pulls toward the
centre and its own speed carries it around (`vel_tangent` = sideways,
`vel_radial` = outward). `tilt` is the body angle relative to the local "up"
(+ = nose up); on the ground it follows the slope, in the air the player
leans it. The landing angle decides perfect / ok / rough / crash.

All tuning values are here, in px and seconds.
"""

import math
from core.ui import D2R, clamp, ang_diff
from apps.offroad.tracks import SOIL, MUD, BOOST, LAVA, CRACK

# Gas pedal: the knob sets `level` (0..LEVEL_MAX) and it stays where you
# leave it. Each level is a speed (level x SPEED_STEP on the flat) and an
# engine power: the truck settles where power and drag balance. Like a
# real engine it pulls hard when slow (crawls up any hill) but has little
# to spare when fast: a hill takes speed away and you get it back by
# giving more gas. Faster than the level's speed (you turned the gas down,
# or a downhill) the engine stops pulling (and cools) and the truck
# brakes, harder the further over (0 = full brake: stop and hold). Full
# gas never brakes: downhills speed you up. Mud and sand drag.
SPEED_STEP = 16.0      # px/s: LEVEL_MAX x this = full gas speed on the flat
LEVEL_MIN = 0          # (no brake levels: turning the gas down brakes)
LEVEL_MAX = 6
AIR_DRAG = 1.5         # drag per px/s of speed (everywhere)
ROLL = 10.0            # rolling friction, px/s^2
ENGINE_MAX = 240.0     # full gas force when slow, px/s^2 (x grip: ice spins)
# full gas power: force x speed (balances drag at top speed)
POWER = LEVEL_MAX * SPEED_STEP * (LEVEL_MAX * SPEED_STEP * AIR_DRAG + ROLL)
# share of the power per gas level, so each click adds SPEED_STEP on the flat
GAS_POWER = (0.0, 0.0368, 0.1255, 0.2662, 0.4589, 0.7035, 1.0)
BRAKE = 240.0          # full brake (gas 0, or far too fast), px/s^2
# brake per px/s over the gas level's speed (full brake from 30 px/s over)
BRAKE_PER_SPEED = 8.0
MUD_DRAG = 4.2         # extra drag per px/s in mud: ~40 px/s at full gas
GAS_LAG = 0.8          # s x (1 - grip): on ice the engine answers late
SPEED_MAX = 150.0      # px/s, safety limit on the ground
# s of sliding after a landing, x (1 - grip): on ice the wheels only grip
# again after this
SLIDE_S = 1.0
JUMP_BASE = 50.0       # outward speed added by a jump, px/s ...
JUMP_SPEED = 0.6       # ... plus this x the truck's speed: fast = long jump
# s: a click this long before touching down jumps again right on landing
# (chain jumps)
JUMP_BUFFER = 0.25
R_MAX = 112            # soft ceiling: the screen edge is at 119
LEAN_STEP = 15         # degrees per knob click in the air
PREDICT_STEP = 0.01    # s, landing-spot prediction at takeoff
PREDICT_MAX = 3.0      # s, longest flight considered
TAKEOFF_GAP = 0.6      # px the ground must fall away before we fly
# degrees (= tracks.STEEP): ground steeper than this ahead is a wall
WALL_DEG = 55
BUMP_SPEED = 20.0      # px/s: slower than this a wall only bounces back
# rolling slowly off a ledge (ground dropping steeper than WALL_DEG) tips
# the nose down at up to TIP_MAX deg/s; no tipping from TIP_SPEED px/s on
# (you fly off instead)
TIP_MAX = 350.0
TIP_SPEED = 100.0
TIP_GRAVITY = 260.0    # gravity TIP_MAX is set for (desert)
KICK_DEG = 65.0        # leaving a 30 degree ramp at top speed pitches the
KICK_MAX = 65.0        # nose up by this much in total (at most KICK_MAX):
KICK_TAU = 0.35        # lean forward. The spin fades with this time (s).
JUMP_POP = 35.0        # a click jump kicks like a ramp this much steeper
# px/s: at least this forward speed off a ledge, so the truck clears the
# drop instead of sliding down it
LEDGE_SPEED = 30.0

# Difficulty: name, gyro (auto-levelling in the air, degrees/s toward the
# landing slope; the player's lean adds on top; the player can turn it
# off), landing angle limits (perfect / ok / rough, degrees; beyond
# rough = crash), ramp / jump kick strength (x KICK_DEG), engine heating
# (x HEAT_RATE; the ghosts' - the player's is the HEAT option: x1 or off)
DIFFICULTIES = (
    ("EASY", 60.0, 12, 25, 50, 0.6, 0.7),
    ("NORMAL", 25.0, 10, 20, 45, 1.0, 1.0),
    ("HARD", 15.0, 6, 14, 28, 1.0, 1.25),
)
NORMAL = 1

OK_KEEP = 0.8          # speed x on an ok landing (perfect keeps it all)
ROUGH_KEEP = 0.5       # speed x on a rough landing

CRASH_MS = 1000        # tumbling before the respawn
RESPAWN_BACK = 18      # degrees back from the crash point
CREST_SPEED = 40.0         # px/s: slower than this never leaves a crest
# takeoff when the ground bends this x faster than gravity can bend the path
CREST_BEND = 2.0
FACE_PX = 2.0          # px: flying this far into the ground = hit a face
LAVA_BACK = 30         # degrees back from a lava pit / cracks: run-up
GAP_BACK = 30          # ...and this much more before a lava gap's ramp
# px/s: cracked ground breaks under a faster truck (gas 3 is 48 on the
# flat): slow down or jump it
CRACK_SPEED = 56.0
# after a crash on cracks the gas drops to this (32 px/s on the flat; at
# most ~52 on the cracks, even downhill), so the restart doesn't break
# them again
CRACK_LEVEL = 2
# degrees: the HUD warns TOO FAST (an option) when cracks are this close
# ahead and you are over CRACK_SPEED
CRACK_WARN = 40

BOOST_S = 1.0          # boost pad: this long (s)...
BOOST_ENGINE = 1.6     # ...the engine has this x full power

# Engine heat (0..1): high gas heats the engine, low gas cools it. At 1 it
# overheats and stalls (no power) for STALL_S, then restarts at HEAT_RESTART.
# Per second, by pedal level 0..LEVEL_MAX (heating x difficulty); faster
# than the level's speed the engine is not pulling and cools like at gas 0:
HEAT_RATE = (-0.25, -0.25, -0.2, -0.15, -0.1, 0.04, 0.14)
STALL_S = 2.0
HEAT_RESTART = 0.5

GROUND, AIR, CRASHED = range(3)

LAND_NONE, LAND_PERFECT, LAND_OK, LAND_ROUGH, LAND_CRASH = range(5)
OVERHEAT = 5           # advance(): the engine has just stalled


class Truck:
    """One truck's state and physics; step() advances it."""

    def __init__(self, track, angle, difficulty=NORMAL):
        self.track = track
        (self.difficulty_name, self.gyro, self.perfect_limit, self.ok_limit,
         self.rough_limit, self.kick_factor,
         self.heat_factor) = DIFFICULTIES[difficulty]
        tolerance = track.land_tol      # slippery planets: cleaner landings
        self.perfect_limit *= tolerance
        self.ok_limit *= tolerance
        self.rough_limit *= tolerance
        self.level = 0          # gas pedal (below 0 = brake)
        self.heat = 0.0         # engine heat 0..1 (1 = overheated)
        self.stall = 0.0        # s the overheated engine is still off
        self.respawn(angle)
        self.progress = 0.0     # degrees driven, unwrapped (laps = /360)
        self.last_land = LAND_NONE   # set on each landing, read by the game

    def respawn(self, angle):
        """Put the truck standing still on the ground at `angle`."""
        self.angle = angle % 360
        self.radius = self.track.surface(self.angle)
        self.speed = 0.0
        self.vel_tangent = self.vel_radial = 0.0
        self.tilt = self.track.ground_slope(self.angle)
        self.state = GROUND
        self.crash_ms = 0
        self.jump_buffer = 0.0
        self.slide = 0.0
        self.tip_rate = 0.0
        self.spin = 0.0         # deg/s nose-up from a ramp kick (fades)
        self.gas = 0.0          # what the engine gives (lags on ice)
        self.over = False       # faster than the gas level's speed...
        self.braking = False    # ...and below full gas: braking
        self.boost = 0.0        # s of boost left
        self.land_angle = self.angle
        self.land_slope = self.tilt
        # the angle whose ground slope is in _slope_cache
        self._slope_cache_angle = -1.0
        self._slope_cache = 0.0

    # ---------- input ----------
    def knob(self, steps):
        """Knob clicks: the gas on the ground, the lean in the air."""
        if self.state == GROUND:
            self.level = clamp(self.level + steps, LEVEL_MIN, LEVEL_MAX)
        elif self.state == AIR:
            # turn the knob the way you want the truck to rotate:
            # clockwise = nose down while driving clockwise
            self.tilt = clamp(self.tilt - steps * LEAN_STEP, -180, 180)

    def set_level(self, steps):
        """Gas pedal change that also works in the air (countdown)."""
        self.level = clamp(self.level + steps, LEVEL_MIN, LEVEL_MAX)

    def jump(self):
        """Jump now (on the ground) or right on landing (in the air); True if
        it jumped."""
        if self.state == AIR:
            self.jump_buffer = JUMP_BUFFER      # jump again when we land
            return False
        if self.state != GROUND:
            return False
        pitch = self.tilt * D2R
        self.vel_tangent = self.speed * math.cos(pitch)
        self.vel_radial = (self.speed * math.sin(pitch) + JUMP_BASE +
                           JUMP_SPEED * abs(self.speed))
        self.jump_buffer = 0.0
        self._take_off(JUMP_POP)
        return True

    # ---------- simulation ----------
    def advance(self, dt_s, substeps=1):
        """Drive for dt_s seconds in `substeps` steps: adds up `progress`
        and sets last_land on each landing. Returns the last event in that
        time: a LAND_ grade, OVERHEAT (the engine has just stalled; it wins
        over a landing in the same step) or LAND_NONE."""
        step_s = dt_s / substeps
        event = LAND_NONE
        for _ in range(substeps):
            self.last_land = LAND_NONE
            stalled = self.stall > 0
            self.progress += self.step(step_s)
            if self.last_land != LAND_NONE:
                event = self.last_land
            if self.stall > 0 and not stalled:
                event = OVERHEAT
        return event

    def step(self, step_s, engine_on=True):
        """One raw physics step of step_s seconds (advance() is the usual
        way to drive). Returns degrees moved (for lap progress)."""
        track = self.track
        start_angle = self.angle
        if self.state == CRASHED:
            self.crash_ms -= step_s * 1000
            self.tilt += 720 * step_s          # tumble
            if self.crash_ms <= 0:
                crash_angle = self.angle
                self.respawn(self._respawn_spot())
                if self.crash_crack:
                    self.level = min(self.level, CRACK_LEVEL)
                return ang_diff(self.angle, crash_angle)
            return 0.0

        if self.boost > 0:
            self.boost -= step_s
        # engine heat (also in the air: the engine keeps running)
        if self.stall > 0:
            self.stall -= step_s
            self.heat -= (1 - HEAT_RESTART) / STALL_S * step_s
        else:
            heat_rate = HEAT_RATE[0 if self.over else self.level - LEVEL_MIN]
            if heat_rate > 0:
                heat_rate *= self.heat_factor
            self.heat = max(0.0, self.heat + heat_rate * step_s)
            if self.heat >= 1:
                self.heat = 1.0
                self.stall = STALL_S
        if self.state == GROUND:
            kind = track.kind_at(self.angle)
            # (a pit's first slice is still its near rim: on the ground
            # there you have not touched the lava yet)
            if kind == LAVA and track.kind_at(self.angle - 1) == LAVA:
                self._crash()
                return 0.0
            if kind == BOOST:
                self.boost = BOOST_S
            # (the slope under us was worked out by the last step)
            if self._slope_cache_angle == self.angle:
                slope = self._slope_cache
            else:
                slope = track.ground_slope(self.angle)
            # gravity along the slope
            pull = track.gravity * math.sin(slope * D2R)
            # the engine (and the brake) follows the pedal, late on ice
            want = self.level
            lag = GAS_LAG * (1 - track.grip)
            if lag > 0:
                self.gas += (want - self.gas) * min(1.0, step_s / lag)
            else:
                self.gas = want
            speed = self.speed
            grip = (1 + track.grip) / 2        # ice: wheels spin / slide
            gas = max(0.0, self.gas)           # (fractional while it lags)
            # faster than the gas level's speed: the engine stops pulling,
            # and below full gas the truck brakes
            boost = BOOST_ENGINE if self.boost > 0 else 1.0
            # (at full gas a boost carries you past top speed; below, it
            # only pulls harder up to the gas level's speed)
            top = boost if gas > LEVEL_MAX - 0.01 else 1.0
            over = abs(speed) - gas * SPEED_STEP * top
            self.over = over > 0
            self.braking = self.over and gas < LEVEL_MAX - 0.01
            force = brake = 0.0
            if self.slide > 0:                     # just landed on ice
                self.slide -= step_s
            elif self.braking:
                brake = (BRAKE if gas < 0.01 else
                         min(BRAKE, BRAKE_PER_SPEED * over))
                brake *= grip
            elif not self.over:
                level_i = min(int(gas), LEVEL_MAX - 1)
                power_below = GAS_POWER[level_i]
                power_above = GAS_POWER[level_i + 1]
                gas = (power_below +
                       (power_above - power_below) * (gas - level_i))
                engine_boost = boost if gas > 0 else 1.0
                # (full grip-limited pull when slow at any gas: gas 1 pulls
                # away and crawls up hills; the gas sets the power)
                force = min(ENGINE_MAX * grip * engine_boost,
                            gas * engine_boost * POWER / max(1.0, abs(speed)))
            if self.stall > 0 or not engine_on:    # overheated: brakes only
                force = 0.0
            drag = track.drag + (MUD_DRAG if kind == MUD else 0.0)
            if self.slide <= 0:                    # (a slide keeps its speed)
                drag += AIR_DRAG
            speed += (force - pull - drag * speed) * step_s
            # friction and brakes slow you down but never push you back
            friction = (ROLL + brake) * step_s
            if speed > friction:
                speed -= friction
            elif speed < -friction:
                speed += friction
            else:
                speed = 0.0
            self.speed = clamp(speed, -SPEED_MAX, SPEED_MAX)
            if kind == CRACK and abs(self.speed) > CRACK_SPEED:
                self._crash()                      # the cracks break
                return 0.0
            # move as a free body from the ground along the slope...
            vel_tangent = self.speed * math.cos(slope * D2R)
            vel_radial = self.speed * math.sin(slope * D2R)
            next_angle = self.angle + vel_tangent * step_s / self.radius / D2R
            # a wall ahead: crash into it, or bounce back when crawling.
            # "Ahead" depends on the direction of travel.
            # (only if the ground ahead is higher: on top of a pit's far
            # rim the wall is behind you)
            next_slope = track.slope(next_angle)
            ahead = 1 if self.speed > 0 else -1
            if (self.speed != 0 and next_slope * ahead > WALL_DEG and
                    track.height(next_angle) > track.height(self.angle)):
                if abs(self.speed) > BUMP_SPEED:
                    self._crash()
                else:
                    self.speed = -self.speed * 0.5
                return 0.0
            # a ledge ahead (ramp edge): roll off it. Slowly,
            # the front goes over first and the truck tips nose down.
            direction = 1 if self.speed > 0 else -1
            if (self.speed != 0 and next_slope * direction < -WALL_DEG and
                    track.height(next_angle) < track.height(self.angle)):
                # leave along the ground we were on, not along the drop
                slope = track.slope(self.angle - direction)
                vel_tangent = self.speed * math.cos(slope * D2R)
                vel_radial = self.speed * math.sin(slope * D2R)
                if abs(vel_tangent) < LEDGE_SPEED:
                    vel_tangent = LEDGE_SPEED * direction
                self.vel_tangent, self.vel_radial = vel_tangent, vel_radial
                self.angle = next_angle % 360
                self.tilt = slope
                self._take_off()
                # gravity tips the truck: slower in low gravity
                slow = max(0.0, 1 - abs(self.speed) / TIP_SPEED)
                tip = TIP_MAX * track.gravity / TIP_GRAVITY * slow
                self.tip_rate += tip if self.speed > 0 else -tip
                return 0.0
            # gravity against the outward pull of going round
            fall = vel_tangent * vel_tangent / self.radius - track.gravity
            next_radius = (self.radius +
                           (vel_radial + fall * step_s) * step_s)
            ground = track.surface(next_angle)
            # a crest: the ground bends down faster than gravity can bend
            # our path at this speed -> momentum carries us off it
            next_ground = track.ground_slope(next_angle, next_slope)
            bend = (slope - next_ground) * direction / step_s   # deg/s
            hold = track.gravity / max(abs(self.speed), 1.0) / D2R
            if next_radius > ground + TAKEOFF_GAP or (
                    next_radius > ground and abs(self.speed) > CREST_SPEED and
                    bend > hold * CREST_BEND):
                # ...the ground falls away faster than we do: take off
                self.angle, self.radius = next_angle, next_radius
                self.vel_tangent = vel_tangent
                self.vel_radial = vel_radial + (
                    vel_tangent * vel_tangent / self.radius -
                    track.gravity) * step_s
                self.tilt = slope
                self._take_off()
            else:
                self.angle, self.radius = next_angle % 360, ground
                self.tilt = next_ground
                self._slope_cache_angle = self.angle
                self._slope_cache = next_ground
        else:  # AIR
            radius = self.radius
            if self.jump_buffer > 0:
                self.jump_buffer -= step_s
            # gyro: turn slowly toward the slope we are going to land on
            slope_error = ang_diff(self.land_slope, self.tilt)
            max_turn = self.gyro * step_s
            self.tilt += (clamp(slope_error, -max_turn, max_turn) +
                          (self.spin - self.tip_rate) * step_s)
            self.spin -= self.spin * step_s / KICK_TAU
            # gravity + spin
            self.vel_radial += (self.vel_tangent * self.vel_tangent / radius -
                                track.gravity) * step_s
            # angular momentum
            self.vel_tangent -= (self.vel_radial * self.vel_tangent / radius *
                                 step_s)
            self.angle += self.vel_tangent * step_s / radius / D2R
            self.radius += self.vel_radial * step_s
            if self.radius > R_MAX:           # keep the truck on the screen
                self.radius = R_MAX
                if self.vel_radial > 0:
                    self.vel_radial = 0.0
            ground = track.surface(self.angle)
            if self.radius <= ground:
                # the ground rose past the truck faster than it fell: it
                # flew into a face (a lava pit's far lip), not onto
                # the top
                face = (ground - self.radius >
                        abs(self.vel_radial) * step_s + FACE_PX)
                self.radius = ground
                if face:
                    self._crash()
                else:
                    self._land()
            self.angle %= 360
        return ang_diff(self.angle, start_angle)

    def _take_off(self, pop=0.0):
        """Now airborne: work out where we will come down. The flight path
        does not depend on the lean, so this is done once per jump."""
        self.state = AIR
        self.tip_rate = 0.0
        # kicker: the ramp throws the nose up, more for a steeper ramp and
        # a faster truck (spin * KICK_TAU = total degrees)
        direction = 1 if self.speed >= 0 else -1
        up = max(0.0, self.tilt * direction) + pop
        kick = KICK_DEG * up / 30 * abs(self.speed)
        kick = min(KICK_MAX, kick / (LEVEL_MAX * SPEED_STEP))
        kick *= self.kick_factor
        self.spin = kick / KICK_TAU * direction
        track = self.track
        angle, radius = self.angle, self.radius
        vel_tangent, vel_radial = self.vel_tangent, self.vel_radial
        step_s = PREDICT_STEP
        for _ in range(int(PREDICT_MAX / step_s)):
            vel_radial += (vel_tangent * vel_tangent / radius -
                           track.gravity) * step_s
            vel_tangent -= vel_radial * vel_tangent / radius * step_s
            angle += vel_tangent * step_s / radius / D2R
            radius += vel_radial * step_s
            if radius > R_MAX:
                radius = R_MAX
                if vel_radial > 0:
                    vel_radial = 0.0
            if radius <= track.surface(angle):
                break
        self.land_angle = angle % 360
        self.land_slope = track.wide_slope(angle)

    def _grade(self, slope_error):
        if slope_error <= self.perfect_limit:
            return LAND_PERFECT
        if slope_error <= self.ok_limit:
            return LAND_OK
        if slope_error <= self.rough_limit:
            return LAND_ROUGH
        return LAND_CRASH

    def landing_grade(self):
        """How a landing would go right now (LAND_PERFECT .. LAND_CRASH),
        judged against the predicted landing spot. Shown on the wheels."""
        return self._grade(abs(ang_diff(self.tilt, self.land_slope)))

    def _respawn_spot(self):
        """RESPAWN_BACK degrees back from the crash, but never behind a
        ledge: restarting slowly in front of one would just crash again.
        After lava or cracks: LAVA_BACK degrees before them, to get going
        again."""
        direction = self.crash_dir
        track = self.track
        angle = self.angle
        dist = RESPAWN_BACK
        for i in range(3):              # in the lava / cracks, or just past
            kind = track.kind_at(angle - i * direction)
            if kind == LAVA or kind == CRACK:
                angle -= i * direction
                while track.kind_at(angle) == kind:
                    angle -= direction
                dist = LAVA_BACK
                # a lava gap: its ramp is right before it, start before
                # the ramp with room to speed up
                for gap in track.gaps:
                    if abs(ang_diff(gap[0], angle)) < 3:
                        dist += GAP_BACK
                break
        back = angle - dist * direction
        # (never behind another lava pit: restart just past it)
        back_start = back
        for i in range(dist):
            if track.kind_at(back_start + i * direction) == LAVA:
                back = back_start + (i + 4) * direction
        for i in range(dist):
            spot = back + i * direction
            # (a pit's edge is a drop too, but past it is lava)
            past = spot + 3 * direction
            if (track.slope(spot) * direction < -WALL_DEG and
                    track.kind_at(past) != LAVA):
                return past                     # just past the drop
        # never on (or right in front of) lava or cracks
        for _ in range(60):
            if all(track.kind_at(back + i * direction) in (SOIL, MUD, BOOST)
                   for i in range(-2, 6)):
                break
            back -= direction
        return back

    def _crash(self):
        moving = self.speed if self.state == GROUND else self.vel_tangent
        self.crash_dir = -1 if moving < 0 else 1
        self.crash_crack = self.track.kind_at(self.angle) == CRACK
        self.state = CRASHED
        self.crash_ms = CRASH_MS
        self.speed = 0.0
        self.last_land = LAND_CRASH

    def _land(self):
        kind = self.track.kind_at(self.angle)
        if kind == LAVA:
            self._crash()
            return
        slope = self.track.wide_slope(self.angle)      # under both wheels
        grade = self._grade(abs(ang_diff(self.tilt, slope)))
        # speed along the ground after landing
        slope_rad = slope * D2R
        speed = (self.vel_tangent * math.cos(slope_rad) +
                 self.vel_radial * math.sin(slope_rad))
        # (cracked ground breaks under a fast landing, like under fast wheels)
        if grade == LAND_CRASH or (kind == CRACK and abs(speed) > CRACK_SPEED):
            self._crash()
            return
        if grade == LAND_PERFECT:
            self.last_land = LAND_PERFECT
        elif grade == LAND_OK:
            speed *= OK_KEEP
            self.last_land = LAND_OK
        else:
            speed *= ROUGH_KEEP
            self.last_land = LAND_ROUGH
        self.speed = clamp(speed, -SPEED_MAX, SPEED_MAX)
        self.tilt = slope
        self.state = GROUND
        self.slide = SLIDE_S * (1 - self.track.grip)
        if self.jump_buffer > 0:          # clicked just before touching down
            self.jump()
