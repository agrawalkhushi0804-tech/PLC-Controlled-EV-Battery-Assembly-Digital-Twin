"""
Builds the complete 'Smart EV Battery Assembly' scene in CoppeliaSim, attaches the
Python controller (ev_controller.py) and saves  EV_Battery_Assembly.ttt .

Usage:
    pip install coppeliasim-zmqremoteapi-client cbor2
    1) Start CoppeliaSim (4.7 or newer), File > New scene (empty scene).
    2) python build_ev_scene.py  [optional absolute path for the .ttt]
"""
import os, sys

T = 0.40                                   # belt top height (m)
STATIONS = [  # name, x, plate colour
    ('FEED', -1.40, (0.35, 0.45, 0.75)), ('ASM1', -0.80, (0.95, 0.55, 0.10)),
    ('ASM2', -0.20, (0.95, 0.80, 0.10)), ('TEST', 0.40, (0.60, 0.30, 0.85)),
    ('INSP', 1.00, (0.10, 0.70, 0.70))]
HEADS = ('ASM1', 'ASM2', 'TEST', 'INSP')


def build_scene(sim, controller_code, save_path=None):
    W = sim.handle_world

    def style(h, col):
        sim.setShapeColor(h, None, sim.colorcomponent_ambient_diffuse, list(col))
        sim.setObjectInt32Param(h, sim.shapeintparam_static, 1)
        sim.setObjectInt32Param(h, sim.shapeintparam_respondable, 0)

    def shape(kind, name, size, pos, col, parent=None):
        h = sim.createPrimitiveShape(kind, list(size), 0)
        style(h, col)
        sim.setObjectAlias(h, name)
        sim.setObjectPosition(h, list(pos), W)
        if parent is not None:
            sim.setObjectParent(h, parent, True)
        return h

    box = lambda n, s, p, c, par=None: shape(sim.primitiveshape_cuboid, n, s, p, c, par)
    cyl = lambda n, d, h, p, c, par=None: shape(sim.primitiveshape_cylinder, n, (d, d, h), p, c, par)
    ball = lambda n, d, p, c: shape(sim.primitiveshape_spheroid, n, (d, d, d), p, c)

    def dummy(name, pos):
        h = sim.createDummy(0.05)
        sim.setObjectAlias(h, name)
        sim.setObjectPosition(h, list(pos), W)
        return h

    # ---- conveyor -----------------------------------------------------------
    box('Belt', (3.6, 0.5, T), (0.0, 0.0, T / 2), (0.22, 0.22, 0.25))

    # ---- stations: plate, frame, gripper/probe head, stack light, position dummy
    for name, x, col in STATIONS:
        box('Plate_' + name, (0.5, 0.4, 0.004), (x, 0, T + 0.002), col)
        dummy('Pos_' + name, (x, 0.0, T))
        pole_h = T + 0.45
        cyl('Pole_' + name, 0.02, pole_h, (x + 0.30, -0.36, pole_h / 2), (0.3, 0.3, 0.3))
        ball('Light_' + name, 0.08, (x + 0.30, -0.36, pole_h + 0.04), (0.45, 0.45, 0.45))
        if name in HEADS:
            colh = 0.825
            for sy in (-0.33, 0.33):
                box('Col_%s_%d' % (name, sy > 0), (0.04, 0.04, colh), (x, sy, T + colh / 2), (0.55, 0.57, 0.6))
            box('Beam_' + name, (0.06, 0.72, 0.05), (x, 0, T + 0.80), (0.55, 0.57, 0.6))
            head = box('Head_' + name, (0.10, 0.10, 0.06), (x, 0, T + 0.33), (0.9, 0.35, 0.1))
            cyl('Rod_' + name, 0.025, 0.6, (x, 0, T + 0.33 + 0.35), (0.75, 0.75, 0.78), head)

    # ---- component feeders (variant A left/-y, variant B right/+y) ------------
    for tag, sgn, col in (('A', -1, (0.15, 0.35, 0.95)), ('B', 1, (0.10, 0.75, 0.30))):
        box('Ledge' + tag, (0.5, 0.5, T), (-1.40, sgn * 0.5, T / 2), (0.3, 0.3, 0.33))
        box('Hopper' + tag, (0.4, 0.4, 0.3), (-1.40, sgn * 0.95, T + 0.15), col)
        dummy('Pos_Hopper' + tag, (-1.40, sgn * 0.60, T))

    # ---- component magazines beside the assembly stations ----------------------
    box('CellMagazine', (0.3, 0.25, 0.2), (-0.80, -0.68, T + 0.10), (0.15, 0.35, 0.95))
    box('BMSMagazine', (0.3, 0.25, 0.2), (-0.20, -0.68, T + 0.10), (0.0, 0.5, 0.2))

    # ---- accept / reject bins ---------------------------------------------------
    for key, sgn, col in (('Accept', -1, (0.2, 0.6, 0.25)), ('Reject', 1, (0.7, 0.15, 0.15))):
        cy = sgn * 0.85
        box('Bin' + key, (1.2, 0.7, 0.30), (1.55, cy, 0.15), col)
        for i, sy in enumerate((-0.35, 0.35)):
            box('BinWallL%s%d' % (key, i), (1.2, 0.02, 0.1), (1.55, cy + sy, 0.35), col)
        for i, sx in enumerate((-0.6, 0.6)):
            box('BinWallS%s%d' % (key, i), (0.02, 0.7, 0.1), (1.55 + sx, cy, 0.35), col)
        dummy('Pos_Bin' + key, (1.55, cy, 0.30))
    dummy('Pos_Exit', (1.55, 0.0, T))

    # ---- controller (Python child script) ---------------------------------------
    ctrl = dummy('LineController', (-1.8, 0.0, 0.05))
    ok = attach_script(sim, ctrl, controller_code)

    if save_path:
        sim.saveScene(save_path)
    return ok


def attach_script(sim, ctrl, code):
    """Try several ways to create the Python simulation script (API differs between versions)."""
    stype = None
    for n in ('scripttype_simulation', 'scripttype_childscript'):
        try:
            stype = getattr(sim, n)
            break
        except Exception:
            pass
    if stype is None:
        stype = 1
    print('script type constant =', stype)
    no_hdr = code.split('\n', 1)[1] if code.startswith('#python') else code

    def make(src, lang):
        h = sim.createScript(stype, src, 0, lang)
        print('  createScript ->', h)
        sim.setObjectParent(h, ctrl, False)          # newer API: a script is an object; parent it to attach
        if sim.getObjectParent(h) != ctrl:
            raise Exception('script was not attached to LineController')
        try:
            print('  script language =', sim.getStringProperty(h, 'language'))
        except Exception:
            pass

    attempts = (('createScript(python) + setObjectParent', lambda: make(code, 'python')),
                ('createScript(python, no header)', lambda: make(no_hdr, 'python')),
                ('createScript(auto language from #python header)', lambda: make(code, '')))
    for name, fn in attempts:
        try:
            print('Attaching script via', name, '...')
            fn()
            print('Script attached OK.')
            return True
        except Exception as e:
            print('  failed:', e)
    print('\n*** Could not attach the script automatically. The scene objects ARE built and will be saved. ***')
    print('Do this once by hand in CoppeliaSim:')
    print('  1. Right-click the object "LineController" in the scene hierarchy -> Add -> Associated child script -> Non-threaded -> Python')
    print('  2. Double-click the new script icon, delete its contents, paste ALL of ev_controller.py, close the editor.')
    print('  3. File -> Save scene as ... EV_Battery_Assembly.ttt')
    return False


def main():
    from coppeliasim_zmqremoteapi_client import RemoteAPIClient
    here = os.path.dirname(os.path.abspath(__file__))
    code = open(os.path.join(here, 'ev_controller.py'), encoding='utf-8').read()
    out = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(here, 'EV_Battery_Assembly.ttt')
    client = RemoteAPIClient()
    sim = client.require('sim')
    if sim.getSimulationState() != sim.simulation_stopped:
        sim.stopSimulation()
    try:
        sim.getObject('/Belt')
        sys.exit('This scene is already built. In CoppeliaSim use File > New scene, then run again.')
    except SystemExit:
        raise
    except Exception:
        pass
    ok = build_scene(sim, code, out)
    print('Scene saved to', out)
    if ok:
        print('Press PLAY in CoppeliaSim. Dashboard opens automatically; CSV log: ~/EV_Battery_Traceability.csv')


if __name__ == '__main__':
    main()