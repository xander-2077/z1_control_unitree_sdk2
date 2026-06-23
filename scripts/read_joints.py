import argparse
import time

from z1_sdk2_dds import (
    DEFAULT_DOMAIN_ID,
    DEFAULT_PREFIX,
    create_reader,
    print_snapshot,
    require_snapshot,
    wait_for_snapshot,
)


def main():
    parser = argparse.ArgumentParser(description="Read Unitree Z1 joint state through unitree_sdk2py DDS.")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    parser.add_argument("--domain-id", type=int, default=DEFAULT_DOMAIN_ID)
    parser.add_argument("--interface", default=None, help="DDS network interface, for example eth0.")
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--duration", type=float, default=0.0, help="0 prints one valid snapshot.")
    parser.add_argument("--rate", type=float, default=2.0)
    args = parser.parse_args()

    if args.timeout <= 0.0:
        raise ValueError("--timeout must be > 0")
    if args.duration < 0.0:
        raise ValueError("--duration must be >= 0")
    if args.rate <= 0.0:
        raise ValueError("--rate must be > 0")

    reader = create_reader(args.prefix, domain_id=args.domain_id, network_interface=args.interface)
    print(f"subscribing: {args.prefix}/lowstate")
    print(f"domain_id={args.domain_id}, interface={args.interface}")

    try:
        data = require_snapshot(reader, args.timeout)
        print_snapshot("initial", data)

        if args.duration == 0.0:
            return

        deadline = time.time() + args.duration
        dt = 1.0 / args.rate
        while time.time() < deadline:
            print_snapshot("sample", wait_for_snapshot(reader, dt))
            time.sleep(dt)
    finally:
        reader.close()


if __name__ == "__main__":
    main()
