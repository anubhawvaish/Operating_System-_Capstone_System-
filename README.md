# Dynamic Memory Allocation Simulator

Operating Systems Capstone – Project 6

## Objective
Simulate how an operating system places processes into free memory using
**First Fit**, **Best Fit** and **Worst Fit**, and compare how much memory is
used and wasted by each strategy.

## OS concepts covered
Contiguous memory allocation, variable and fixed partitions, holes,
internal fragmentation, external fragmentation.

## Tools
Python 3.8+ and `matplotlib` (for graphs only).

```
pip install matplotlib
```

## Files
| File | Purpose |
| --- | --- |
| `simulator.py` | Main program (algorithms, validation, menu, graphs) |
| `test_simulator.py` | 25 test cases (normal, boundary, invalid) |
| `output/` | Sample graphs produced by the demo |

## How to run
```
python simulator.py                    # interactive menu
python simulator.py --demo             # textbook example
python simulator.py -b 100 500 200 300 600 -p 212 417 112 426
python simulator.py --demo --mode fixed
python simulator.py --demo --no-show   # save graphs without opening a window
python -m unittest test_simulator -v   # run the tests
```

## Algorithms
For every process (in the given order) the simulator looks at the holes that
are large enough, then chooses:

| Strategy | Rule |
| --- | --- |
| First Fit | the first hole in memory order |
| Best Fit | the smallest hole that fits |
| Worst Fit | the largest hole |

If no hole is big enough the process is reported as **not allocated**.

### Memory models
* **dynamic** (default) – the chosen block is split; the leftover stays as a
  smaller free hole. Internal fragmentation is 0.
* **fixed** – a block holds one process only; the unused part of that block is
  wasted (internal fragmentation).

## Metrics
| Metric | Meaning |
| --- | --- |
| Utilization % | memory used by processes / total memory |
| Internal fragmentation | space wasted inside an allocated block (fixed mode) |
| External fragmentation | total free memory when a waiting process would fit in the total but no single hole is big enough |
| Fragmentation index | `(1 - largest hole / total free) × 100`; higher = free memory more scattered |

## Sample result (blocks 100 500 200 300 600, processes 212 417 112 426)
| Algorithm | Allocated | Utilization | External frag. |
| --- | --- | --- | --- |
| First Fit | 3 / 4 | 43.6 % | 959 |
| Best Fit | 4 / 4 | 68.6 % | 0 |
| Worst Fit | 3 / 4 | 43.6 % | 959 |

Best Fit is the only strategy that places all four processes for this input.
This will not always be the case; the winner depends on the input.

## Test cases
* **Normal:** textbook example for all three algorithms, fixed-partition waste.
* **Boundary:** exact fit, single block, all memory used, ties between equal holes,
  process larger than every block, enough total memory but no single hole.
* **Invalid input:** empty input, text, decimals, negative, zero, too many
  values, values that are too large.

## Error handling
Invalid input in the menu shows a message and asks again. Invalid command-line
input prints an error and exits with code 2. If `matplotlib` is missing the
text results still work and only the graphs are skipped.

## Limitations
* Processes are placed in the order given and are never freed or moved.
* No compaction or paging – only contiguous allocation is simulated.
* Maximum of 20 blocks and 20 processes, each up to 1,000,000 units.

## Ideas for viva modifications
* Add **Next Fit** (add one more branch in `_pick_block`).
* Add **compaction** to remove external fragmentation.
* Allow processes to **terminate** and free their memory.
