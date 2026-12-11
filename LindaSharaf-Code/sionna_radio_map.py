"""
sionna_radio_map.py - draws the wall/NLOS problem with NVIDIA Sionna RT.

One anchor (radio transmitter) is placed in Sionna's built-in street scene.
Sionna RT ray-traces how its signal travels, reflects and is blocked by the
buildings, and colours every 1 m x 1 m cell by received signal strength (RSS).
Dark "shadows" behind buildings = a much weaker signal = the target looks
farther away than it really is. This is the problem the project solves.

Run it in Google Colab (recommended):  first run   !pip install -q sionna-rt
Or on a computer:                       pip install sionna-rt   then   python sionna_radio_map.py
Output: sionna_radio_map.png
"""
import sionna.rt
import matplotlib.pyplot as plt
from sionna.rt import load_scene, PlanarArray, Transmitter, RadioMapSolver

scene = load_scene(sionna.rt.scene.simple_street_canyon)   # built-in scene with buildings
scene.frequency = 2.4e9                                      # 2.4 GHz, like WiFi/BLE sensor nodes
scene.tx_array = PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
scene.rx_array = PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
scene.add(Transmitter(name="anchor", position=[-30, 0, 5], power_dbm=0))   # x, y, height in metres

rm = RadioMapSolver()(scene, max_depth=3, samples_per_tx=10**6, cell_size=(1, 1))
rm.show(metric="rss")
plt.title("Signal strength from one anchor (Sionna RT): buildings block the signal")
plt.savefig("sionna_radio_map.png", dpi=200, bbox_inches="tight")
plt.show()
