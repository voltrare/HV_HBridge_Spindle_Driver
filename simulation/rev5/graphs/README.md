# Rev 5 graphs

Drawn on 28 and 29 December 2026 **while Rev 5 was being designed, before the PCB layout**.
Use them to see how things behave. For the final numbers use the `results_*.txt` files in the folder above.

| Graph | Shows |
|---|---|
| `ssv_load_vs_frequency.png` | How fast the spindle speed can be varied (SSV) at different loads. Without braking, a light load slows down too slowly |
| `bare_bridge_spike.png` | Voltage spike at a MOSFET: bare bridge 549 V, early Rev 5 with spike filters 241 V |
| `bus_voltage_vs_brake_time.png` | Bus voltage after releasing the full brake early: 106 V at most with the 3.5 ohm motor |
| `long_vs_pulsed_brake.png` | One long brake keeps the bus at 100 V. Short brake pulses pump it up until the board switches off at about 145 V |
| `spice_full_brake_2ohm.png` | Full brake with a 2 ohm motor: 37 A peak, bus 116 V if released at the worst moment |
| `spice_working_session.png` | A whole session: start, idle, cut, SSV, slow down, stop, reverse, jam |
| `mosfet_spike_zoom.png` | The spike across Q3 zoomed in: 214 V for a few nanoseconds |
| `part_ratings_used.png` | How much of its rating each part used. Later tests with the real layout gave higher spikes: C21 and C23 reach about 256 V if the FPGA reverses without braking first |
