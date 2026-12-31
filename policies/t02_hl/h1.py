# Distances in mm. The socket mouth is at z = 34 mm.
PITCH = 1.52
CLEAR = 38.0
FEED = 2.0
LEAD = 4.2
SEAT = 13.0
SETTLE = 11
WINDOW = 7
EDGE = .105
RUB = .68
DWELL = 30
NUDGE = .50


def run(cue):
    def move(x, y, z):
        return Action(.001*x, .001*y, .001*z)

    # Estimate lateral deflection independently by encoder and spring force.
    def sense(s, x, y):
        a, b = s.joints_m[:2]
        fx, fy = s.forces_n[:2]
        return .5*(1000*a-x-fx/2.4), .5*(1000*b-y-fy/2.6)

    # Calibrate both bias and noise during the initial vertical transit.
    z = 100.
    bx = by = energy = 0.
    count = 0
    while z > CLEAR:
        z = max(CLEAR, z-FEED)
        s = yield move(0., 0., z)
        a, b = sense(s, 0., 0.)
        bx += a
        by += b
        energy += a*a + b*b
        count += 1
    bx /= count
    by /= count
    sigma = math.sqrt(max(0., .5*(energy/count-bx*bx-by*by)))
    touch = max(.001, RUB*sigma)

    def order(p):
        i, j = p
        return max(abs(i), abs(j)), math.atan2(j, i)

    cells = [(i, j) for i in range(-2, 3) for j in range(-2, 3)]
    search = [(PITCH*i, PITCH*j) for i, j in sorted(cells, key=order)]
    visited = []
    used = count
    for attempt in range(25):
        if not search or used > 1350:
            break
        x, y = search.pop(0)
        visited.append((x, y))
        # Keep the entire XY command fixed from before entry until clear.
        for _ in range(SETTLE):
            s = yield move(x, y, CLEAR)
            used += 1

        # Limit how far the command can lead the sensed pin under load.
        history = []
        height = CLEAR
        dwell = 0
        for _ in range(66):
            z = max(SEAT, z-FEED, height-LEAD)
            s = yield move(x, y, z)
            used += 1
            a, b = sense(s, x, y)
            height = 1000*s.joints_m[2]
            history.append((a-bx, b-by, height))
            if z <= SEAT+.01:
                dwell += 1
                if dwell >= DWELL:
                    break
            elif len(history) >= 2*WINDOW and height-z > LEAD-.25:
                if history[-WINDOW][2] - height < .12:
                    break
        n = max(WINDOW, dwell-8)
        dx, dy, h = [sum(v)/n for v in zip(*history[-n:])]
        shift = max(abs(dx), abs(dy))
        seated = dwell >= DWELL and h < SEAT+.19

        # Relieve axial force and retreat before considering a lateral move.
        while z < CLEAR:
            z = min(CLEAR, z+FEED)
            s = yield move(x, y, z)
            used += 1
        for _ in range(6):
            s = yield move(x, y, CLEAR)
            used += 1
        if 1000*s.joints_m[2] < CLEAR-1:
            break
        # Full depth can still leave the shaft pressing against the socket.
        # Retry even small deflections if they exceed the measured noise.
        threshold = touch if seated else (.04 if h < 32. else EDGE)
        if shift > threshold:
            k = 1 + NUDGE/shift
            xn = x + (dx*k if abs(dx) > touch else 0.)
            yn = y + (dy*k if abs(dy) > touch else 0.)
            if all(max(abs(xn-u), abs(yn-v)) > .21 for u, v in visited):
                search.insert(0, (xn, yn))
                continue
        if seated:
            break

    while z < 48.:
        z = min(48., z+FEED)
        s = yield move(x, y, z)
    for _ in range(7):
        s = yield move(x, y, z)
