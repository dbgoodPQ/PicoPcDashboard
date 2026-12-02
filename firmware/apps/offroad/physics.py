# Orbit OffRoad truck physics, in polar coordinates around the planet.
#
# Position: angle `a` (degrees, clockwise) and distance `r` from the
# planet centre. On the ground the truck follows the surface with speed
# `v` (px/s along it). In the air it is a free body: gravity pulls toward
# the centre and its own speed carries it around (vt = sideways, vr =
# outward). `tilt` is the body angle relative to the local "up"
# (+ = nose up); on the ground it follows the slope, in the air the player
# leans it. The landing angle decides perfect / ok / rough / crash.
#
# All tuning values are here, in px and seconds.

import math
from core.ui import D2R, clamp, ang_diff

SPEED_STEP = 16.0      # px/s per cruise level
LEVEL_MIN = -2         # reverse levels
LEVEL_MAX = 6
ENGINE = 170.0         # max acceleration toward the cruise speed, px/s^2
BRAKE = 220.0          # max deceleration toward the cruise speed
CRUISE_GAIN = 4.0      # how hard the engine chases the cruise speed
SLIDE_S = 1.0          # s of sliding after a landing, x (1 - grip): on ice
                       # the cruise control only grips again after this
JUMP_BASE = 50.0       # outward speed added by a jump, px/s ...
JUMP_SPEED = 0.6       # ... plus this x the truck's speed: fast = long jump
JUMP_BUFFER = 0.25     # s: a click this long before touching down jumps
                       # again right on landing (chain jumps)
R_MAX = 112            # soft ceiling: the screen edge is at 119
LEAN_STEP = 15         # degrees per knob click in the air
PREDICT_STEP = 0.01    # s, landing-spot prediction at takeoff
PREDICT_MAX = 3.0      # s, longest flight considered
TAKEOFF_GAP = 0.6      # px the ground must fall away before we fly
WALL = 55              # degrees (= tracks.STEEP): ground steeper than this ahead is a wall
BUMP_V = 20.0          # px/s: slower than this a wall only bounces you back
TIP_MAX = 350.0        # deg/s: rolling slowly off a ledge (ground dropping
TIP_V = 100.0          # steeper than WALL) tips the nose down; no tipping
                       # from TIP_V px/s on (you fly off instead)
TIP_G = 260.0          # gravity TIP_MAX is set for (desert)
LEDGE_VT = 30.0        # px/s: at least this forward speed off a ledge, so
                       # the truck clears the drop instead of sliding down it

# Difficulty: name, gyro (auto-levelling in the air, degrees/s toward the
# landing slope; the player's lean adds on top), landing angle limits
# (perfect / ok / rough, degrees; beyond rough = crash), landing indicator
DIFFS = (
    ("EASY", 60.0, 15, 35, 65, True),
    ("NORMAL", 10.0, 10, 20, 35, True),
    ("HARD", 0.0, 8, 20, 35, False),
)
NORMAL = 1

PERFECT_BOOST = 1.12   # speed x on a perfect landing
ROUGH_KEEP = 0.45      # speed x on a rough landing

CRASH_MS = 1000        # tumbling before the respawn
RESPAWN_BACK = 18      # degrees back from the crash point

GROUND, AIR, CRASHED = range(3)

LAND_NONE, LAND_PERFECT, LAND_OK, LAND_ROUGH, LAND_CRASH = range(5)


class Truck:
    def __init__(self, track, angle, diff=NORMAL):
        self.track = track
        (self.diff_name, self.gyro, self.perfect, self.ok, self.rough,
         self.indicator) = DIFFS[diff]
        self.level = 0          # cruise control level
        self.respawn(angle)
        self.progress = 0.0     # degrees driven, unwrapped (laps = /360)
        self.last_land = LAND_NONE   # set on each landing, read by the game

    def respawn(self, angle):
        self.a = angle % 360
        self.r = self.track.surface(self.a)
        self.v = 0.0
        self.vt = self.vr = 0.0
        self.tilt = self.track.ground_slope(self.a)
        self.state = GROUND
        self.crash_ms = 0
        self.jump_buf = 0.0
        self.slide = 0.0
        self.tip = 0.0
        self.land_a = self.a
        self.land_slope = self.tilt

    # ---------- input ----------
    def knob(self, steps):
        if self.state == GROUND:
            self.level = clamp(self.level + steps, LEVEL_MIN, LEVEL_MAX)
        elif self.state == AIR:
            # turn the knob the way you want the truck to rotate:
            # clockwise = nose down while driving clockwise
            self.tilt = clamp(self.tilt - steps * LEAN_STEP, -180, 180)

    def set_level(self, steps):
        """Cruise level change that also works in the air (countdown)."""
        self.level = clamp(self.level + steps, LEVEL_MIN, LEVEL_MAX)

    def jump(self):
        if self.state == AIR:
            self.jump_buf = JUMP_BUFFER      # jump again when we land
            return False
        if self.state != GROUND:
            return False
        s = self.tilt * D2R
        self.vt = self.v * math.cos(s)
        self.vr = self.v * math.sin(s) + JUMP_BASE + JUMP_SPEED * abs(self.v)
        self.jump_buf = 0.0
        self._take_off()
        return True

    # ---------- simulation ----------
    def step(self, h, engine_on=True):
        """Advance h seconds. Returns degrees moved (for lap progress)."""
        tr = self.track
        a0 = self.a
        if self.state == CRASHED:
            self.crash_ms -= h * 1000
            self.tilt += 720 * h          # tumble
            if self.crash_ms <= 0:
                a_crash = self.a
                self.respawn(self._respawn_spot())
                return ang_diff(self.a, a_crash)
            return 0.0

        if self.state == GROUND:
            s = tr.ground_slope(self.a)
            target = self.level * SPEED_STEP if engine_on else 0.0
            pull = tr.g * math.sin(s * D2R)        # gravity along the slope
            # cruise control: hold the speed, pushing harder uphill (up to
            # the engine's limit) and braking downhill. Low grip (ice):
            # speed changes slowly, and not at all while sliding.
            if self.slide > 0:
                self.slide -= h
                chase = 0.0
            else:
                chase = (target - self.v) * CRUISE_GAIN * tr.grip
            # weak engine / brakes on low grip: you speed up downhill and
            # slow down uphill whatever the cruise control wants
            lim = (1 + tr.grip) / 2
            acc = clamp(chase + pull, -BRAKE * lim, ENGINE * lim)
            acc -= pull
            self.v += acc * h
            # move as a free body from the ground along the slope...
            vt = self.v * math.cos(s * D2R)
            vr = self.v * math.sin(s * D2R)
            na = self.a + vt * h / self.r / D2R
            # a wall ahead (rock spike): crash into it, or bounce back
            # when crawling. "Ahead" depends on the direction of travel.
            if self.v != 0 and tr.slope(na) * (1 if self.v > 0 else -1) > WALL:
                if abs(self.v) > BUMP_V:
                    self._crash()
                else:
                    self.v = -self.v * 0.5
                return 0.0
            # a ledge ahead (ramp edge, back of a spike): roll off it. Slowly,
            # the front goes over first and the truck tips nose down.
            k = 1 if self.v > 0 else -1
            if (self.v != 0 and tr.slope(na) * k < -WALL and
                    tr.height(na) < tr.height(self.a)):
                # leave along the ground we were on, not along the drop
                s = tr.slope(self.a - k)
                vt = self.v * math.cos(s * D2R)
                vr = self.v * math.sin(s * D2R)
                if abs(vt) < LEDGE_VT:
                    vt = LEDGE_VT * k
                self.vt, self.vr = vt, vr
                self.a = na % 360
                self.tilt = s
                self._take_off()
                # gravity tips the truck: slower in low gravity
                self.tip = TIP_MAX * tr.g / TIP_G * max(0.0, 1 - abs(self.v) / TIP_V) * (
                    1 if self.v > 0 else -1)
                return 0.0
            nr = self.r + (vr + (vt * vt / self.r - tr.g) * h) * h
            ground = tr.surface(na)
            if nr > ground + TAKEOFF_GAP:
                # ...the ground falls away faster than we do: take off
                self.a, self.r = na, nr
                self.vt, self.vr = vt, vr + (vt * vt / self.r - tr.g) * h
                self.tilt = s
                self._take_off()
            else:
                self.a, self.r = na % 360, ground
                self.tilt = tr.ground_slope(self.a)
        else:  # AIR
            r = self.r
            if self.jump_buf > 0:
                self.jump_buf -= h
            # gyro: turn slowly toward the slope we are going to land on
            d = ang_diff(self.land_slope, self.tilt)
            g = self.gyro * h
            self.tilt += clamp(d, -g, g) - self.tip * h
            self.vr += (self.vt * self.vt / r - tr.g) * h   # gravity + spin
            self.vt -= self.vr * self.vt / r * h            # angular momentum
            self.a += self.vt * h / r / D2R
            self.r += self.vr * h
            if self.r > R_MAX:           # keep the truck on the screen
                self.r = R_MAX
                if self.vr > 0:
                    self.vr = 0.0
            ground = tr.surface(self.a)
            if self.r <= ground:
                self.r = ground
                self._land()
            self.a %= 360
        return ang_diff(self.a, a0)

    def _take_off(self):
        """Now airborne: work out where we will come down. The flight path
        does not depend on the lean, so this is done once per jump."""
        self.state = AIR
        self.tip = 0.0
        tr = self.track
        a, r, vt, vr = self.a, self.r, self.vt, self.vr
        h = PREDICT_STEP
        for _ in range(int(PREDICT_MAX / h)):
            vr += (vt * vt / r - tr.g) * h
            vt -= vr * vt / r * h
            a += vt * h / r / D2R
            r += vr * h
            if r > R_MAX:
                r = R_MAX
                if vr > 0:
                    vr = 0.0
            if r <= tr.surface(a):
                break
        self.land_a = a % 360
        self.land_slope = tr.wide_slope(a)

    def _grade(self, d):
        if d <= self.perfect:
            return LAND_PERFECT
        if d <= self.ok:
            return LAND_OK
        if d <= self.rough:
            return LAND_ROUGH
        return LAND_CRASH

    def landing_grade(self):
        """How a landing would go right now (LAND_PERFECT .. LAND_CRASH),
        judged against the predicted landing spot. Shown on the wheels."""
        return self._grade(abs(ang_diff(self.tilt, self.land_slope)))

    def _respawn_spot(self):
        """RESPAWN_BACK degrees back from the crash, but never behind a
        ledge: restarting slowly in front of one would just crash again."""
        k = self.crash_dir
        tr = self.track
        back = self.a - RESPAWN_BACK * k
        for i in range(RESPAWN_BACK):
            x = back + i * k
            if tr.slope(x) * k < -WALL:
                return x + 3 * k          # just past the drop
        return back

    def _crash(self):
        moving = self.v if self.state == GROUND else self.vt
        self.crash_dir = -1 if moving < 0 else 1
        self.state = CRASHED
        self.crash_ms = CRASH_MS
        self.v = 0.0
        self.last_land = LAND_CRASH

    def _land(self):
        s = self.track.wide_slope(self.a)      # under both wheels
        grade = self._grade(abs(ang_diff(self.tilt, s)))
        # speed along the ground after landing
        sr = s * D2R
        v = self.vt * math.cos(sr) + self.vr * math.sin(sr)
        if grade == LAND_CRASH:
            self._crash()
            return
        if grade == LAND_PERFECT:
            v *= PERFECT_BOOST
            self.last_land = LAND_PERFECT
        elif grade == LAND_OK:
            self.last_land = LAND_OK
        else:
            v *= ROUGH_KEEP
            self.last_land = LAND_ROUGH
        self.v = v
        self.tilt = s
        self.state = GROUND
        self.slide = SLIDE_S * (1 - self.track.grip)
        if self.jump_buf > 0:          # clicked just before touching down
            self.jump()
