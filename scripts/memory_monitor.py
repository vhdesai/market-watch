"""Monitor MLX memory usage during runtime."""
import time
import sys


def monitor(interval_sec: int = 5, max_gb: float = 50.0):
    """Continuously monitor MLX metal memory usage."""
    try:
        import mlx.core as mx
    except ImportError:
        print("MLX not available. Install with: pip install mlx")
        sys.exit(1)

    print(f"{'Time':<12} {'Active':>10} {'Peak':>10} {'Cache':>10} {'Status':>10}")
    print("-" * 56)

    while True:
        active = mx.metal.get_active_memory() / 1e9
        peak = mx.metal.get_peak_memory() / 1e9
        cache = mx.metal.get_cache_memory() / 1e9

        status = "✅ OK" if active < max_gb else "⚠️ HIGH"
        timestamp = time.strftime("%H:%M:%S")

        print(f"{timestamp:<12} {active:>8.2f}GB {peak:>8.2f}GB {cache:>8.2f}GB {status:>10}")

        if active > max_gb * 0.9:
            print(f"  ⚠️  WARNING: Approaching {max_gb}GB limit. Clearing cache...")
            mx.metal.clear_cache()

        time.sleep(interval_sec)


if __name__ == "__main__":
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 50.0
    monitor(max_gb=budget)
