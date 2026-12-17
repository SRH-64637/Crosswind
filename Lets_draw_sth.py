from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import math


def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18):
    glColor3f(1,1,1)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()

    # Set up an orthographic projection that matches window coordinates
    gluOrtho2D(0, 1000, 0, 800)  # left, right, bottom, top

    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    # Draw text at (x, y) in screen coordinates
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))

    # Restore original projection and modelview matrices
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


# ---------------------------------------------------------------- landing gear
gear_progress = 0.0  # 0 = fully up, 1 = fully down
gear_target = 0.0
gear_down = False  # True only when the gear is fully extended


def update_gear():
    """
    Moves the gear progress toward its target by 1/60 per frame (about one second).
    """
    global gear_progress, gear_down
    if gear_progress < gear_target:
        gear_progress = min(gear_target, gear_progress + 1 / 60)
    elif gear_progress > gear_target:
        gear_progress = max(gear_target, gear_progress - 1 / 60)
    gear_down = gear_progress >= 1.0


# ---------------------------------------------------------- flaps and spoilers
flap_stage = 0  # 0..3
flap_angle = 0.0
spoilers_out = False
spoiler_angle = 0.0


def update_flaps_and_spoilers():
    """
    Moves the flap angle (1 degree per frame) and spoiler angle (3 degrees per frame)
    toward their targets.
    """
    global flap_angle, spoiler_angle
    flap_target = (0, 10, 20, 30)[flap_stage]
    if flap_angle < flap_target:
        flap_angle = min(flap_target, flap_angle + 1)
    elif flap_angle > flap_target:
        flap_angle = max(flap_target, flap_angle - 1)

    spoiler_target = 60 if spoilers_out else 0
    if spoiler_angle < spoiler_target:
        spoiler_angle = min(spoiler_target, spoiler_angle + 3)
    elif spoiler_angle > spoiler_target:
        spoiler_angle = max(spoiler_target, spoiler_angle - 3)


# --------------------------------------------------------------- flight state
aircraft_x = 0.0
aircraft_y = -4000.0
aircraft_z = 1000.0  # starts at the cloud-layer altitude
yaw = 0.0    # degrees, positive = nose turns left
pitch = 0.0  # degrees, positive = nose up
roll = 0.0   # degrees, positive = right wing down
speed = 3.6  # units per frame
throttle = 60.0  # percent
wind_push_x = 0.0  # sideways push per frame, written by Member 2
prop_angle = 0.0
wheel_angle = 0.0
on_ground = False
vertical_speed = 0.0  # height change in the last airborne frame


def get_aircraft_axes():
    """
    Returns (forward, up, eye): the nose direction, the roof direction and the cockpit eye position.
    Used by the flight update and by the cockpit camera.
    """
    y, p, r = math.radians(yaw), math.radians(pitch), math.radians(roll)
    forward = (-math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p))
    up = (math.sin(r) * math.cos(y) + math.cos(r) * math.sin(p) * math.sin(y),
          math.sin(r) * math.sin(y) - math.cos(r) * math.sin(p) * math.cos(y),
          math.cos(r) * math.cos(p))
    eye = (aircraft_x + forward[0] * 60 + up[0] * 18,
           aircraft_y + forward[1] * 60 + up[1] * 18,
           aircraft_z + forward[2] * 60 + up[2] * 18)
    return forward, up, eye


def update_flight():
    """
    Each frame: spins the engine fans and wheels, self-levels, banks the heading, eases the speed
    toward the throttle, applies stall, and moves the aircraft along its nose direction.
    """
    global aircraft_x, aircraft_y, aircraft_z, yaw, pitch, roll, speed, prop_angle, wheel_angle
    global vertical_speed

    prop_angle = (prop_angle + 5 + 0.4 * throttle) % 360
    wheel_angle = (wheel_angle + speed * 6) % 360

    if on_ground:
        # On the ground the aircraft rolls along its heading only
        aircraft_x += -math.sin(math.radians(yaw)) * speed
        aircraft_y += math.cos(math.radians(yaw)) * speed
        return

    # Self-leveling (no key release available); a stall overrides pitch leveling
    stall_speed = (2.0, 1.7, 1.4, 1.1)[flap_stage]
    if speed >= stall_speed:
        pitch = max(0.0, pitch - 0.2) if pitch > 0 else min(0.0, pitch + 0.2)
    roll = max(0.0, roll - 0.2) if roll > 0 else min(0.0, roll + 0.2)

    # Banked turn: a right bank (positive roll) slowly turns the nose right
    yaw -= roll * 0.01

    # Speed eases toward throttle * max speed, reduced 4 percent per flap stage
    target_speed = throttle / 100 * 6 * (1 - 0.04 * flap_stage)
    if speed < target_speed:
        speed = min(target_speed, speed + 0.05)
    else:
        speed = max(target_speed, speed - 0.05)

    # Stall: nose drops and the aircraft sinks; spoilers add extra sink
    sink = 0.5 * spoiler_angle / 60
    if speed < stall_speed:
        pitch = max(-30.0, pitch - 0.5)
        sink += 1.0

    forward = get_aircraft_axes()[0]
    aircraft_x += forward[0] * speed + wind_push_x
    aircraft_y += forward[1] * speed
    vertical_speed = forward[2] * speed - sink
    aircraft_z += vertical_speed


# --------------------------------------------------------------- ground state
stopped = False
belly_landing = False
touchdown_speed = 0.0
sink_rate = 0.0
centerline_offset = 0.0


def check_touchdown():
    """
    Detects first contact: lowest point = height - clearance (53 gear down, 20 otherwise).
    Records speed, sink rate and centerline offset for Member 3's grader.
    """
    global on_ground, aircraft_z, touchdown_speed, sink_rate, centerline_offset, belly_landing
    if on_ground:
        return
    clearance = 53.0 if gear_progress >= 1.0 else 20.0
    if aircraft_z - clearance <= 0:
        touchdown_speed = speed
        sink_rate = max(0.0, -vertical_speed)
        centerline_offset = aircraft_x
        belly_landing = gear_progress < 1.0
        aircraft_z = clearance
        on_ground = True


braking_timer = 0  # frames of braking left; each B press refills it (no key release available)


def update_ground_roll():
    """
    Settles pitch and roll, slows the aircraft (rolling friction, brake, spoilers, belly skid)
    and flags it as stopped.
    """
    global pitch, roll, speed, stopped, braking_timer, aircraft_z
    if not on_ground:
        return

    aircraft_z = 53.0 if gear_progress >= 1.0 else 20.0

    pitch_target = -2.0 if braking_timer > 0 else 0.0
    pitch -= (pitch - pitch_target) / 10  # mostly level after about 30 frames
    roll -= roll / 7                      # mostly level after about 20 frames

    deceleration = 0.01
    if braking_timer > 0:
        deceleration += 0.08
        braking_timer -= 1
    if spoiler_angle > 0:
        deceleration += 0.04
    if belly_landing:
        deceleration += 0.1

    speed = max(0.0, speed - deceleration)
    if speed < 0.05:
        speed = 0.0
        stopped = True


def reset_aircraft():
    """
    Puts the aircraft back to the start: cloud-layer altitude, gear up, flaps and spoilers retracted.
    """
    global aircraft_x, aircraft_y, aircraft_z, yaw, pitch, roll, speed, throttle
    global prop_angle, wheel_angle, on_ground, stopped, belly_landing, vertical_speed, gear_down
    global touchdown_speed, sink_rate, centerline_offset, braking_timer
    global gear_progress, gear_target, flap_stage, flap_angle, spoilers_out, spoiler_angle

    aircraft_x, aircraft_y, aircraft_z = 0.0, -4000.0, 1000.0
    yaw, pitch, roll = 0.0, 0.0, 0.0
    speed, throttle = 3.6, 60.0
    prop_angle, wheel_angle = 0.0, 0.0
    on_ground, stopped, belly_landing = False, False, False
    touchdown_speed, sink_rate, centerline_offset = 0.0, 0.0, 0.0
    braking_timer = 0
    gear_progress, gear_target, gear_down = 0.0, 0.0, False
    vertical_speed = 0.0
    flap_stage, flap_angle = 0, 0.0
    spoilers_out, spoiler_angle = False, 0.0


# ------------------------------------------------------------ cockpit controls
lever_throttle = 60.0  # on-screen lever positions ease toward the real settings
lever_flap = 0.0       # 0..3
lever_spoiler = 0.0    # 0..1
lever_gear = 0.0       # 0 = up, 1 = down
stick_pitch = 0.0      # -1..1, springs back because there is no key release
stick_roll = 0.0
key_flash = {}         # key -> frames its panel button stays lit


def toward(value, target, step):
    return min(target, value + step) if value < target else max(target, value - step)


def press_controls(key):
    """Moves the stick and lights the panel button for a key press."""
    global stick_pitch, stick_roll
    key_flash[key] = 15
    if key in (b'w', b's'):
        stick_pitch = 1.0 if key == b's' else -1.0
    if key in (b'a', b'd'):
        stick_roll = 1.0 if key == b'd' else -1.0


def update_cockpit_controls():
    """Each frame: move the levers toward their settings and let the stick spring back."""
    global lever_throttle, lever_flap, lever_spoiler, lever_gear, stick_pitch, stick_roll
    lever_throttle = toward(lever_throttle, throttle, 1.0)
    lever_flap = toward(lever_flap, flap_stage, 0.1)
    lever_spoiler = toward(lever_spoiler, 1.0 if spoilers_out else 0.0, 0.08)
    lever_gear = toward(lever_gear, gear_target, 0.08)
    stick_pitch = toward(stick_pitch, 0.0, 0.04)
    stick_roll = toward(stick_roll, 0.0, 0.04)
    for key in key_flash:
        key_flash[key] = max(0, key_flash[key] - 1)


# -------------------------------------------------------------------- drawing
view_mode = 0  # 0 = chase, 1 = cockpit, 2 = tower
quad = None    # one shared quadric, created on first use
view_camera = (0, 0, 0)  # camera position of the frame being drawn


def flat(x0, y0, x1, y1, z, color):
    """Axis-aligned rectangle at height z (used for the ground and the 2D panel)."""
    shape(((x0, y0), (x1, y0), (x1, y1), (x0, y1)), color, z)


def shape(corners, color, z=0):
    """Any four-cornered flat shape."""
    glColor3f(*color)
    glBegin(GL_QUADS)
    for x, y in corners:
        glVertex3f(x, y, z)
    glEnd()


def box(x, y, z, sx, sy, sz, color):
    glPushMatrix()
    glColor3f(*color)
    glTranslatef(x, y, z)
    glScalef(sx, sy, sz)
    glutSolidCube(1)
    glPopMatrix()


def ball(x, y, z, radius, color):
    glPushMatrix()
    glColor3f(*color)
    glTranslatef(x, y, z)
    gluSphere(quad, radius, 12, 12)
    glPopMatrix()


def tube(y, angle, base, top, length, color):
    """Cylinder starting at (0, y, 0), turned from the Z axis onto the Y axis."""
    glPushMatrix()
    glColor3f(*color)
    glTranslatef(0, y, 0)
    glRotatef(angle, 1, 0, 0)
    gluCylinder(quad, base, top, length, 16, 2)
    glPopMatrix()


def draw_world():
    """Sky, checkerboard ground, runway and placeholder clouds."""
    # ---- sky (large sphere around the aircraft)
    ball(aircraft_x, aircraft_y, aircraft_z, 28000, (0.53, 0.81, 0.92))

    # ---- ground: far field, then a checkerboard of green fields around the aircraft
    flat(aircraft_x - 25000, aircraft_y - 25000, aircraft_x + 25000, aircraft_y + 25000, 0, (0.18, 0.5, 0.18))
    tile = 500
    tile_i = int(aircraft_x // tile)
    tile_j = int(aircraft_y // tile)
    for i in range(tile_i - 6, tile_i + 7):
        for j in range(tile_j - 6, tile_j + 7):
            color = (0.2, 0.55, 0.2) if (i + j) % 2 == 0 else (0.3, 0.68, 0.28)
            flat(i * tile, j * tile, (i + 1) * tile, (j + 1) * tile, 0, color)

    # ---- runway: surface, edge stripes, dashed centerline, edge lights
    flat(-200, 0, 200, 4000, 0, (0.25, 0.25, 0.27))
    flat(-200, 0, -190, 4000, 0, (1, 1, 1))
    flat(190, 0, 200, 4000, 0, (1, 1, 1))
    for k in range(0, 4000, 200):
        flat(-5, k + 40, 5, k + 120, 0, (1, 1, 1))
    glPointSize(6)
    glColor3f(1, 0.9, 0.2)
    glBegin(GL_POINTS)
    for k in range(0, 4001, 200):
        glVertex3f(-215, k, 2)
        glVertex3f(215, k, 2)
    glEnd()

    # ---- placeholder cloud layer at the start altitude (Member 2 replaces this)
    glColor3f(0.96, 0.96, 0.98)
    for i in range(-5, 6):
        for j in range(-12, 3):
            glPushMatrix()
            glTranslatef(i * 600 + 200 * math.sin(i * 7 + j * 3),
                         j * 600 + 200 * math.cos(i * 3 + j * 5),
                         1000 + 40 * math.sin(i + j * 2))
            glScalef(1, 1, 0.3)
            gluSphere(quad, 320, 10, 8)
            glPopMatrix()


# ---- jet airliner: black body, grey swept wings with winglets, two underwing engines
BODY = (0.07, 0.07, 0.09)
NACELLE = (0.14, 0.14, 0.17)
WING = (0.78, 0.79, 0.82)
SILVER = (0.62, 0.64, 0.68)
ORANGE = (0.92, 0.42, 0.1)
GLASS = (0.45, 0.6, 0.72)
SWEEP = 17.6  # degrees, sweep of the wing's trailing edge (the flap and spoiler hinge line)


def panel(span_from, span_to, lead, trail, count, strip):
    """
    Tapered, swept surface made of thin cuboid strips. lead and trail are (root, tip)
    values along Y; strip(position, center_y, chord, width) draws one cuboid.
    """
    width = (span_to - span_from) / count
    for i in range(count):
        t = (i + 0.5) / count
        front = lead[0] + (lead[1] - lead[0]) * t
        back = trail[0] + (trail[1] - trail[0]) * t
        strip(span_from + (i + 0.5) * width, (front + back) / 2, front - back, width)


def disc(x, y, z, radius, angle, axis, color):
    """Flat circle made from a cylinder of zero height."""
    glPushMatrix()
    glColor3f(*color)
    glTranslatef(x, y, z)
    glRotatef(angle, *axis)
    gluCylinder(quad, 0, radius, 0, 20, 1)
    glPopMatrix()


def draw_fuselage(camera):
    """Body tube with the passenger windows and doors on the side facing the camera."""
    tube(-130, -90, 18, 18, 255, BODY)
    if abs(camera[0]) > 18:
        x = 18 if camera[0] > 0 else -18
        for y in range(-112, 86, 9):
            box(x, y, 4, 1, 4, 5, GLASS)
        for y in (-122, -20, 95):
            box(x, y, 0, 1, 9, 18, SILVER)
            box(x * 1.02, y, 0, 1, 7, 16, BODY)


def draw_nose(camera):
    glPushMatrix()
    glTranslatef(0, 125, 0)
    glScalef(1, 2, 1)
    ball(0, 0, 0, 18, BODY)
    glPopMatrix()
    # flight deck windows
    if camera[2] > 0 or camera[1] > 150:
        for side in (-1, 1):
            if camera[0] * side > -40:
                box(side * 6, 141, 12, 9, 9, 4, GLASS)
                box(side * 13, 134, 10, 4, 9, 5, GLASS)


def draw_tail_cone():
    tube(-130, 85, 18, 4, 80, BODY)


def draw_wings(side, camera_above):
    """One wing with its engine, winglet, flap and spoiler. side is -1 (left) or 1 (right)."""
    def wing():
        panel(17, 165, (45, -50), (-25, -72), 30,
              lambda x, y, chord, width: box(side * x, y, -5, width + 0.4, chord, 5, WING))

    if camera_above:
        draw_engine(side)
        wing()
        draw_flaps_and_spoilers(side)
    else:  # seen from below the engine covers the wing, and the wing hides the spoiler
        draw_flaps_and_spoilers(side)
        wing()
        draw_engine(side)
    panel(-5, 30, (-50, -74), (-72, -84), 10,  # winglet
          lambda z, y, chord, width: box(side * 166, y, z, 3, chord, width + 0.4, BODY))


def draw_flaps_and_spoilers(side):
    # flap hinged at the wing's swept rear edge
    glPushMatrix()
    glTranslatef(side * 60, -38.7, -5)
    glRotatef(-side * SWEEP, 0, 0, 1)
    glRotatef(flap_angle, 1, 0, 0)
    box(0, -6.5, 0, 72, 13, 3, (0.52, 0.54, 0.6))
    glPopMatrix()

    # spoiler hinged on top of the wing at its front edge
    glPushMatrix()
    glTranslatef(side * 95, -36, -2)
    glRotatef(-side * SWEEP, 0, 0, 1)
    glRotatef(-spoiler_angle, 1, 0, 0)
    box(0, -6, 1, 55, 12, 2, (0.36, 0.38, 0.44))
    glPopMatrix()


def draw_engine(side):
    """Underwing engine; the fan spins with the throttle."""
    x, z = side * 66, -19
    box(x, 22, -10, 4, 34, 10, SILVER)  # pylon
    glPushMatrix()
    glTranslatef(x, 0, z)
    tube(8, -90, 9, 12, 16, NACELLE)
    tube(24, -90, 12, 12, 34, NACELLE)
    tube(58, -90, 12.5, 11.5, 5, SILVER)  # intake lip
    disc(0, 8, 0, 9, 90, (1, 0, 0), (0.25, 0.25, 0.27))  # exhaust
    glPopMatrix()
    f, _, _ = get_aircraft_axes()
    if f[0] * (view_camera[0] - aircraft_x) + f[1] * (view_camera[1] - aircraft_y) + f[2] * (view_camera[2] - aircraft_z) > 62:
        # the front of the fan is only visible from ahead
        disc(x, 62, z, 10.5, 90, (1, 0, 0), (0.02, 0.02, 0.02))
        glPushMatrix()
        glTranslatef(x, 63, z)
        glRotatef(prop_angle, 0, 1, 0)
        for turn in (0, 45, 90, 135):
            glPushMatrix()
            glRotatef(turn, 0, 1, 0)
            box(0, 0, 0, 20, 1, 2, SILVER)
            glPopMatrix()
        ball(0, 0, 0, 3, WING)
        glPopMatrix()


def draw_tail_fin(camera):
    panel(14, 105, (-132, -196), (-200, -224), 30,
          lambda z, y, chord, width: box(0, y, z, 4, chord, width + 0.4, BODY))
    side = 1 if camera[0] >= 0 else -1
    if abs(camera[0]) > 3:
        disc(side * 2.6, -188, 62, 18, 90, (0, 1, 0), ORANGE)
    # brake light on top of the fin, lit while braking
    box(0, -210, 108, 6, 6, 6, (1, 0.15, 0.15) if braking_timer > 0 else (0.3, 0, 0))


def draw_tail_plane(side):
    panel(8, 82, (-160, -204), (-200, -220), 16,
          lambda x, y, chord, width: box(side * x, y, 5, width + 0.4, chord, 4, BODY))


def draw_wheel(radius, length):
    """Wheel with its axle along X; the white marker cube shows the spin."""
    glPushMatrix()
    glRotatef(90, 0, 1, 0)
    glTranslatef(0, 0, -length / 2)
    glColor3f(0.02, 0.02, 0.02)
    gluCylinder(quad, radius, radius, length, 16, 1)
    gluCylinder(quad, 0, radius, 0, 16, 1)  # side disc (a flat cone), so the tire is solid
    glTranslatef(0, 0, length)
    gluCylinder(quad, 0, radius, 0, 16, 1)  # other side disc
    glTranslatef(0, 0, -length / 2)
    glRotatef(-wheel_angle, 0, 0, 1)
    glTranslatef(radius, 0, 0)
    glColor3f(1, 1, 1)
    glutSolidCube(4)
    glPopMatrix()


def draw_landing_gear(x, y, z, length, radius, width, fold, axis, wheels):
    """One strut with its wheels (offsets from the strut's end), folded around the given axis."""
    if gear_progress <= 0:
        return  # fully retracted: nothing may show through the body
    glPushMatrix()
    glTranslatef(x, y, z)
    glRotatef(fold, *axis)
    glPushMatrix()
    glColor3f(0.45, 0.46, 0.5)
    glRotatef(180, 1, 0, 0)
    gluCylinder(quad, 3, 3, length, 8, 2)
    glPopMatrix()
    glTranslatef(0, 0, -length)
    spread_x = max(w[0] for w in wheels) - min(w[0] for w in wheels)
    spread_y = max(w[1] for w in wheels) - min(w[1] for w in wheels)
    box(0, 0, 0, spread_x + 3, spread_y + 3, 3, SILVER)  # axle beam
    for wx, wy in wheels:
        glPushMatrix()
        glTranslatef(wx, wy, 0)
        draw_wheel(radius, width)
        glPopMatrix()
    glPopMatrix()


def draw_aircraft(camera):
    """
    Applies the transformation block and draws the aircraft. There is no depth test,
    so the outside parts are drawn from the farthest to the nearest as seen by the camera.
    """
    global view_camera
    if view_mode == 1:
        return  # the pilot sits inside, and the wings and engines are behind the eye

    view_camera = camera
    glPushMatrix()
    glTranslatef(aircraft_x, aircraft_y, aircraft_z)
    glRotatef(yaw, 0, 0, 1)
    glRotatef(pitch, 1, 0, 0)
    glRotatef(roll, 0, 1, 0)

    # camera position in the aircraft's own axes (right, forward, up)
    f, u, _ = get_aircraft_axes()
    r = (f[1] * u[2] - f[2] * u[1], f[2] * u[0] - f[0] * u[2], f[0] * u[1] - f[1] * u[0])
    d = (camera[0] - aircraft_x, camera[1] - aircraft_y, camera[2] - aircraft_z)
    local = tuple(sum(a * b for a, b in zip(d, axis)) for axis in (r, f, u))

    gear_fold = 90 * (1 - gear_progress)
    parts = [  # (center of the part, how to draw it)
        ((0, 0, 0), lambda: draw_fuselage(local)),
        ((0, 143, 0), lambda: draw_nose(local)),
        ((0, -170, 0), draw_tail_cone),
        ((0, -185, 55), lambda: draw_tail_fin(local)),
        ((0, 110, -35), lambda: draw_landing_gear(0, 110, -18, 25, 8, 5, -gear_fold, (1, 0, 0),
                                                  ((-5, 0), (5, 0)))),
    ]
    for side in (-1, 1):
        parts.append(((side * 75, -15, -5), lambda s=side: draw_wings(s, local[2] > -5)))
        parts.append(((side * 40, -190, 5), lambda s=side: draw_tail_plane(s)))
        parts.append(((side * 36, -5, -30),
                      lambda s=side: draw_landing_gear(s * 36, -5, -8, 35, 10, 8, s * gear_fold, (0, 1, 0),
                                                       ((0, -11), (0, 11)))))

    parts.sort(key=lambda part: math.dist(part[0], local), reverse=True)
    for _, draw in parts:
        draw()
    glPopMatrix()


def draw_cockpit_frame():
    """Two-pane windshield, side windows and roof."""
    dark, edge = (0.2, 0.22, 0.26), (0.46, 0.49, 0.55)
    # roof
    flat(0, 755, 1000, 800, 0, dark)
    shape(((0, 743), (1000, 743), (1000, 755), (0, 755)), edge)
    # outer walls and the slanted posts between the side windows and the windshield
    flat(0, 212, 16, 743, 0, dark)
    flat(984, 212, 1000, 743, 0, dark)
    for low, high in ((70, 130), (930, 870)):
        shape(((low - 14, 212), (low + 14, 212), (high + 14, 743), (high - 14, 743)), dark)
        shape(((low - 3, 212), (low + 3, 212), (high + 3, 743), (high - 3, 743)), edge)
    # thin center post
    shape(((495, 212), (505, 212), (503, 743), (497, 743)), dark)


def screen(x0, y0, x1, y1):
    """A display with a light bezel."""
    flat(x0 - 4, y0 - 4, x1 + 4, y1 + 4, 0, (0.45, 0.48, 0.54))
    flat(x0, y0, x1, y1, 0, (0.04, 0.07, 0.12))


def lever(x, frac, color, y0=40, y1=110):
    """A slot with a lever whose handle sits at 'frac' (0 bottom, 1 top)."""
    flat(x - 4, y0 - 6, x + 4, y1 + 6, 0, (0.02, 0.02, 0.02))
    y = y0 + (y1 - y0) * frac
    shape(((x - 3, y0 - 6), (x + 3, y0 - 6), (x + 3, y), (x - 3, y)), (0.55, 0.57, 0.62))
    flat(x - 13, y - 7, x + 13, y + 7, 0, color)
    flat(x - 13, y + 3, x + 13, y + 7, 0, (1, 1, 1))


def draw_key_buttons():
    """Panel buttons, one for every control key; a button lights while its key is used."""
    flat(0, 150, 1000, 206, 0, (0.3, 0.33, 0.38))
    buttons = (("W", "DOWN"), ("S", "UP"), ("A", "LEFT"), ("D", "RIGHT"), ("Q", "YAW L"),
               ("E", "YAW R"), ("Z", "THR+"), ("X", "THR-"), ("G", "GEAR"), ("F", "FLAP"),
               ("H", "SPOIL"), ("B", "BRAKE"), ("V", "VIEW"), ("R", "RESET"))
    for i, (key, caption) in enumerate(buttons):
        x = 11 + i * 70
        lit = key_flash.get(key.lower().encode(), 0) > 0
        flat(x, 155, x + 67, 202, 0, (0.95, 0.55, 0.1) if lit else (0.08, 0.09, 0.11))
        draw_text(x + 27, 182, key)
        draw_text(x + 4, 160, caption)


def draw_radar():
    """
    North-up radar: the aircraft is the yellow dot in the middle, the runway is white.
    Member 3 can add more blips here.
    """
    screen(760, 10, 955, 140)
    cx, cy, scale = 857, 75, 60 / 5000  # 60 pixels = 5000 world units
    glPointSize(2)
    glColor3f(0.2, 0.7, 0.4)
    glBegin(GL_POINTS)
    for radius in (30, 60):
        for k in range(0, 360, 6):
            glVertex3f(cx + radius * math.cos(math.radians(k)), cy + radius * math.sin(math.radians(k)), 0)
    glEnd()
    glPointSize(3)
    glColor3f(1, 1, 1)
    glBegin(GL_POINTS)
    for k in range(0, 4001, 400):  # runway, only the part within range
        x, y = -aircraft_x * scale, (k - aircraft_y) * scale
        if math.hypot(x, y) <= 60:
            glVertex3f(cx + x, cy + y, 0)
    glEnd()
    glPointSize(7)
    glColor3f(1, 0.9, 0.2)
    glBegin(GL_POINTS)
    glVertex3f(cx, cy, 0)
    glEnd()
    draw_text(766, 118, "RADAR")


def draw_sidestick(x):
    """Control stick: leans with A/D and gets shorter (pulled back) or longer with S/W."""
    flat(x - 18, 8, x + 18, 34, 0, (0.45, 0.48, 0.54))
    glPushMatrix()
    glTranslatef(x, 30, 0)
    glRotatef(-stick_roll * 16, 0, 0, 1)
    top = 62 - stick_pitch * 18
    flat(-4, 0, 4, top, 0, (0.55, 0.57, 0.62))
    flat(-10, top, 10, top + 26, 0, (0.05, 0.05, 0.06))
    flat(-4, top + 16, 4, top + 22, 0, (0.9, 0.2, 0.15))
    glPopMatrix()


def draw_pedestal():
    """Center levers: gear, spoiler, the two throttles and flaps."""
    flat(373, 0, 612, 146, 0, (0.45, 0.48, 0.54))
    flat(377, 0, 608, 143, 0, (0.18, 0.2, 0.24))
    lever(398, 1 - lever_gear, (0.9, 0.9, 0.92))  # down lever = gear down
    lever(448, lever_spoiler, (0.95, 0.55, 0.1) if spoilers_out else (0.35, 0.36, 0.4))
    for x in (488, 520):
        lever(x, lever_throttle / 100, (0.1, 0.1, 0.11))
    for stage in range(4):  # flap detents, stage 0 at the top
        flat(588, 109 - stage * 70 / 3, 598, 111 - stage * 70 / 3, 0, (1, 1, 1))
    lever(574, 1 - lever_flap / 3, (0.2, 0.45, 0.85))
    draw_text(377, 123, "GEAR")
    draw_text(428, 123, "SPLR")
    draw_text(486, 123, "THR")
    draw_text(553, 123, "FLAP")


def draw_cockpit_dashboard():
    """Instrument panel drawn in 2D window coordinates, after everything else."""
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    draw_cockpit_frame()
    # panel and glareshield
    flat(0, 0, 1000, 150, 0, (0.24, 0.27, 0.32))
    shape(((0, 206), (1000, 206), (1000, 214), (0, 214)), (0.06, 0.07, 0.09))
    shape(((170, 214), (830, 214), (790, 230), (210, 230)), (0.06, 0.07, 0.09))
    draw_key_buttons()
    draw_pedestal()
    draw_sidestick(250)
    draw_sidestick(700)
    draw_radar()

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


def draw_scene(camera):
    """
    Draws everything, in order: world, aircraft, cockpit dashboard, text.
    No depth test is enabled, so later shapes overwrite earlier ones.
    """
    global quad
    if quad is None:
        quad = gluNewQuadric()

    draw_world()
    draw_aircraft(camera)
    if view_mode == 1:
        draw_cockpit_dashboard()

    # ---- on-screen text (both views)
    draw_text(10, 775, f"View: {('CHASE', 'COCKPIT', 'TOWER')[view_mode]}   Speed: {speed:.1f}   Throttle: {throttle:.0f}%   Alt: {aircraft_z:.0f}")
    if stopped:
        status = "STOPPED"
    elif belly_landing:
        status = "BELLY LANDING"
    elif on_ground:
        status = "ON GROUND - hold B to brake"
    else:
        return
    draw_text(130, 725, status)


def keyboardListener(key, x, y):
    """
    Handles keyboard inputs for the aircraft (Member 1 keys) and view/reset helpers.
    """
    global pitch, roll, yaw, throttle, gear_target, flap_stage, spoilers_out, braking_timer, view_mode

    key = key.lower()  # works with Caps Lock on
    press_controls(key)

    # Pitch: W nose down, S nose up (air only)
    if key == b'w' and not on_ground:
        pitch = max(-30.0, pitch - 1)
    if key == b's' and not on_ground:
        pitch = min(30.0, pitch + 1)

    # Roll: A left, D right (air only)
    if key == b'a' and not on_ground:
        roll = max(-45.0, roll - 2)
    if key == b'd' and not on_ground:
        roll = min(45.0, roll + 2)

    # Ground steering: Q left, E right (no flat turns in the air; bank with A / D there)
    if key == b'q' and on_ground:
        yaw += 1.5
    if key == b'e' and on_ground:
        yaw -= 1.5

    # Throttle: Z up, X down (on the ground only)
    if key == b'z' and on_ground:
        throttle = min(100.0, throttle + 5)
    if key == b'x' and on_ground:
        throttle = max(0.0, throttle - 5)

    # Landing gear toggle (ignored while moving or on the ground)
    if key == b'g' and gear_progress == gear_target and not on_ground:
        gear_target = 1.0 - gear_target

    # Flap stage 0 -> 1 -> 2 -> 3 -> 0
    if key == b'f':
        flap_stage = (flap_stage + 1) % 4

    # Spoilers
    if key == b'h':
        spoilers_out = not spoilers_out

    # Brake (refills the brake timer)
    if key == b'b' and on_ground:
        braking_timer = 10

    # Switch view: chase -> cockpit -> tower
    if key == b'v':
        view_mode = (view_mode + 1) % 3

    # Reset
    if key == b'r':
        reset_aircraft()


def specialKeyListener(key, x, y):
    """
    Arrow keys belong to Member 3 (camera).
    """
    pass


def mouseListener(button, state, x, y):
    """
    Mouse is not used by the aircraft.
    """
    pass


CHASE_FOV = 60    # narrower than the template's 120 so the aircraft looks large
COCKPIT_FOV = 75


def setupCamera():
    """
    Configures the camera for the current view mode and returns the camera position.
    """
    forward, up, eye = get_aircraft_axes()
    target = (aircraft_x, aircraft_y, aircraft_z)
    if view_mode == 1:
        # Cockpit: eye at the window, looking along the nose, up rolls with the aircraft
        fov, position, up_vector = COCKPIT_FOV, eye, up
        target = (eye[0] + forward[0], eye[1] + forward[1], eye[2] + forward[2])
    elif view_mode == 0:
        # Chase: behind and above the aircraft
        yaw_rad = math.radians(yaw)
        fov, up_vector = CHASE_FOV, (0, 0, 1)
        position = (aircraft_x + math.sin(yaw_rad) * 440, aircraft_y - math.cos(yaw_rad) * 440, aircraft_z + 180)
    else:
        # Tower: fixed point beside the runway, zooming in so a distant aircraft stays visible
        position, up_vector = (500, 300, 100), (0, 0, 1)
        fov = max(3.0, min(CHASE_FOV, 2 * math.degrees(math.atan(260 / math.dist(position, target)))))

    glMatrixMode(GL_PROJECTION)  # Switch to projection matrix mode
    glLoadIdentity()  # Reset the projection matrix
    gluPerspective(fov, 1.25, 0.1, 40000)  # far plane raised so the horizon and sky are not clipped
    glMatrixMode(GL_MODELVIEW)  # Switch to model-view matrix mode
    glLoadIdentity()  # Reset the model-view matrix
    gluLookAt(*position, *target, *up_vector)
    return position


def idle():
    """
    Idle function that runs continuously: advances every animation by one frame and redraws.
    """
    update_gear()
    update_flaps_and_spoilers()
    update_flight()
    check_touchdown()
    update_ground_roll()
    update_cockpit_controls()
    glutPostRedisplay()


def showScreen():
    """
    Display function to render the game scene.
    """
    # Clear color and depth buffers
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()  # Reset modelview matrix

    camera = setupCamera()  # Configure camera perspective

    draw_scene(camera)

    # Swap buffers for smooth rendering (double buffering)
    glutSwapBuffers()


# Main function to set up OpenGL window and loop
def main():
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)  # Double buffering, RGB color, depth test
    glutInitWindowSize(1000, 800)  # Window size
    glutInitWindowPosition(0, 0)  # Window position
    wind = glutCreateWindow(b"Crosswind - Aircraft and Flight")  # Create the window

    glutDisplayFunc(showScreen)  # Register display function
    glutKeyboardFunc(keyboardListener)  # Register keyboard listener
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)
    glutIdleFunc(idle)  # Register the idle function to animate automatically

    glutMainLoop()  # Enter the GLUT main loop


if __name__ == "__main__":
    main()