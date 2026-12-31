# Distances in mm. The socket mouth is at z = 34 mm.
PITCH = 1.52
CLEAR = 38.0
FEED = 2.3
LEAD = 4.9
SEAT = 12.6
SETTLE = 9
WINDOW = 9
EDGE = 0.06
RUB = 0.035
NUDGE = 0.47


def run(cue):
    def move(x, y, z):
        return Action(.001*x, .001*y, .001*z)

    # Average the lateral sensor offsets during the initial vertical transit.
    z = 100.
    bx = by = 0.
    count = 0
    while z > CLEAR:
        z = max(CLEAR, z-FEED)
        s = yield move(0., 0., z)
        bx += 1000*s.joints_m[0]
        by += 1000*s.joints_m[1]
        count += 1
    bx /= count
    by /= count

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
            a, b, c = s.joints_m[:3]
            height = 1000*c
            history.append((1000*a-bx-x, 1000*b-by-y, height))
            if z <= SEAT+.01:
                dwell += 1
                if dwell >= 22:
                    break
            elif len(history) >= 2*WINDOW and height-z > LEAD-.25:
                if history[-WINDOW][2] - height < .12:
                    break
        dx, dy, h = [sum(v)/WINDOW for v in zip(*history[-WINDOW:])]
        shift = max(abs(dx), abs(dy))
        seated = dwell >= 22 and h < SEAT+.19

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
        if seated and (shift < RUB or attempt == 24 or used > 1350):
            break

        # A contact reaction on the bevel or inside the bore points inward.
        if shift > (RUB if h < 32. else EDGE):
            xn = x + dx*(1 + NUDGE/shift)
            yn = y + dy*(1 + NUDGE/shift)
            if all(max(abs(xn-u), abs(yn-v)) > .21 for u, v in visited):
                search.insert(0, (xn, yn))

    while z < 48.:
        z = min(48., z+FEED)
        s = yield move(x, y, z)
    for _ in range(7):
        s = yield move(x, y, z)
