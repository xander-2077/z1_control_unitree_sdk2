import argparse

from z1_sdk2_dds import (
    DEFAULT_DOMAIN_ID,
    DEFAULT_MODE,
    DEFAULT_PREFIX,
    DDS_KD,
    DDS_KP,
    create_reader,
    create_writer,
    csv_vector,
    fmt,
    move_to,
    require_snapshot,
)


MH1 = [2.617994, 0.4, -2.755093, 1.470296, 1.3, 1.5, 0.0]
MH2 = [-2.485994, 2.2, -0.102, -1.611829, -1.3, -1.5, 0.0]


def main():
    parser = argparse.ArgumentParser(description="Run the Unitree Z1 swing demo through unitree_sdk2py DDS.")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    parser.add_argument("--domain-id", type=int, default=DEFAULT_DOMAIN_ID)
    parser.add_argument("--interface", default=None, help="DDS network interface, for example eth0.")
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--rate", type=float, default=250.0)
    parser.add_argument("--mode", type=int, default=DEFAULT_MODE)
    parser.add_argument("--setup-duration", type=float, default=3.0)
    parser.add_argument("--swing-duration", type=float, default=4.0)
    parser.add_argument("--hold-seconds", type=float, default=0.1)
    parser.add_argument("--cycles", type=int, default=0, help="0 means run forever.")
    parser.add_argument("--pose-a", default=",".join(str(value) for value in MH1))
    parser.add_argument("--pose-b", default=",".join(str(value) for value in MH2))
    args = parser.parse_args()

    if args.timeout <= 0.0:
        raise ValueError("--timeout must be > 0")
    if args.rate <= 0.0:
        raise ValueError("--rate must be > 0")
    if args.setup_duration <= 0.0:
        raise ValueError("--setup-duration must be > 0")
    if args.swing_duration <= 0.0:
        raise ValueError("--swing-duration must be > 0")
    if args.hold_seconds < 0.0:
        raise ValueError("--hold-seconds must be >= 0")
    if args.cycles < 0:
        raise ValueError("--cycles must be >= 0")

    pose_a = csv_vector(args.pose_a)
    pose_b = csv_vector(args.pose_b)
    reader = create_reader(args.prefix, domain_id=args.domain_id, network_interface=args.interface)
    writer = create_writer(args.prefix, domain_id=args.domain_id, network_interface=args.interface)

    print(f"subscribing: {args.prefix}/lowstate")
    print(f"publishing:  {args.prefix}/lowcmd")
    print(f"domain_id={args.domain_id}, interface={args.interface}")

    try:
        start = require_snapshot(reader, args.timeout)["q"][: len(pose_a)]
        print("current q:", fmt(start))
        print("move to pose A:", fmt(pose_a))

        move_to(
            writer,
            start,
            pose_a,
            duration=args.setup_duration,
            rate=args.rate,
            hold_seconds=args.hold_seconds,
            kp=DDS_KP,
            kd=DDS_KD,
            mode=args.mode,
        )

        cycle = 0
        while args.cycles == 0 or cycle < args.cycles:
            print(f"cycle {cycle + 1}: pose A -> pose B")
            move_to(
                writer,
                pose_a,
                pose_b,
                duration=args.swing_duration,
                rate=args.rate,
                hold_seconds=args.hold_seconds,
                kp=DDS_KP,
                kd=DDS_KD,
                mode=args.mode,
            )
            print(f"cycle {cycle + 1}: pose B -> pose A")
            move_to(
                writer,
                pose_b,
                pose_a,
                duration=args.swing_duration,
                rate=args.rate,
                hold_seconds=args.hold_seconds,
                kp=DDS_KP,
                kd=DDS_KD,
                mode=args.mode,
            )
            cycle += 1
            print(f"completed cycle {cycle}")
    finally:
        writer.close()
        reader.close()


if __name__ == "__main__":
    main()
