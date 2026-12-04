"""Orbit OffRoad truck physics, in polar coordinates around the planet.

Position: angle `a` (degrees, clockwise) and distance `r` from the
planet centre. On the ground the truck follows the surface with speed
`v` (px/s along it). In the air it is a free body: gravity pulls toward
the centre and its own speed carries it around (vt = sideways, vr =
outward). `tilt` is the body angle relative to the local "up"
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
AIR_K = 1.5            # drag per px/s of speed (everywhere)
ROLL = 10.0            # rolling friction, px/s^2
ENGINE_MAX = 240.0     # full gas force when slow, px/s^2 (x grip: ice spins)
# full gas power: force x speed (balances drag at top speed)
POWER = LEVEL_MAX * SPEED_STEP * (LEVEL_MAX * SPEED_STEP * AIR_K + ROLL)
# share of the power per gas level, so each click adds SPEED_STEP on the flat
GAS_POWER = (0.0, 0.0368, 0.1255, 0.2662, 0.4589, 0.7035, 1.0)
BRAKE = 240.0          # full brake (gas 0, or far too fast), px/s^2
BRAKE_K = 8.0          # brake per px/s over the gas level's speed (full
#                        brake from 30 px/s over)
MUD_K = 4.2            # extra drag per px/s in mud: ~40 px/s at full gas
GAS_LAG = 0.8          # s x (1 - grip): on ice the engine answers late
V_MAX = 150.0          # px/s, safety limit on the ground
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
WALL = 55
BUMP_V = 20.0          # px/s: slower than this a wall only bounces you back
# rolling slowly off a ledge (ground dropping steeper than WALL) tips the
# nose down at up to TIP_MAX deg/s; no tipping from TIP_V px/s on (you fly
# off instead)
TIP_MAX = 350.0
TIP_V = 100.0
TIP_G = 260.0          # gravity TIP_MAX is set for (desert)
KICK_DEG = 65.0        # leaving a 30 degree ramp at top speed pitches the
KICK_MAX = 65.0        # nose up by this much in total (at most KICK_MAX):
KICK_TAU = 0.35        # lean forward. The spin fades with this time (s).
JUMP_POP = 35.0        # a click jump kicks like a ramp this much steeper
# px/s: at least this forward speed off a ledge, so the truck clears the
# drop instead of sliding down it
LEDGE_VT = 30.0

# Difficulty: name, gyro (auto-levelling in the air, degrees/s toward the
# landing slope; the player's lean adds on top; the player can turn it
# off), landing angle limits (perfect / ok / rough, degrees; beyond
# rough = crash), ramp / jump kick strength (x KICK_DEG), engine heating
# (x HEAT_RATE; the ghosts' - the player's is the HEAT option: x1 or off)
DIFFS = (
    ("EASY", 60.0, 12, 25, 50, 0.6, 0.7),
    ("NORMAL", 25.0, 10, 20, 45, 1.0, 1.0),
    ("HARD", 15.0, 6, 14, 28, 1.0, 1.25),
)
NORMAL = 1

OK_KEEP = 0.8          # speed x on an ok landing (perfect keeps it all)
ROUGH_KEEP = 0.5       # speed x on a rough landing

CRASH_MS = 1000        # tumbling before the respawn
RESPAWN_BACK = 18      # degrees back from the crash point
CREST_V = 40.0         # px/s: slower than this never leaves a crest
# takeoff when the ground bends this x faster than gravity can bend the path
CREST_K = 2.0
FACE_PX = 2.0          # px: flying this far into the ground = hit a face
LAVA_BACK = 30         # degrees back from a lava pit / cracks: run-up
GAP_BACK = 30          # ...and this much more before a lava gap's ramp
# px/s: cracked ground breaks under a faster truck (gas 3 is 48 on the
# flat): slow down or jump it
CRACK_V = 56.0
# after a crash on cracks the gas drops to this (32 px/s on the flat; at
# most ~52 on the cracks, even downhill), so the restart doesn't break
# them again
CRACK_LEVEL = 2
# degrees: the HUD warns TOO FAST (an option) when cracks are this close
# ahead and you are over CRACK_V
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


class Truck:
    """One truck's state and physics; step() advances it."""

    def __init__(self, track, angle, diff=NORMAL):
        self.track = track
        (self.diff_name, self.gyro, self.perfect, self.ok, self.rough,
         self.kick, self.heat_k) = DIFFS[diff]
        k = track.land_tol          # slippery planets: cleaner landings
        self.perfect *= k
        self.ok *= k
        self.rough *= k
        self.level = 0          # gas pedal (below 0 = brake)
        self.heat = 0.0         # engine heat 0..1 (1 = overheated)
        self.stall = 0.0        # s the overheated engine is still off
        self.respawn(angle)
        self.progress = 0.0     # degrees driven, unwrapped (laps = /360)
        self.last_land = LAND_NONE   # set on each landing, read by the game

    def respawn(self, angle):
        """Put the truck standing still on the ground at `angle`."""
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
        self.gas = 0.0          # what the engine gives (lags on ice)
        self.over = False       # faster than the gas level's speed...
        self.braking = False    # ...and below full gas: braking
        self.boost = 0.0        # s of boost left
        self.land_a = self.a
        self.land_slope = self.tilt
        self._gs_a = -1.0       # angle whose ground slope is in _gs
        self._gs = 0.0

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
                if self.crash_crack:
                    self.level = min(self.level, CRACK_LEVEL)
                return ang_diff(self.a, a_crash)
            return 0.0

        if self.boost > 0:
            self.boost -= h
        # engine heat (also in the air: the engine keeps running)
        if self.stall > 0:
            self.stall -= h
            self.heat -= (1 - HEAT_RESTART) / STALL_S * h
        else:
            r = HEAT_RATE[0 if self.over else self.level - LEVEL_MIN]
            if r > 0:
                r *= self.heat_k
            self.heat = max(0.0, self.heat + r * h)
            if self.heat >= 1:
                self.heat = 1.0
                self.stall = STALL_S
        if self.state == GROUND:
            kd = tr.kind_at(self.a)
            # (a pit's first slice is still its near rim: on the ground
            # there you have not touched the lava yet)
            if kd == LAVA and tr.kind_at(self.a - 1) == LAVA:
                self._crash()
                return 0.0
            if kd == BOOST:
                self.boost = BOOST_S
            # (the slope under us was worked out by the last step)
            s = self._gs if self._gs_a == self.a else tr.ground_slope(self.a)
            pull = tr.g * math.sin(s * D2R)        # gravity along the slope
            # the engine (and the brake) follows the pedal, late on ice
            want = self.level
            lag = GAS_LAG * (1 - tr.grip)
            if lag > 0:
                self.gas += (want - self.gas) * min(1.0, h / lag)
            else:
                self.gas = want
            v = self.v
            grip = (1 + tr.grip) / 2               # ice: wheels spin / slide
            gas = max(0.0, self.gas)               # (fractional while it lags)
            # faster than the gas level's speed: the engine stops pulling,
            # and below full gas the truck brakes
            boost = BOOST_ENGINE if self.boost > 0 else 1.0
            # (at full gas a boost carries you past top speed; below, it
            # only pulls harder up to the gas level's speed)
            top = boost if gas > LEVEL_MAX - 0.01 else 1.0
            over = abs(v) - gas * SPEED_STEP * top
            self.over = over > 0
            self.braking = self.over and gas < LEVEL_MAX - 0.01
            force = brake = 0.0
            if self.slide > 0:                     # just landed on ice
                self.slide -= h
            elif self.braking:
                brake = BRAKE if gas < 0.01 else min(BRAKE, BRAKE_K * over)
                brake *= grip
            elif not self.over:
                i = min(int(gas), LEVEL_MAX - 1)
                g0 = GAS_POWER[i]
                gas = g0 + (GAS_POWER[i + 1] - g0) * (gas - i)
                k = boost if gas > 0 else 1.0
                # (full grip-limited pull when slow at any gas: gas 1 pulls
                # away and crawls up hills; the gas sets the power)
                force = min(ENGINE_MAX * grip * k,
                            gas * k * POWER / max(1.0, abs(v)))
            if self.stall > 0 or not engine_on:    # overheated: brakes only
                force = 0.0
            drag = tr.drag + (MUD_K if kd == MUD else 0.0)
            if self.slide <= 0:                    # (a slide keeps its speed)
                drag += AIR_K
            v += (force - pull - drag * v) * h
            # friction and brakes slow you down but never push you back
            fr = (ROLL + brake) * h
            if v > fr:
                v -= fr
            elif v < -fr:
                v += fr
            else:
                v = 0.0
            self.v = clamp(v, -V_MAX, V_MAX)
            if kd == CRACK and abs(self.v) > CRACK_V:
                self._crash()                      # the cracks break
                return 0.0
            # move as a free body from the ground along the slope...
            vt = self.v * math.cos(s * D2R)
            vr = self.v * math.sin(s * D2R)
            na = self.a + vt * h / self.r / D2R
            # a wall ahead: crash into it, or bounce back when crawling.
            # "Ahead" depends on the direction of travel.
            # (only if the ground ahead is higher: on top of a pit's far
            # rim the wall is behind you)
            sn = tr.slope(na)
            if (self.v != 0 and sn * (1 if self.v > 0 else -1) > WALL and
                    tr.height(na) > tr.height(self.a)):
                if abs(self.v) > BUMP_V:
                    self._crash()
                else:
                    self.v = -self.v * 0.5
                return 0.0
            # a ledge ahead (ramp edge): roll off it. Slowly,
            # the front goes over first and the truck tips nose down.
            k = 1 if self.v > 0 else -1
            if (self.v != 0 and sn * k < -WALL and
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
                tip = TIP_MAX * tr.g / TIP_G * max(0.0,
                                                   1 - abs(self.v) / TIP_V)
                self.tip += tip if self.v > 0 else -tip
                return 0.0
            nr = self.r + (vr + (vt * vt / self.r - tr.g) * h) * h
            ground = tr.surface(na)
            # a crest: the ground bends down faster than gravity can bend
            # our path at this speed -> momentum carries us off it
            gn = tr.ground_slope(na, sn)
            bend = (s - gn) * k / h                             # deg/s
            hold = tr.g / max(abs(self.v), 1.0) / D2R
            if nr > ground + TAKEOFF_GAP or (
                    nr > ground and abs(self.v) > CREST_V and
                    bend > hold * CREST_K):
                # ...the ground falls away faster than we do: take off
                self.a, self.r = na, nr
                self.vt, self.vr = vt, vr + (vt * vt / self.r - tr.g) * h
                self.tilt = s
                self._take_off()
            else:
                self.a, self.r = na % 360, ground
                self.tilt = gn
                self._gs_a, self._gs = self.a, gn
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
                # flew into a face (a lava pit's far lip), not onto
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
        kick = KICK_DEG * up / 30 * abs(self.v)
        kick = min(KICK_MAX, kick / (LEVEL_MAX * SPEED_STEP))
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
        After lava or cracks: LAVA_BACK degrees before them, to get going
        again."""
        k = self.crash_dir
        tr = self.track
        a = self.a
        dist = RESPAWN_BACK
        for i in range(3):              # in the lava / cracks, or just past
            kd = tr.kind_at(a - i * k)
            if kd == LAVA or kd == CRACK:
                a -= i * k
                while tr.kind_at(a) == kd:
                    a -= k
                dist = LAVA_BACK
                # a lava gap: its ramp is right before it, start before
                # the ramp with room to speed up
                for g in tr.gaps:
                    if abs(ang_diff(g[0], a)) < 3:
                        dist += GAP_BACK
                break
        back = a - dist * k
        # (never behind another lava pit: restart just past it)
        b0 = back
        for i in range(dist):
            if tr.kind_at(b0 + i * k) == LAVA:
                back = b0 + (i + 4) * k
        for i in range(dist):
            x = back + i * k
            # (a pit's edge is a drop too, but past it is lava)
            if tr.slope(x) * k < -WALL and tr.kind_at(x + 3 * k) != LAVA:
                return x + 3 * k          # just past the drop
        # never on (or right in front of) lava or cracks
        for _ in range(60):
            if all(tr.kind_at(back + i * k) in (SOIL, MUD, BOOST)
                   for i in range(-2, 6)):
                break
            back -= k
        return back

    def _crash(self):
        moving = self.v if self.state == GROUND else self.vt
        self.crash_dir = -1 if moving < 0 else 1
        self.crash_crack = self.track.kind_at(self.a) == CRACK
        self.state = CRASHED
        self.crash_ms = CRASH_MS
        self.v = 0.0
        self.last_land = LAND_CRASH

    def _land(self):
        kd = self.track.kind_at(self.a)
        if kd == LAVA:
            self._crash()
            return
        s = self.track.wide_slope(self.a)      # under both wheels
        grade = self._grade(abs(ang_diff(self.tilt, s)))
        # speed along the ground after landing
        sr = s * D2R
        v = self.vt * math.cos(sr) + self.vr * math.sin(sr)
        # (cracked ground breaks under a fast landing, like under fast wheels)
        if grade == LAND_CRASH or (kd == CRACK and abs(v) > CRACK_V):
            self._crash()
            return
        if grade == LAND_PERFECT:
            self.last_land = LAND_PERFECT
        elif grade == LAND_OK:
            v *= OK_KEEP
            self.last_land = LAND_OK
        else:
            v *= ROUGH_KEEP
            self.last_land = LAND_ROUGH
        self.v = clamp(v, -V_MAX, V_MAX)
        self.tilt = s
        self.state = GROUND
        self.slide = SLIDE_S * (1 - self.track.grip)
        if self.jump_buf > 0:          # clicked just before touching down
            self.jump()
