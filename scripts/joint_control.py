import argparse
import time

from z1_sdk2_dds import (
    DEFAULT_DOMAIN_ID,
    DEFAULT_MODE,
    DEFAULT_PREFIX,
    DDS_KD,
    DDS_KP,
    MOTOR_NUM,
    create_reader,
    create_writer,
    csv_vector,
    fmt,
    move_to,
    print_snapshot,
    q_delta,
    require_snapshot,
    wait_for_snapshot,
    write_hold,
)


def print_delta(label, before, after):
    delta = q_delta(before, after)
    if delta is not None:
        print(f"{label} q delta:", fmt(delta))


def main():
    parser = argparse.ArgumentParser(description="Control Unitree Z1 joints through unitree_sdk2py DDS.")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    parser.add_argument("--domain-id", type=int, default=DEFAULT_DOMAIN_ID)
    parser.add_argument("--interface", default=None, help="DDS network interface, for example eth0.")
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--rate", type=float, default=250.0)
    parser.add_argument("--mode", type=int, default=DEFAULT_MODE)
    parser.add_argument("--observe-seconds", type=float, default=1.0)
    parser.add_argument("--hold", action="store_true", help="Hold current joint positions.")
    parser.add_argument("--hold-seconds", type=float, default=1.0)
    parser.add_argument("--move", action="store_true", help="Move one joint by --delta.")
    parser.add_argument("--joint", type=int, default=0)
    parser.add_argument("--delta", type=float, default=0.03)
    parser.add_argument("--target", default=None, help="Comma-separated 7 joint target in rad.")
    parser.add_argument("--duration", type=float, default=2.0)
    parser.add_argument("--settle-seconds", type=float, default=0.5)
    args = parser.parse_args()

    if args.timeout <= 0.0:
        raise ValueError("--timeout must be > 0")
    if args.rate <= 0.0:
        raise ValueError("--rate must be > 0")
    if args.observe_seconds < 0.0:
        raise ValueError("--observe-seconds must be >= 0")
    if args.hold_seconds < 0.0:
        raise ValueError("--hold-seconds must be >= 0")
    if args.duration <= 0.0:
        raise ValueError("--duration must be > 0")
    if args.settle_seconds < 0.0:
        raise ValueError("--settle-seconds must be >= 0")
    if args.joint < 0 or args.joint >= MOTOR_NUM:
        raise ValueError(f"--joint must be in [0, {MOTOR_NUM - 1}]")

    reader = create_reader(args.prefix, domain_id=args.domain_id, network_interface=args.interface)
    writer = create_writer(args.prefix, domain_id=args.domain_id, network_interface=args.interface)
    print(f"subscribing: {args.prefix}/lowstate")
    print(f"publishing:  {args.prefix}/lowcmd")
    print(f"domain_id={args.domain_id}, interface={args.interface}")

    try:
        initial = require_snapshot(reader, args.timeout)
        print_snapshot("initial", initial)
        if any(value != 0 for value in initial["lost"][:MOTOR_NUM]):
            print("warning: at least one motor reports lost != 0")

        if args.observe_seconds > 0.0:
            print(f"observing lowstate for {args.observe_seconds:.1f}s ...")
            time.sleep(args.observe_seconds)

        baseline = require_snapshot(reader, 0.5)
        start_q = baseline["q"][:MOTOR_NUM]

        if not args.hold and not args.move and args.target is None:
            print("state read is working. Add --hold, --move, or --target to publish commands.")
            return

        if args.hold:
            print("publishing hold-current-pose command ...")
            samples = write_hold(
                writer,
                start_q,
                args.hold_seconds,
                args.rate,
                kp=DDS_KP,
                kd=DDS_KD,
                mode=args.mode,
            )
            print(f"sent {samples} hold samples")
            print_snapshot("after hold", wait_for_snapshot(reader, 0.5))

        if args.move:
            print("publishing small single-joint move ...")
            baseline = require_snapshot(reader, 0.5)
            start_q = baseline["q"][:MOTOR_NUM]
            target_q = start_q[:]
            target_q[args.joint] += args.delta
            print("current q:", fmt(start_q))
            print("target q: ", fmt(target_q))
            samples = move_to(
                writer,
                start_q,
                target_q,
                duration=args.duration,
                rate=args.rate,
                hold_seconds=args.hold_seconds,
                kp=DDS_KP,
                kd=DDS_KD,
                mode=args.mode,
            )
            after = wait_for_snapshot(reader, args.settle_seconds)
            print(f"sent {samples} command samples")
            print_snapshot("after move", after)
            print_delta("after move", baseline, after)

        if args.target is not None:
            target_q = csv_vector(args.target)
            baseline = require_snapshot(reader, 0.5)
            start_q = baseline["q"][:MOTOR_NUM]
            print("current q:", fmt(start_q))
            print("target q: ", fmt(target_q))
            samples = move_to(
                writer,
                start_q,
                target_q,
                duration=args.duration,
                rate=args.rate,
                hold_seconds=args.hold_seconds,
                kp=DDS_KP,
                kd=DDS_KD,
                mode=args.mode,
            )
            final = wait_for_snapshot(reader, args.settle_seconds)
            print(f"sent {samples} command samples")
            print_snapshot("final", final)
            if final is not None:
                print(
                    "error:",
                    fmt(
                        [
                            actual - target
                            for actual, target in zip(final["q"][:MOTOR_NUM], target_q)
                        ]
                    ),
                )
    finally:
        writer.close()
        reader.close()


if __name__ == "__main__":
    main()
