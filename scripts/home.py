import argparse

from z1_sdk2_dds import (
    DEFAULT_DOMAIN_ID,
    DEFAULT_MODE,
    DEFAULT_PREFIX,
    DDS_KD,
    DDS_KP,
    ZERO_Q,
    create_reader,
    create_writer,
    csv_vector,
    fmt,
    move_to,
    require_snapshot,
)


def main():
    parser = argparse.ArgumentParser(description="Move Unitree Z1 to a target joint pose through unitree_sdk2py DDS.")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    parser.add_argument("--domain-id", type=int, default=DEFAULT_DOMAIN_ID)
    parser.add_argument("--interface", default=None, help="DDS network interface, for example eth0.")
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--hold-seconds", type=float, default=1.0)
    parser.add_argument("--rate", type=float, default=250.0)
    parser.add_argument("--mode", type=int, default=DEFAULT_MODE)
    parser.add_argument("--target", default=",".join(str(value) for value in ZERO_Q))
    args = parser.parse_args()

    if args.timeout <= 0.0:
        raise ValueError("--timeout must be > 0")
    if args.duration <= 0.0:
        raise ValueError("--duration must be > 0")
    if args.hold_seconds < 0.0:
        raise ValueError("--hold-seconds must be >= 0")
    if args.rate <= 0.0:
        raise ValueError("--rate must be > 0")

    target_q = csv_vector(args.target)
    reader = create_reader(args.prefix, domain_id=args.domain_id, network_interface=args.interface)
    writer = create_writer(args.prefix, domain_id=args.domain_id, network_interface=args.interface)

    print(f"subscribing: {args.prefix}/lowstate")
    print(f"publishing:  {args.prefix}/lowcmd")
    print(f"domain_id={args.domain_id}, interface={args.interface}")

    try:
        start = require_snapshot(reader, args.timeout)["q"][: len(target_q)]
        print("current q:", fmt(start))
        print("target q: ", fmt(target_q))

        samples = move_to(
            writer,
            start,
            target_q,
            duration=args.duration,
            rate=args.rate,
            hold_seconds=args.hold_seconds,
            kp=DDS_KP,
            kd=DDS_KD,
            mode=args.mode,
        )
        final = require_snapshot(reader, 0.5)["q"][: len(target_q)]
        print(f"sent {samples} command samples")
        print("final q:  ", fmt(final))
        print("error:    ", fmt([actual - target for actual, target in zip(final, target_q)]))
    finally:
        writer.close()
        reader.close()


if __name__ == "__main__":
    main()
