#python
# Smart EV Battery Assembly - CoppeliaSim controller (compact, non-threaded Python script, CoppeliaSim 4.7+)
# Flow: FEED -> ASM1 -> ASM2 -> TEST -> INSP -> ACCEPT / REJECT bins  (+ serial/batch CSV log, dashboard)
import math, random, os, csv

sim = simUI = None   # require() only works inside sysCall_init()

# ------------------------------- configuration -------------------------------
SEED, SPAWN_INTERVAL, DEFECT_RATE = 2026, 6.0, 0.12     # random seed, s between units, defect probability
BELT_SPEED, FEED_SPEED, EXIT_SPEED = 0.30, 0.30, 0.40   # m/s
BATCH_SIZE, MAX_UNITS = 10, 0                           # units per lot, 0 = run forever
HEAD_TRAVEL, REFILL_DELAY, UI_PERIOD = 0.16, 8.0, 0.25  # m, s, s

STATIONS = ['FEED', 'ASM1', 'ASM2', 'TEST', 'INSP']
PROC = {'FEED': 0.0, 'ASM1': 5.0, 'ASM2': 4.0, 'TEST': 4.0, 'INSP': 3.0}   # s per station
VARIANTS = {
    'A': dict(name='NMC-48V Module', size=(0.30, 0.18, 0.06), grid=(2, 2), v_nom=48.0, color=(0.15, 0.35, 0.95)),
    'B': dict(name='LFP-72V Long-Range', size=(0.42, 0.18, 0.06), grid=(2, 3), v_nom=72.0, color=(0.10, 0.75, 0.30)),
}
DEFECTS = [('low_cell_voltage', .25), ('bms_comm_fault', .20), ('insulation_fault', .15),
           ('missing_cell', .20), ('cover_misaligned', .20)]
STOCK_FULL = dict(cells=120, bms=20, covers=20, housings=20)
IDLE, BUSY, BLOCK, FAULT = (.45, .45, .45), (.1, .85, .2), (1., .65, 0.), (.95, .1, .1)
HOUSING, OK, BAD = (.35, .37, .40), (.25, .60, .30), (.75, .15, .15)


def log(m): sim.addLog(sim.verbosity_scriptinfos, m)
def mmss(t): t = int(t); return '%02d:%02d:%02d' % (t // 3600, t % 3600 // 60, t % 60)


def style(h, col, alpha=None):
    sim.setShapeColor(h, None, sim.colorcomponent_ambient_diffuse, list(col))
    if alpha is not None:
        try: sim.setShapeColor(h, None, sim.colorcomponent_transparency, [alpha])
        except Exception: pass
    sim.setObjectInt32Param(h, sim.shapeintparam_static, 1)
    sim.setObjectInt32Param(h, sim.shapeintparam_respondable, 0)


class Pack(object):
    """One battery module travelling through the line."""
    def __init__(self, n, var, batch, defect, h, t0):
        self.var, self.cfg, self.sz = var, VARIANTS[var], VARIANTS[var]['size']
        self.serial, self.batch, self.defect, self.h, self.t_feed = 'EVB-%s-%s-%04d' % (var, batch[1:], n), batch, defect, h, t0
        self.parts, self.pos, self.waypoints, self.reasons = [], [0., 0., 0.], [], []
        self.state, self.stn, self.target, self.speed = 'moving', 'FEED', None, FEED_SPEED
        self.timer = self.dur = self.cover_off = 0.0
        self.t_asm_start = self.t_asm_end = self.t_end = None
        self.cells, self.test, self.result = 0, {}, None

    def rank(self): return 99 if self.state == 'exiting' else STATIONS.index(self.stn)


class Line(object):
    def __init__(self):
        self.rng, self.now, self.W = random.Random(SEED), sim.getSimulationTime(), sim.handle_world
        pos = lambda n: sim.getObjectPosition(sim.getObject('/' + n), self.W)
        self.spos = {k: pos('Pos_' + k) for k in STATIONS}
        self.hop = {v: pos('Pos_Hopper' + v) for v in 'AB'}
        self.bpos = {k: pos('Pos_Bin' + k.title()) for k in ('ACCEPT', 'REJECT')}
        self.exitp = pos('Pos_Exit')
        self.light = {k: sim.getObject('/Light_' + k) for k in STATIONS}
        self.head = {k: sim.getObject('/Head_' + k) for k in STATIONS[1:]}
        self.head_home = {k: pos('Head_' + k) for k in self.head}
        self.head_z = {k: v[2] for k, v in self.head_home.items()}
        self.light_state, self.alarm_until = {}, {k: -1.0 for k in STATIONS}
        self.occ = {k: None for k in STATIONS}
        self.packs, self.stock = [], dict(STOCK_FULL)
        self.next_spawn, self.refill_until, self.next_ui = self.now + 1.0, -1.0, 0.0
        self.spawned = self.good = self.rej = self.refills = self.false_reject = self.escapes = 0
        self.var_good, self.var_rej = {'A': 0, 'B': 0}, {'A': 0, 'B': 0}
        self.causes, self.asm_times, self.cyc_times = {}, [], []
        self.bin_count, self.bin_slots = {'ACCEPT': 0, 'REJECT': 0}, {'ACCEPT': {}, 'REJECT': {}}
        self.last_serial, self.last_result, self.err_logged = '-', '-', False
        self._open_csv()
        self._open_ui()
        for k in STATIONS: self._light(k, IDLE)
        log('EV battery line initialised (seed %d).' % SEED)

    # ---------------------------------------------------- traceability (CSV)
    def _open_csv(self):
        self.csv_f = self.csv_w = None
        try:
            path = os.path.join(os.path.expanduser('~'), 'EV_Battery_Traceability.csv')
            self.csv_f = open(path, 'w', newline='')
            self.csv_w = csv.writer(self.csv_f)
            self.csv_w.writerow(['serial', 'batch', 'variant', 't_feed_s', 't_asm_start_s', 't_asm_end_s', 't_end_s',
                                 'assembly_time_s', 'cycle_time_s', 'v_nom', 'v_meas', 'r_ins_Mohm', 'bms_ok',
                                 'cells_found', 'cover_off_mm', 'result', 'reasons'])
            log('Traceability log: ' + path)
        except Exception as e:
            self.csv_f = self.csv_w = None
            log('CSV log disabled: %s' % e)

    def _write_csv(self, p):
        if not self.csv_w: return
        t = p.test
        self.csv_w.writerow([p.serial, p.batch, p.var, '%.1f' % p.t_feed, '%.1f' % p.t_asm_start, '%.1f' % p.t_asm_end,
                             '%.1f' % p.t_end, '%.1f' % (p.t_asm_end - p.t_asm_start), '%.1f' % (p.t_end - p.t_feed),
                             p.cfg['v_nom'], '%.2f' % t['v'], '%.1f' % t['r'], t['bms'], p.cells,
                             '%.1f' % (p.cover_off * 1000), p.result, ';'.join(p.reasons)])
        self.csv_f.flush()

    # ------------------------------------------------------------ dashboard
    def _open_ui(self):
        self.ui = None
        if simUI is None: return
        try:
            xml = '<ui title="EV Battery Line - Production Dashboard" closeable="false" resizable="true" ' \
                  'activate="false" placement="relative" position="20,60" layout="vbox">' + \
                  ''.join('<label id="%d" text="..." />' % i for i in range(1, 14)) + '</ui>'
            self.ui = simUI.create(xml)
        except Exception as e:
            log('Dashboard window unavailable (%s); using log output.' % e)

    def dashboard_lines(self):
        done, n = self.good + self.rej, self.spawned
        avg = lambda a: sum(a) / len(a) if a else 0.0
        vg, vr, A, B = self.var_good, self.var_rej, VARIANTS['A']['name'], VARIANTS['B']['name']
        s, causes = self.stock, ', '.join('%s:%d' % kv for kv in sorted(self.causes.items())) or 'none'
        return [
            'Status: %s    Sim time: %s' % ('REPLENISHING COMPONENTS' if self.now < self.refill_until else 'RUNNING', mmss(self.now)),
            'Units started: %d    In process (WIP): %d' % (n, len(self.packs)),
            'GOOD units produced: %d' % self.good,
            'REJECTED units: %d' % self.rej,
            'Rejection rate: %.1f %%' % (100.0 * self.rej / done if done else 0.0),
            'Avg assembly time (ASM1 start to ASM2 end): %.1f s' % avg(self.asm_times),
            'Avg cycle time (feed to decision): %.1f s' % avg(self.cyc_times),
            'Throughput: %.1f units/h' % (done / (self.now / 3600.0) if self.now > 1 else 0.0),
            'Variant A (%s): %d good / %d rej' % (A, vg['A'], vr['A']),
            'Variant B (%s): %d good / %d rej' % (B, vg['B'], vr['B']),
            'Batch: B%03d (%d/%d)    Last serial: %s' % ((n - 1) // BATCH_SIZE + 1 if n else 1, (n - 1) % BATCH_SIZE + 1 if n else 0,
                                                         BATCH_SIZE, self.last_serial),
            'Last result: %s' % self.last_result,
            'Stock cells/BMS/covers/housings: %d/%d/%d/%d    Reject causes: %s' % (
                s['cells'], s['bms'], s['covers'], s['housings'], causes),
        ]

    def update_dashboard(self):
        if self.now < self.next_ui: return
        self.next_ui = self.now + UI_PERIOD
        lines = self.dashboard_lines()
        if self.ui is not None:
            try:
                for i, t in enumerate(lines): simUI.setLabelText(self.ui, i + 1, t)
            except Exception:
                self.ui = None
        elif int(self.now) % 30 == 0 and int(self.now) != getattr(self, '_last_log', -1):
            self._last_log = int(self.now)
            log(' | '.join(lines[:6]))

    # -------------------------------------------------------------- visuals
    def _light(self, k, col):
        if self.light_state.get(k) != col:
            self.light_state[k] = col
            style(self.light[k], col)

    def update_visuals(self):
        for k in STATIONS:
            p = self.occ[k]
            self._light(k, FAULT if self.now < self.alarm_until[k] else IDLE if p is None or p.state == 'moving'
                        else BUSY if p.state == 'processing' else BLOCK)
        for k, h in self.head.items():                     # gripper / probe stroke while processing
            p, hp = self.occ[k], self.head_home[k]
            z = hp[2]
            if p is not None and p.state == 'processing' and p.dur > 0:
                z -= HEAD_TRAVEL * math.sin(math.pi * min(1.0, max(0.0, 1.0 - p.timer / p.dur)))
            if abs(z - self.head_z[k]) > 1e-6:
                self.head_z[k] = z
                sim.setObjectPosition(h, [hp[0], hp[1], z], self.W)

    # ------------------------------------------------------------- spawning
    def _belt_pos(self, stn, p):
        s = self.spos[stn]
        return [s[0], s[1], s[2] + p.sz[2] / 2.0]

    def try_spawn(self):
        if self.now < self.next_spawn or self.occ['FEED'] is not None or self.now < self.refill_until: return
        if MAX_UNITS and self.spawned >= MAX_UNITS: return
        var = 'A' if self.rng.random() < 0.5 else 'B'
        cfg, s = VARIANTS[var], self.stock
        ncell = cfg['grid'][0] * cfg['grid'][1]
        if s['cells'] < ncell or min(s['bms'], s['covers'], s['housings']) < 1:   # feeder empty -> replenish
            self.stock, self.refills, self.refill_until = dict(STOCK_FULL), self.refills + 1, self.now + REFILL_DELAY
            log('Feeder empty - replenishing components (%d s).' % REFILL_DELAY)
            return
        s['cells'] -= ncell
        for k in ('bms', 'covers', 'housings'): s[k] -= 1
        self.spawned += 1
        batch = 'B%03d' % ((self.spawned - 1) // BATCH_SIZE + 1)
        defect = self.rng.choices([d[0] for d in DEFECTS], [d[1] for d in DEFECTS])[0] \
            if self.rng.random() < DEFECT_RATE else None
        h = sim.createPrimitiveShape(sim.primitiveshape_cuboid, list(cfg['size']), 0)
        style(h, HOUSING)
        p = Pack(self.spawned, var, batch, defect, h, self.now)
        sim.setObjectAlias(h, 'Pack_' + p.serial)
        hp = self.hop[var]
        p.pos = [hp[0], hp[1], hp[2] + p.sz[2] / 2.0]
        sim.setObjectPosition(h, p.pos, self.W)
        p.target = self._belt_pos('FEED', p)
        for k, v in (('serial', p.serial), ('batch', batch), ('variant', cfg['name'])):
            sim.writeCustomStringData(h, k, v)
        self.occ['FEED'] = p
        self.packs.append(p)
        self.next_spawn = self.now + SPAWN_INTERVAL

    def _add_part(self, p, size, col, rel, cyl=False, alpha=None, yaw=0.0, name='part'):
        h = sim.createPrimitiveShape(sim.primitiveshape_cylinder if cyl else sim.primitiveshape_cuboid, list(size), 0)
        style(h, col, alpha)
        sim.setObjectAlias(h, name)
        sim.setObjectParent(h, p.h, False)
        sim.setObjectPosition(h, list(rel), p.h)
        if yaw: sim.setObjectOrientation(h, [0.0, 0.0, yaw], p.h)
        p.parts.append(h)

    # ------------------------------------------------------ station actions
    def complete(self, p, stn):
        if stn == 'ASM1': self._insert_cells(p)
        elif stn == 'ASM2': self._fit_bms_cover(p); p.t_asm_end = self.now
        elif stn == 'TEST': self._test(p)
        elif stn == 'INSP': self._inspect(p)

    def _insert_cells(self, p):
        rows, cols = p.cfg['grid']
        skip = self.rng.randrange(rows * cols) if p.defect == 'missing_cell' else -1
        for i in range(rows * cols):
            if i != skip:
                r, c = divmod(i, cols)
                self._add_part(p, (.05, .05, .05), p.cfg['color'], ((c - (cols - 1) / 2.) * .09, (r - (rows - 1) / 2.) * .075,
                               p.sz[2] / 2. + .025), cyl=True, name='cell')
                p.cells += 1

    def _fit_bms_cover(self, p):
        top = p.sz[2] / 2.0 + 0.05
        self._add_part(p, (.08, .12, .012), (0., .5, .2), (0, 0, top + .006), name='bms')
        yaw = 0.0
        if p.defect == 'cover_misaligned': p.cover_off, yaw = 0.012, math.radians(4.0)
        self._add_part(p, (p.sz[0] - .02, p.sz[1] - .01, .012), (.80, .82, .85), (0, p.cover_off, top + .018),
                       alpha=.45, yaw=yaw, name='cover')

    def _test(self, p):
        vn, d = p.cfg['v_nom'], p.defect
        v = vn * self.rng.uniform(.82, .90) if d == 'low_cell_voltage' else self.rng.gauss(vn, vn * .008)
        r = self.rng.uniform(5, 40) if d == 'insulation_fault' else self.rng.gauss(500, 30)
        p.test = dict(v=v, r=r, bms=(d != 'bms_comm_fault'))
        p.reasons += (['V_OUT_OF_RANGE'] if abs(v - vn) / vn > .05 else []) + ([] if p.test['bms'] else ['BMS_COMM']) \
            + (['INSULATION'] if r < 100.0 else [])
        if p.reasons: self.alarm_until['TEST'] = self.now + 3.0

    def _inspect(self, p):
        n0 = len(p.reasons)
        if p.cells != p.cfg['grid'][0] * p.cfg['grid'][1]: p.reasons.append('CELL_COUNT')
        if abs(p.cover_off) > 0.005: p.reasons.append('COVER_ALIGN')
        if len(p.reasons) > n0: self.alarm_until['INSP'] = self.now + 3.0
        p.result = 'REJECT' if p.reasons else 'ACCEPT'
        style(p.h, BAD if p.reasons else OK)

    # ------------------------------------------------------------- motion/FSM
    def advance(self, p, tgt, step):
        d = [t - c for t, c in zip(tgt, p.pos)]
        dist = math.sqrt(sum(x * x for x in d))
        arrived = dist <= step or dist < 1e-9
        p.pos = list(tgt) if arrived else [c + x * step / dist for c, x in zip(p.pos, d)]
        sim.setObjectPosition(p.h, p.pos, self.W)
        return arrived

    def try_depart(self, p):
        i = STATIONS.index(p.stn)
        if i == len(STATIONS) - 1:
            self.occ[p.stn] = None
            self._begin_exit(p)
        elif self.occ[STATIONS[i + 1]] is None:
            nxt = STATIONS[i + 1]
            self.occ[nxt], self.occ[p.stn], p.stn = p, None, nxt
            p.target, p.speed, p.state = self._belt_pos(nxt, p), BELT_SPEED, 'moving'

    def _begin_exit(self, p):                     # route to ACCEPT / REJECT bin, stack in recycled slots
        key = p.result
        side = -1.0 if key == 'ACCEPT' else 1.0
        slot = self.bin_count[key] % 24
        self.bin_count[key] += 1
        old = self.bin_slots[key].get(slot)
        if old is not None: self._destroy(old)
        self.bin_slots[key][slot] = p
        layer, k, b = slot // 6, slot % 6, self.bpos[key]
        sx, sy = b[0] + (-.27 if k % 2 == 0 else .27), b[1] + (k // 2 - 1) * .2
        sz, fly = b[2] + p.sz[2] / 2.0 + layer * .07, b[2] + .25
        zb = self.spos['INSP'][2] + p.sz[2] / 2.0
        p.waypoints = [[self.exitp[0], self.exitp[1], zb], [self.exitp[0], side * .55, fly], [sx, sy, fly], [sx, sy, sz]]
        p.speed, p.state = EXIT_SPEED, 'exiting'

    def _finalize(self, p):
        p.state, p.t_end = 'done', self.now
        defective = p.defect is not None
        if p.result == 'ACCEPT':
            self.good += 1; self.var_good[p.var] += 1
            self.escapes += defective                    # defective unit accepted
        else:
            self.rej += 1; self.var_rej[p.var] += 1
            self.false_reject += not defective           # good unit rejected
            for r in p.reasons: self.causes[r] = self.causes.get(r, 0) + 1
        self.asm_times.append(p.t_asm_end - p.t_asm_start)
        self.cyc_times.append(p.t_end - p.t_feed)
        self.last_serial = p.serial
        self.last_result = '%s %s' % (p.result, ','.join(p.reasons) if p.reasons else 'all checks passed')
        sim.writeCustomStringData(p.h, 'result', p.result)
        self._write_csv(p)

    def _destroy(self, p):
        try: sim.removeObjects(list(p.parts) + [p.h])
        except Exception: pass

    def update_pack(self, p, dt):
        if p.state == 'moving' and self.advance(p, p.target, p.speed * dt):
            p.state, p.dur = 'processing', PROC[p.stn]
            p.timer = p.dur
            if p.stn == 'ASM1': p.t_asm_start = self.now
        if p.state == 'processing':
            p.timer -= dt
            if p.timer <= 0:
                self.complete(p, p.stn)
                p.state = 'waiting'
        if p.state == 'waiting':
            self.try_depart(p)
        elif p.state == 'exiting' and self.advance(p, p.waypoints[0], p.speed * dt):
            p.waypoints.pop(0)
            if not p.waypoints: self._finalize(p)

    def step(self):
        self.now, dt = sim.getSimulationTime(), sim.getSimulationTimeStep()
        for p in sorted(self.packs, key=lambda q: -q.rank()):   # downstream units move first
            self.update_pack(p, dt)
        self.packs = [p for p in self.packs if p.state != 'done']
        self.try_spawn()
        self.update_visuals()
        self.update_dashboard()

    def shutdown(self):
        done = self.good + self.rej
        log('=== EV line summary: started %d, good %d, rejected %d (%.1f %%), escapes %d, false rejects %d ===' % (
            self.spawned, self.good, self.rej, 100.0 * self.rej / done if done else 0.0, self.escapes, self.false_reject))
        if self.csv_f: self.csv_f.close()
        if self.ui is not None and simUI is not None:
            try: simUI.destroy(self.ui)
            except Exception: pass


LINE = None


def sysCall_init():
    global LINE, sim, simUI
    sim = require('sim')
    try: simUI = require('simUI')
    except Exception: simUI = None
    LINE = Line()


def sysCall_actuation():
    try:
        LINE.step()
    except Exception as e:
        if not LINE.err_logged:
            LINE.err_logged = True
            sim.addLog(sim.verbosity_errors, 'EV line controller error: %r' % (e,))
        raise


def sysCall_cleanup():
    if LINE is not None: LINE.shutdown()