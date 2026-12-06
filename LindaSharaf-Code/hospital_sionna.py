# ============================================================================
#  hospital_sionna.py  --  ray-traced RSSI for a hospital ward with NVIDIA Sionna RT
#
#  Run in Google Colab (Runtime -> Change runtime type -> T4 GPU), after
#      !pip install -q sionna-rt
#  What it does
#   1. builds a 50 m x 50 m single-floor hospital ward (patient rooms on both
#      sides of a central corridor) as a Sionna/Mitsuba scene, in 3 versions:
#        A  empty shell (outer walls, floor, ceiling)          - reference
#        B  ward in use, all doors OPEN
#        C  ward at night / fire alarm: room doors CLOSED (wood)
#           and the two corridor fire doors CLOSED (metal)
#   2. a self-test: free-space path loss at 10 m must match the textbook formula
#   3. ray-traces (line of sight + reflections + transmission through walls)
#      the received power from each of the 16 ceiling anchors
#        - at every other anchor           -> 16 x 16 matrix
#        - on a 1 m grid at 1.2 m height   -> 16 x 2500 (where a patient's tag can be)
#   4. saves everything to  hospital_rss.npz  + a floor-plan and a signal-map figure
#  Materials: ITU-R P.2040 parameters at 2.4 GHz (concrete, brick, wood, metal).
# ============================================================================
import os, sys, time, inspect, json
import numpy as np

FREQ = 2.4e9            # Hz (BLE / WiFi / IEEE 802.15.4 sensor nodes)
SIDE, HEIGHT = 50.0, 3.0
ANCHOR_Z, TAG_Z = 2.5, 1.2
GRID_STEP = 2.0         # metres (25 x 25 = 625 floor points)
MAX_DEPTH = 6           # up to 6 interactions: reflections and/or transmissions through walls
C0 = 299_792_458.0

def itu(a, b, c, d, f_ghz):                       # ITU-R P.2040: eps = a f^b, sigma = c f^d
    return a * f_ghz ** b, c * f_ghz ** d
F = FREQ / 1e9
MATS = {   # name: (relative permittivity, conductivity S/m, thickness m)
    'concrete': (*itu(5.24, 0.0, 0.0462, 0.7822, F), 0.30),
    'brick':    (*itu(3.91, 0.0, 0.0238, 0.16,   F), 0.15),
    'wood':     (*itu(1.99, 0.0, 0.0047, 1.0718, F), 0.05),
    'metal':    (1.0, 1.0e7, 0.002),
}

# ---------------------------------------------------------------- geometry
def wall(x1, y1, x2, y2, z0=0.0, z1=HEIGHT):
    return [(x1, y1, z0), (x2, y2, z0), (x2, y2, z1), (x1, y1, z1)]
def slab(z):
    return [(0, 0, z), (SIDE, 0, z), (SIDE, SIDE, z), (0, SIDE, z)]

ROOM_W = SIDE / 8                    # 8 rooms per row, 6.25 m wide
DOOR = 1.2                           # door width (m)
CORR = (22.0, 28.0)                  # corridor between y = 22 and y = 28
BACK = (11.0, 39.0)                  # walls between front (patient) and back rooms
FIRE_X = (SIDE / 3, 2 * SIDE / 3)    # corridor fire doors

def wall_with_doors(y):
    """Horizontal wall at height y with a door gap in front of every room. Returns walls, door panels."""
    walls, doors, x = [], [], 0.0
    for k in range(8):
        c = (k + 0.5) * ROOM_W
        walls.append(wall(x, y, c - DOOR / 2, y)); doors.append(wall(c - DOOR / 2, y, c + DOOR / 2, y))
        x = c + DOOR / 2
    walls.append(wall(x, y, SIDE, y))
    return walls, doors

def build(version):
    q = {'concrete': [], 'brick': [], 'wood': [], 'metal': []}
    q['concrete'] += [wall(0, 0, SIDE, 0), wall(SIDE, 0, SIDE, SIDE), wall(SIDE, SIDE, 0, SIDE), wall(0, SIDE, 0, 0),
                      slab(0.0), slab(HEIGHT)]
    if version in ('B', 'C'):
        for y in (CORR[0], CORR[1], BACK[0], BACK[1]):
            w, d = wall_with_doors(y)
            q['brick'] += w
            if version == 'C':
                q['wood'] += d
        for k in range(1, 8):                      # walls between neighbouring rooms
            x = k * ROOM_W
            q['brick'] += [wall(x, 0, x, CORR[0]), wall(x, CORR[1], x, SIDE)]
        if version == 'C':
            q['metal'] += [wall(fx, CORR[0], fx, CORR[1]) for fx in FIRE_X]
    return {m: v for m, v in q.items() if v}

def write_ply(path, quads):
    V = np.array([p for qd in quads for p in qd], dtype='<f4')
    T = []
    for i in range(len(quads)):
        b = 4 * i
        T += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    T = np.array(T, dtype='<i4')
    F_ = np.empty(len(T), dtype=[('n', 'u1'), ('i', '<i4', (3,))]); F_['n'], F_['i'] = 3, T
    with open(path, 'wb') as f:
        f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %d\nproperty float x\nproperty float y\n'
                 'property float z\nelement face %d\nproperty list uchar int vertex_indices\nend_header\n'
                 % (len(V), len(T))).encode('ascii'))
        f.write(V.tobytes()); f.write(F_.tobytes())

def write_scene(version, folder):
    os.makedirs(os.path.join(folder, 'mesh'), exist_ok=True)
    parts = build(version)
    xml = ['<scene version="3.0.0">', '    <integrator type="path"/>']
    for m in parts:
        er, sg, th = MATS[m]
        xml += [f'    <bsdf type="radio-material" id="custom-{m}-2400">',
                f'        <float name="relative_permittivity" value="{er:.4f}"/>',
                f'        <float name="conductivity" value="{sg:.7g}"/>',
                f'        <float name="thickness" value="{th}"/>', '    </bsdf>']
    for m, quads in parts.items():
        write_ply(os.path.join(folder, 'mesh', f'{m}.ply'), quads)
        xml += [f'    <shape type="ply" id="{m}">', f'        <string name="filename" value="mesh/{m}.ply"/>',
                '        <boolean name="face_normals" value="true"/>', f'        <ref id="custom-{m}-2400" name="bsdf"/>', '    </shape>']
    xml.append('</scene>')
    path = os.path.join(folder, 'scene.xml')
    open(path, 'w').write('\n'.join(xml))
    return path, parts

# ---------------------------------------------------------------- radios
xs = np.linspace(3.0, SIDE - 3.0, 4)
ANCHORS = np.array([(x, y) for x in xs for y in xs])                     # same 16 anchors as the paper
g = np.arange(GRID_STEP / 2, SIDE, GRID_STEP)
GRID = np.array([(x, y) for y in g for x in g])                          # row-major: index = iy * n + ix

def floor_plan_png(fname='hospital_floorplan.png'):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    col = {'concrete': 'k', 'brick': '#8c5a3c', 'wood': '#d9a441', 'metal': '#1f63b8'}
    for m, quads in build('C').items():
        for qd in quads:
            if qd[0][2] == qd[2][2]:
                continue                                                 # skip floor / ceiling
            ax.plot([qd[0][0], qd[1][0]], [qd[0][1], qd[1][1]], color=col[m], lw=3 if m == 'metal' else 1.6)
    ax.scatter(ANCHORS[:, 0], ANCHORS[:, 1], marker='^', s=70, color='#c2410c', zorder=3, label='anchor (ceiling)')
    for mname, c in col.items():
        ax.plot([], [], color=c, lw=2, label={'concrete': 'outer wall (concrete)', 'brick': 'room wall (brick)',
                                                'wood': 'door (closed in C)', 'metal': 'fire door (closed in C)'}[mname])
    ax.text(25, 25, 'corridor', ha='center', va='center', fontsize=10, color='gray')
    ax.set_xlim(-1, 51); ax.set_ylim(-1, 51); ax.set_aspect('equal'); ax.set_xlabel('x (m)'); ax.set_ylabel('y (m)')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.1), ncol=2, fontsize=8, frameon=False)
    ax.set_title('Hospital ward used for ray tracing (50 m x 50 m)')
    fig.savefig(fname, dpi=200, bbox_inches='tight'); plt.close(fig)

# ---------------------------------------------------------------- Sionna part
def accepted(fn, wanted):
    try:
        names = set(inspect.signature(fn).parameters)
    except Exception:
        return wanted
    use = {k: v for k, v in wanted.items() if k in names}
    skipped = sorted(set(wanted) - set(use))
    if skipped:
        print('   (this Sionna version does not take: ' + ', '.join(skipped) + ')')
    return use

def path_power(paths):
    out = paths.cir(out_type='numpy')
    a = out[0] if isinstance(out, (tuple, list)) else out
    if isinstance(a, (tuple, list)):                                     # (real, imag)
        a = np.asarray(a[0]) + 1j * np.asarray(a[1])
    a = np.asarray(a)
    ax = tuple(range(1, a.ndim))
    ax = (1, 3, 4, 5) if a.ndim == 6 else (1, 3, 4) if a.ndim == 5 else ax
    return (np.abs(a) ** 2).sum(axis=ax)                                 # [num_rx, num_tx], incoherent sum

def run_scene(rt, xml, label):
    scene = rt.load_scene(xml, merge_shapes=False)
    scene.frequency = FREQ
    scene.tx_array = rt.PlanarArray(num_rows=1, num_cols=1, vertical_spacing=0.5, horizontal_spacing=0.5, pattern='iso', polarization='V')
    scene.rx_array = scene.tx_array
    for i, (x, y) in enumerate(ANCHORS):
        scene.add(rt.Receiver(name=f'a{i}', position=[float(x), float(y), ANCHOR_Z]))
    for j, (x, y) in enumerate(GRID):
        scene.add(rt.Receiver(name=f'g{j}', position=[float(x), float(y), TAG_Z]))
    solver = rt.PathSolver()
    kw = accepted(solver.__call__, dict(max_depth=MAX_DEPTH, los=True, specular_reflection=True, diffuse_reflection=False,
                                        refraction=True, diffraction=False, synthetic_array=True, samples_per_src=10**6))
    P = np.zeros((len(ANCHORS), len(ANCHORS) + len(GRID)))
    t0 = time.time()
    for i, (x, y) in enumerate(ANCHORS):                                 # one anchor at a time (saves memory)
        tx = rt.Transmitter(name='tx', position=[float(x), float(y), ANCHOR_Z])
        scene.add(tx)
        P[i] = path_power(solver(scene, **kw))[:, 0]
        scene.remove('tx')
        print(f'   scene {label}: anchor {i + 1:2d}/16 done ({time.time() - t0:5.0f} s)', flush=True)
    with np.errstate(divide='ignore'):
        rss = 10 * np.log10(P)                                           # dBm for a 0 dBm transmitter, 0 dBi antennas
    return rss, kw

def self_test(rt):
    scene = rt.load_scene()                                              # empty scene
    scene.frequency = FREQ
    scene.tx_array = rt.PlanarArray(num_rows=1, num_cols=1, vertical_spacing=0.5, horizontal_spacing=0.5, pattern='iso', polarization='V')
    scene.rx_array = scene.tx_array
    scene.add(rt.Transmitter(name='t', position=[0.0, 0.0, 10.0]))
    scene.add(rt.Receiver(name='r', position=[10.0, 0.0, 10.0]))
    solver = rt.PathSolver()
    p = path_power(solver(scene, **accepted(solver.__call__, dict(max_depth=0, los=True, synthetic_array=True))))
    got = -10 * np.log10(float(np.ravel(p)[0]))
    want = 20 * np.log10(4 * np.pi * 10.0 * FREQ / C0)
    print(f'SELF-TEST free space at 10 m: Sionna {got:.2f} dB, formula {want:.2f} dB -> '
          + ('PASS' if abs(got - want) < 0.5 else 'FAIL (send me this output)'))
    return got, want

def signal_map_png(rss_by_scene, anchor=5, fname='hospital_signal_map.png'):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    n = len(g)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.8), constrained_layout=True)
    for ax, lab in zip(axs, ['B', 'C']):
        m = rss_by_scene[lab][anchor, 16:].reshape(n, n)
        im = ax.imshow(np.clip(m, -110, -30), origin='lower', extent=[0, SIDE, 0, SIDE], cmap='viridis', vmin=-100, vmax=-35)
        ax.scatter(*ANCHORS[anchor], marker='^', s=80, color='red')
        ax.set_title({'B': 'B: ward in use, doors open', 'C': 'C: doors and fire doors closed'}[lab])
        ax.set_xlabel('x (m)'); ax.set_ylabel('y (m)')
    fig.colorbar(im, ax=axs, label='received signal strength (dBm)')
    fig.savefig(fname, dpi=200); plt.close(fig)

if __name__ == '__main__':
    floor_plan_png()
    print('floor plan written: hospital_floorplan.png')
    if '--geometry-only' in sys.argv:
        sys.exit(0)
    import sionna.rt as rt
    version = str(getattr(rt, '__version__', 'unknown'))
    print('Sionna RT version:', version)
    got, want = self_test(rt)
    out, kws = {}, None
    print('device:', 'GPU' if 'cuda' in str(getattr(__import__('mitsuba'), 'variant', lambda: '')()) else 'CPU (slow: Runtime -> Change runtime type -> T4 GPU)', flush=True)
    for lab in ['B', 'C']:
        xml, _ = write_scene(lab, f'scene_{lab}')
        print(f'ray tracing scene {lab} ...', flush=True)
        out[lab], kws = run_scene(rt, xml, lab)
        ok = np.isfinite(out[lab][:, 16:]).mean() * 100
        print(f'   scene {lab}: {ok:.1f}% of (anchor, grid point) pairs have at least one path')
    np.savez_compressed('hospital_rss.npz', rss_B=out['B'], rss_C=out['C'], anchors=ANCHORS, grid=GRID,
                        grid_step=GRID_STEP, anchor_z=ANCHOR_Z, tag_z=TAG_Z, freq=FREQ,
                        info=json.dumps(dict(sionna_version=version, solver_options=kws, self_test=[got, want],
                                             materials={k: list(v) for k, v in MATS.items()})))
    signal_map_png(out)
    print('DONE: download hospital_rss.npz, hospital_floorplan.png and hospital_signal_map.png')
