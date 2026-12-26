# VoltSense

[**Open the interactive replay**](https://purav-parikh.github.io/puravparikhh.github.io/replay.html) · [C++ controller](controller.h) · [Python model](core.py) · [Test scenarios](suite.py)

A 12-cell battery simulator for testing how a controller responds to faulty sensor readings. The replay runs in your browser using recorded desktop data.

| Select in the replay | What to watch |
| --- | --- |
| Drive | The pack supplies 2 A with all cells at 3.75 V. |
| Weak cell | Cell 7 drops to 3.50 V. The 250 mV spread exceeds the 200 mV threshold and current falls to zero. |
| Restored | The voltage recovers. The fault stays latched. |
| Reset, then Resume | Reset clears the latch in idle. A new drive command restores 2 A. |

![Dashboard showing a simulated trip](Trip.png)

For offline playback, download the repository and open [Replay.html](Replay.html) locally.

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
