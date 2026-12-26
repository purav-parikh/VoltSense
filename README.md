# VoltSense

What happens when one cell in a 12-cell pack drops by 250 mV? The pack voltage barely changes, but the controller detects the imbalance and cuts simulated current. Clearing the fault leaves the trip latched until an idle reset.

![Dashboard showing a simulated trip](Trip.png)

**Try it without a compiler.** Download the repository and open [Replay.html](Replay.html) locally to explore a recorded run.

## Run the simulation

Python generates synthetic sensor readings at a target of 10 Hz. A C++17 process evaluates them using the same controller header as the Arduino UNO Q sketch. The browser dashboard lets you inject faults and inspect the response.

With Python 3.11+ and a C++17 compiler, run these commands from the project directory. On Windows change the output name to local.exe.

```sh
g++ -std=c++17 -O2 local.cpp -o local
python run.py verify
python edge.py
python run.py
```

Open http://127.0.0.1:8765/ and select **Drive**, then **Cell 07**. Remove overrides and try Drive again before resetting in idle.

## Verification

The Windows desktop run passed 87 of 87 assertions and six additional tests. Across ten normal trials and ten injected trials, the controller recorded zero false or missed trips.

The sketch is included for reference. These results cover the desktop simulation only. The model uses illustrative thresholds and must never control real batteries or chargers.
