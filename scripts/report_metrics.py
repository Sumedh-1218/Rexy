"""Read only local latency counters. No conversation data is printed."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"server"))
from app.metrics import recent


def report(n=50):
    result=recent(n)
    print(f"{'Latency in ms':<21}{'n':>5}{'p50':>10}{'p95':>10}")
    for name,stats in result["stats"].items():
        def value(k):
            return "-" if stats[k] is None else f"{stats[k]:.1f}"
        print(f"{name:<21}{stats['n']:>5}{value('p50'):>10}{value('p95'):>10}")
    print("Audio gaps:",result["audio_drops"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--limit",type=int,default=50)
    report(min(max(parser.parse_args().limit,1),500))
