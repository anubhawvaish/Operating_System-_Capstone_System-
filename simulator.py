#!/usr/bin/env python3
"""
Dynamic Memory Allocation Simulator
===================================
Operating Systems Capstone - Project 6

Simulates three memory placement strategies:
    * First Fit  - first hole that is big enough
    * Best Fit   - smallest hole that is big enough
    * Worst Fit  - largest hole

Two memory models are supported:
    * dynamic - a block is split; the leftover becomes a smaller free hole
                (variable partitions, so no internal fragmentation)
    * fixed   - a block holds at most one process; the unused part of the
                block is wasted (internal fragmentation)

For each strategy the program reports the allocation trace, unallocated
processes, remaining memory, internal/external fragmentation, and draws a
memory map and a comparison graph.

Usage:
    python simulator.py                       # interactive menu
    python simulator.py --demo                # run the textbook example
    python simulator.py -b 100 500 200 300 600 -p 212 417 112 426
    python simulator.py --demo --mode fixed --no-show
"""

import argparse
import os
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

STRATEGIES = ("First Fit", "Best Fit", "Worst Fit")
MODES = ("dynamic", "fixed")

MAX_ITEMS = 20          # maximum number of blocks / processes accepted
MAX_SIZE = 1_000_000    # maximum size of a single block / process

SAMPLE_BLOCKS = [100, 500, 200, 300, 600]
SAMPLE_PROCESSES = [212, 417, 112, 426]


class InputError(ValueError):
    """Raised when user input is invalid."""


# --------------------------------------------------------------------------
# Input validation
# --------------------------------------------------------------------------
def validate_sizes(values: List[int], label: str) -> List[int]:
    """Check an already-parsed list of sizes."""
    if not values:
        raise InputError(f"{label}: enter at least one value.")
    if len(values) > MAX_ITEMS:
        raise InputError(f"{label}: at most {MAX_ITEMS} values are allowed.")
    for v in values:
        if isinstance(v, bool) or not isinstance(v, int):
            raise InputError(f"{label}: '{v}' is not a whole number.")
        if v <= 0:
            raise InputError(f"{label}: {v} must be greater than 0.")
        if v > MAX_SIZE:
            raise InputError(f"{label}: {v} is too large (maximum {MAX_SIZE}).")
    return list(values)


def parse_sizes(text: str, label: str) -> List[int]:
    """Convert text such as '100 500, 200' into a validated list of ints."""
    tokens = text.replace(",", " ").split()
    if not tokens:
        raise InputError(f"{label}: enter at least one value.")
    values = []
    for tok in tokens:
        try:
            values.append(int(tok))
        except ValueError:
            raise InputError(f"{label}: '{tok}' is not a whole number.") from None
    return validate_sizes(values, label)


# --------------------------------------------------------------------------
# Core simulation
# --------------------------------------------------------------------------
@dataclass
class Placement:
    process: int                 # process number (1-based)
    size: int
    block: Optional[int]         # block number (1-based) or None if not placed
    hole_before: Optional[int]   # size of the hole chosen, before placement
    leftover: Optional[int]      # free space (dynamic) or wasted space (fixed)


@dataclass
class Result:
    strategy: str
    mode: str
    blocks: List[int]
    processes: List[int]
    placements: List[Placement]
    contents: List[List[Tuple[int, int]]]   # per block: [(process, size), ...]
    avail: List[int]                         # free space still usable per block
    internal_waste: List[int]                # wasted space per block (fixed mode)
    metrics: Dict[str, float]


def _pick_block(avail: List[int], size: int, strategy: str) -> Optional[int]:
    """Return the index of the block chosen by the strategy, or None."""
    candidates = [i for i, free in enumerate(avail) if free >= size]
    if not candidates:
        return None
    if strategy == "First Fit":
        return candidates[0]
    if strategy == "Best Fit":
        return min(candidates, key=lambda i: (avail[i], i))
    # Worst Fit: largest hole, lowest index on ties
    return max(candidates, key=lambda i: (avail[i], -i))


def _compute_metrics(blocks, processes, placements, avail, waste, mode) -> Dict[str, float]:
    total = sum(blocks)
    used = sum(p.size for p in placements if p.block is not None)
    allocated = sum(1 for p in placements if p.block is not None)
    failed = [p for p in placements if p.block is None]

    free_total = sum(avail)
    largest_hole = max(avail) if avail else 0
    internal = sum(waste) if mode == "fixed" else 0

    # External fragmentation: enough free memory in total for a waiting
    # process, but split into holes that are individually too small.
    external = free_total if any(p.size <= free_total for p in failed) else 0

    # Fragmentation index: how scattered the free memory is (0 = one hole).
    frag_index = (1 - largest_hole / free_total) * 100 if free_total else 0.0

    return {
        "total_memory": total,
        "used_memory": used,
        "allocated": allocated,
        "unallocated": len(failed),
        "free_total": free_total,
        "largest_hole": largest_hole,
        "internal_frag": internal,
        "external_frag": external,
        "utilization": used / total * 100,
        "fragmentation_index": frag_index,
    }


def simulate(blocks: List[int], processes: List[int], strategy: str,
             mode: str = "dynamic") -> Result:
    """Run one placement strategy and return the full result."""
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown strategy '{strategy}'.")
    if mode not in MODES:
        raise ValueError(f"Unknown mode '{mode}'.")
    blocks = validate_sizes(blocks, "Memory blocks")
    processes = validate_sizes(processes, "Processes")

    avail = list(blocks)
    contents: List[List[Tuple[int, int]]] = [[] for _ in blocks]
    waste = [0] * len(blocks)
    placements: List[Placement] = []

    for pid, size in enumerate(processes, start=1):
        idx = _pick_block(avail, size, strategy)
        if idx is None:
            placements.append(Placement(pid, size, None, None, None))
            continue
        hole = avail[idx]
        contents[idx].append((pid, size))
        if mode == "dynamic":
            avail[idx] -= size
            leftover = avail[idx]
        else:                       # fixed partitions: block is now closed
            waste[idx] = blocks[idx] - size
            avail[idx] = 0
            leftover = waste[idx]
        placements.append(Placement(pid, size, idx + 1, hole, leftover))

    metrics = _compute_metrics(blocks, processes, placements, avail, waste, mode)
    return Result(strategy, mode, list(blocks), list(processes), placements,
                  contents, avail, waste, metrics)


def run_all(blocks: List[int], processes: List[int], mode: str = "dynamic") -> List[Result]:
    return [simulate(blocks, processes, s, mode) for s in STRATEGIES]


def best_strategy(results: List[Result]) -> Result:
    """Most processes placed first, then least fragmentation, then order."""
    return min(
        results,
        key=lambda r: (r.metrics["unallocated"],
                       r.metrics["internal_frag"] + r.metrics["external_frag"],
                       r.metrics["fragmentation_index"]),
    )


# --------------------------------------------------------------------------
# Text output
# --------------------------------------------------------------------------
def print_result(res: Result) -> None:
    title = f"{res.strategy}  ({res.mode} partitions)"
    print("\n" + "=" * 64)
    print(title)
    print("=" * 64)

    leftover_label = "Leftover" if res.mode == "dynamic" else "Wasted"
    print(f"{'Process':<9}{'Size':>6}   {'Block':<8}{'Hole before':>12}{leftover_label:>10}")
    print("-" * 64)
    for p in res.placements:
        if p.block is None:
            print(f"P{p.process:<8}{p.size:>6}   {'--':<8}{'NOT ALLOCATED':>22}")
        else:
            print(f"P{p.process:<8}{p.size:>6}   B{p.block:<7}{p.hole_before:>12}{p.leftover:>10}")

    print("\nFinal memory status")
    print(f"{'Block':<7}{'Size':>7}  {'Holds':<18}{'Free/Wasted':>12}")
    print("-" * 46)
    for i, size in enumerate(res.blocks):
        holds = ", ".join(f"P{pid}({s})" for pid, s in res.contents[i]) or "-"
        remaining = size - sum(s for _, s in res.contents[i])
        print(f"B{i + 1:<6}{size:>7}  {holds:<18}{remaining:>12}")

    m = res.metrics
    print("\nMetrics")
    print(f"  Processes allocated   : {m['allocated']} of {len(res.processes)}")
    unalloc = [f"P{p.process}({p.size})" for p in res.placements if p.block is None]
    print(f"  Unallocated processes : {', '.join(unalloc) if unalloc else 'none'}")
    print(f"  Memory used           : {m['used_memory']} / {m['total_memory']}  ({m['utilization']:.1f}%)")
    print(f"  Remaining free memory : {m['free_total']}  (largest hole: {m['largest_hole']})")
    print(f"  Internal fragmentation: {m['internal_frag']}")
    print(f"  External fragmentation: {m['external_frag']}")
    print(f"  Fragmentation index   : {m['fragmentation_index']:.1f}%")


def print_comparison(results: List[Result]) -> None:
    print("\n" + "=" * 78)
    print("ALGORITHM COMPARISON")
    print("=" * 78)
    header = (f"{'Algorithm':<12}{'Alloc':>7}{'Failed':>8}{'Util%':>8}"
              f"{'Free':>8}{'Internal':>10}{'External':>10}{'FragIdx%':>10}")
    print(header)
    print("-" * 78)
    for r in results:
        m = r.metrics
        print(f"{r.strategy:<12}{m['allocated']:>7}{m['unallocated']:>8}{m['utilization']:>8.1f}"
              f"{m['free_total']:>8}{m['internal_frag']:>10}{m['external_frag']:>10}"
              f"{m['fragmentation_index']:>10.1f}")
    best = best_strategy(results)
    tied = [r.strategy for r in results
            if r.metrics["unallocated"] == best.metrics["unallocated"]
            and r.metrics["internal_frag"] + r.metrics["external_frag"]
            == best.metrics["internal_frag"] + best.metrics["external_frag"]]
    if len(tied) > 1:
        print(f"\nResult: {', '.join(tied)} perform equally well for this input.")
    else:
        print(f"\nResult: {best.strategy} performs best for this input "
              f"(fewest unallocated processes, then least fragmentation).")


# --------------------------------------------------------------------------
# Graphs
# --------------------------------------------------------------------------
def _get_pyplot(show: bool):
    import matplotlib
    headless = sys.platform.startswith("linux") and not (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    if not show or headless:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def plot_memory_maps(results: List[Result], path: str, show: bool = False) -> None:
    """Draw one memory map per strategy (one row per block)."""
    plt = _get_pyplot(show)
    cmap = plt.get_cmap("tab20")
    nblocks = len(results[0].blocks)
    max_size = max(results[0].blocks)

    fig, axes = plt.subplots(len(results), 1,
                             figsize=(11, (0.55 * nblocks + 1.4) * len(results)))
    if len(results) == 1:
        axes = [axes]

    for ax, res in zip(axes, results):
        for i, size in enumerate(res.blocks):
            left = 0
            for pid, psize in res.contents[i]:
                ax.barh(i, psize, left=left, color=cmap((pid - 1) % 20), edgecolor="black")
                if psize / max_size > 0.06:
                    ax.text(left + psize / 2, i, f"P{pid}", ha="center", va="center", fontsize=8)
                left += psize
            unused = size - left
            if unused > 0:
                ax.barh(i, unused, left=left, color="#e6e6e6", edgecolor="black",
                        hatch="//" if (res.mode == "fixed" and res.contents[i]) else None)
                if unused / max_size > 0.06:
                    ax.text(left + unused / 2, i, str(unused), ha="center", va="center",
                            fontsize=8, color="#444444")
        ax.set_yticks(range(nblocks))
        ax.set_yticklabels([f"B{i + 1} ({s})" for i, s in enumerate(res.blocks)])
        ax.invert_yaxis()
        ax.set_xlim(0, max_size * 1.02)
        ax.set_xlabel("Memory size")
        unalloc = [f"P{p.process}" for p in res.placements if p.block is None]
        note = f"  |  not allocated: {', '.join(unalloc)}" if unalloc else ""
        ax.set_title(f"{res.strategy} ({res.mode})  -  grey = free"
                     f"{' / hatched = wasted' if res.mode == 'fixed' else ''}{note}",
                     fontsize=10)

    fig.tight_layout()
    fig.savefig(path, dpi=130)
    if show:
        plt.show()
    plt.close(fig)


def plot_comparison(results: List[Result], path: str, show: bool = False) -> None:
    """Bar charts comparing the strategies."""
    plt = _get_pyplot(show)
    names = [r.strategy for r in results]
    colors = ["#4c78a8", "#f58518", "#54a24b"]

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))

    allocated = [r.metrics["allocated"] for r in results]
    bars = axes[0].bar(names, allocated, color=colors)
    axes[0].set_title("Processes allocated")
    axes[0].set_ylim(0, len(results[0].processes) + 1)
    axes[0].bar_label(bars)

    util = [r.metrics["utilization"] for r in results]
    bars = axes[1].bar(names, util, color=colors)
    axes[1].set_title("Memory utilization (%)")
    axes[1].set_ylim(0, 105)
    axes[1].bar_label(bars, fmt="%.1f")

    x = range(len(results))
    width = 0.38
    internal = [r.metrics["internal_frag"] for r in results]
    external = [r.metrics["external_frag"] for r in results]
    axes[2].bar([i - width / 2 for i in x], internal, width, label="Internal", color="#e45756")
    axes[2].bar([i + width / 2 for i in x], external, width, label="External", color="#72b7b2")
    axes[2].set_xticks(list(x))
    axes[2].set_xticklabels(names)
    axes[2].set_title("Fragmentation (memory units)")
    axes[2].legend()

    mode = results[0].mode
    fig.suptitle(f"Memory allocation comparison ({mode} partitions)", fontsize=12)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    if show:
        plt.show()
    plt.close(fig)


def make_graphs(results: List[Result], outdir: str, show: bool) -> None:
    try:
        os.makedirs(outdir, exist_ok=True)
        map_path = os.path.join(outdir, "memory_map.png")
        cmp_path = os.path.join(outdir, "comparison_graph.png")
        plot_memory_maps(results, map_path, show)
        plot_comparison(results, cmp_path, show)
        print(f"\nGraphs saved:\n  {map_path}\n  {cmp_path}")
    except ImportError:
        print("\n[!] matplotlib is not installed, so graphs were skipped.\n"
              "    Install it with:  pip install matplotlib")
    except OSError as exc:
        print(f"\n[!] Could not save graphs: {exc}")


# --------------------------------------------------------------------------
# Running + interactive menu
# --------------------------------------------------------------------------
def run_simulation(blocks, processes, mode, outdir, show) -> None:
    results = run_all(blocks, processes, mode)
    print(f"\nMemory blocks : {blocks}")
    print(f"Processes     : {processes}")
    print(f"Memory model  : {mode} partitions")
    for res in results:
        print_result(res)
    print_comparison(results)
    make_graphs(results, outdir, show)


def ask_sizes(prompt: str, label: str) -> List[int]:
    while True:
        try:
            return parse_sizes(input(prompt), label)
        except InputError as exc:
            print(f"  Invalid input -> {exc}  Please try again.")


def interactive(mode: str, outdir: str, show: bool) -> None:
    print("=" * 50)
    print("  Dynamic Memory Allocation Simulator")
    print("=" * 50)
    while True:
        print(f"\nCurrent memory model: {mode} partitions")
        print("  1. Enter my own blocks and processes")
        print("  2. Run the sample example")
        print("  3. Switch memory model (dynamic <-> fixed)")
        print("  4. Exit")
        choice = input("Choose an option (1-4): ").strip()
        if choice == "1":
            blocks = ask_sizes("Memory block sizes (e.g. 100 500 200 300 600): ", "Memory blocks")
            procs = ask_sizes("Process sizes      (e.g. 212 417 112 426): ", "Processes")
            run_simulation(blocks, procs, mode, outdir, show)
        elif choice == "2":
            run_simulation(SAMPLE_BLOCKS, SAMPLE_PROCESSES, mode, outdir, show)
        elif choice == "3":
            mode = "fixed" if mode == "dynamic" else "dynamic"
            print(f"Switched to {mode} partitions.")
        elif choice == "4":
            print("Goodbye!")
            return
        else:
            print("  Please enter a number from 1 to 4.")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Dynamic Memory Allocation Simulator "
                                            "(First Fit / Best Fit / Worst Fit)")
    p.add_argument("-b", "--blocks", nargs="+", help="memory block sizes")
    p.add_argument("-p", "--processes", nargs="+", help="process sizes")
    p.add_argument("-m", "--mode", choices=MODES, default="dynamic",
                   help="dynamic (split blocks) or fixed (one process per block)")
    p.add_argument("--demo", action="store_true", help="run the sample example")
    p.add_argument("--outdir", default="output", help="folder for saved graphs")
    p.add_argument("--no-show", action="store_true",
                   help="save graphs but do not open a window")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    show = not args.no_show
    try:
        if args.demo:
            run_simulation(SAMPLE_BLOCKS, SAMPLE_PROCESSES, args.mode, args.outdir, show)
        elif args.blocks or args.processes:
            if not (args.blocks and args.processes):
                raise InputError("Give both --blocks and --processes.")
            blocks = parse_sizes(" ".join(args.blocks), "Memory blocks")
            procs = parse_sizes(" ".join(args.processes), "Processes")
            run_simulation(blocks, procs, args.mode, args.outdir, show)
        else:
            interactive(args.mode, args.outdir, show)
    except InputError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print("\nInterrupted. Goodbye!")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
