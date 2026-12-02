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
from apps.offroad.tracks import MUD, BOOST, LAVA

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
KICK_DEG = 65.0        # leaving a 30 degree ramp at top speed pitches the
KICK_MAX = 65.0        # nose up by this much in total (at most KICK_MAX):
KICK_TAU = 0.35        # lean forward. The spin fades with this time (s).
JUMP_POP = 35.0        # a click jump kicks like a ramp this much steeper
LEDGE_VT = 30.0        # px/s: at least this forward speed off a ledge, so
                       # the truck clears the drop instead of sliding down it

# Difficulty: name, gyro (auto-levelling in the air, degrees/s toward the
# landing slope; the player's lean adds on top), landing angle limits
# (perfect / ok / rough, degrees; beyond rough = crash), landing indicator,
# ramp / jump kick strength (x KICK_DEG)
DIFFS = (
    ("EASY", 60.0, 15, 35, 65, True, 0.6),
    ("NORMAL", 10.0, 10, 20, 35, True, 1.0),
    ("HARD", 0.0, 8, 20, 35, False, 1.0),
)
NORMAL = 1

V_CAP = 112.0          # px/s: never faster on the ground (except on a boost)
PERFECT_BOOST = 1.12   # speed x on a perfect landing
ROUGH_KEEP = 0.45      # speed x on a rough landing

CRASH_MS = 1000        # tumbling before the respawn
RESPAWN_BACK = 18      # degrees back from the crash point
CREST_V = 40.0         # px/s: slower than this never leaves a crest
CREST_K = 2.0          # takeoff when the ground bends this x faster than
                       # gravity can bend the path
FACE_PX = 2.0          # px: flying this far into the ground = hit a face
LAVA_BACK = 30         # degrees back from a lava pit: room to speed up

MUD_V = 32.0           # px/s: mud pulls your speed down to this...
MUD_DRAG = 400.0       # ...this hard (px/s^2)...
MUD_AFTER = 0.6        # ...and for this long after leaving it (s)
BOOST_X = 1.4          # boost pad: cruise speed x this...
BOOST_S = 1.5          # ...for this long (s)
BOOST_ENGINE = 2.0     # engine x this while boosting

GROUND, AIR, CRASHED = range(3)

LAND_NONE, LAND_PERFECT, LAND_OK, LAND_ROUGH, LAND_CRASH = range(5)


class Truck:
    def __init__(self, track, angle, diff=NORMAL):
        self.track = track
        (self.diff_name, self.gyro, self.perfect, self.ok, self.rough,
         self.indicator, self.kick) = DIFFS[diff]
        k = track.land_tol          # slippery planets: cleaner landings
        self.perfect *= k
        self.ok *= k
        self.rough *= k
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
        self.spin = 0.0         # deg/s nose-up from a ramp kick (fades)
        self.mud = 0.0          # s of mud drag left
        self.boost = 0.0        # s of boost left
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
        self._take_off(JUMP_POP)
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

        if self.mud > 0:
            self.mud -= h
        if self.boost > 0:
            self.boost -= h
        if self.state == GROUND:
            kd = tr.kind_at(self.a)
            # (a pit's first slice is still its near rim: on the ground
            # there you have not touched the lava yet)
            if kd == LAVA and tr.kind_at(self.a - 1) == LAVA:
                self._crash()
                return 0.0
            if kd == MUD:
                self.mud = MUD_AFTER
            elif kd == BOOST:
                self.boost = BOOST_S
            s = tr.ground_slope(self.a)
            target = self.level * SPEED_STEP if engine_on else 0.0
            engine = ENGINE
            if self.boost > 0 and target > 0:
                target *= BOOST_X
                engine *= BOOST_ENGINE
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
            if tr.g > TIP_G:            # heavy gravity: a stronger engine,
                lim *= tr.g / TIP_G     # so every hill can still be climbed
            acc = clamp(chase + pull, -BRAKE * lim, engine * lim)
            acc -= pull
            self.v += acc * h
            if self.boost <= 0 and abs(self.v) > V_CAP:
                self.v = V_CAP if self.v > 0 else -V_CAP
            if self.mud > 0 and abs(self.v) > MUD_V:     # stuck in the mud
                drop = MUD_DRAG * h
                if self.v > 0:
                    self.v = max(MUD_V, self.v - drop)
                else:
                    self.v = min(-MUD_V, self.v + drop)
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
                self.tip += TIP_MAX * tr.g / TIP_G * max(0.0, 1 - abs(self.v) / TIP_V) * (
                    1 if self.v > 0 else -1)
                return 0.0
            nr = self.r + (vr + (vt * vt / self.r - tr.g) * h) * h
            ground = tr.surface(na)
            # a crest: the ground bends down faster than gravity can bend
            # our path at this speed -> momentum carries us off it
            bend = (s - tr.ground_slope(na)) * k / h            # deg/s
            hold = tr.g / max(abs(self.v), 1.0) / D2R
            if nr > ground + TAKEOFF_GAP or (nr > ground and abs(self.v) > CREST_V
                                             and bend > hold * CREST_K):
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
            self.tilt += clamp(d, -g, g) + (self.spin - self.tip) * h
            self.spin -= self.spin * h / KICK_TAU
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
                # the ground rose past the truck faster than it fell: it
                # flew into a face (a lava pit's far lip, a spike), not onto
                # the top
                face = ground - self.r > abs(self.vr) * h + FACE_PX
                self.r = ground
                if face:
                    self._crash()
                else:
                    self._land()
            self.a %= 360
        return ang_diff(self.a, a0)

    def _take_off(self, pop=0.0):
        """Now airborne: work out where we will come down. The flight path
        does not depend on the lean, so this is done once per jump."""
        self.state = AIR
        self.tip = 0.0
        # kicker: the ramp throws the nose up, more for a steeper ramp and
        # a faster truck (spin * KICK_TAU = total degrees)
        k = 1 if self.v >= 0 else -1
        up = max(0.0, self.tilt * k) + pop
        kick = min(KICK_MAX, KICK_DEG * up / 30 * abs(self.v) / (LEVEL_MAX * SPEED_STEP))
        kick *= self.kick
        self.spin = kick / KICK_TAU * k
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
        ledge: restarting slowly in front of one would just crash again.
        After lava: LAVA_BACK degrees before the pit, to speed up again."""
        k = self.crash_dir
        tr = self.track
        a = self.a
        dist = RESPAWN_BACK
        for i in range(3):              # in the lava, or on the far lip
            if tr.kind_at(a - i * k) == LAVA:
                a -= i * k
                while tr.kind_at(a) == LAVA:
                    a -= k
                dist = LAVA_BACK
                break
        back = a - dist * k
        for i in range(dist):
            x = back + i * k
            # (a pit's edge is a drop too, but past it is lava)
            if tr.slope(x) * k < -WALL and tr.kind_at(x + 3 * k) != LAVA:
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
        if self.track.kind_at(self.a) == LAVA:
            self._crash()
            return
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
        self.v = clamp(v, -V_CAP, V_CAP)
        self.tilt = s
        self.state = GROUND
        self.slide = SLIDE_S * (1 - self.track.grip)
        if self.jump_buf > 0:          # clicked just before touching down
            self.jump()
