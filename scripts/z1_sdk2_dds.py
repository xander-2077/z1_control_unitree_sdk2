import math
import sys
import threading
import time
from pathlib import Path


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
SDK2_PATH = WORKSPACE_ROOT / "third_party" / "unitree_sdk2_python"
if str(SDK2_PATH) not in sys.path:
    sys.path.insert(0, str(SDK2_PATH))

from unitree_sdk2py.core.channel import (  # noqa: E402
    ChannelFactoryInitialize,
    ChannelPublisher,
    ChannelSubscriber,
)
from unitree_sdk2py.idl.default import unitree_go_msg_dds__MotorCmd_  # noqa: E402
from unitree_sdk2py.idl.unitree_go.msg.dds_ import MotorCmds_, MotorStates_  # noqa: E402


MOTOR_NUM = 7
DEFAULT_DOMAIN_ID = 0
DEFAULT_PREFIX = "rt/z1"
DEFAULT_MODE = 1

LEGACY_Z1_SDK_KP = [20.0, 30.0, 30.0, 20.0, 15.0, 10.0, 20.0]
LEGACY_Z1_SDK_KD = [2000.0] * MOTOR_NUM
DDS_KP = [value * 25.6 for value in LEGACY_Z1_SDK_KP]
DDS_KD = [value * 0.0128 for value in LEGACY_Z1_SDK_KD]
ZERO_Q = [0.0] * MOTOR_NUM

_CHANNEL_INIT_LOCK = threading.Lock()
_CHANNEL_INIT_ARGS = None


def initialize_channel(domain_id=DEFAULT_DOMAIN_ID, network_interface=None):
    global _CHANNEL_INIT_ARGS
    args = (int(domain_id), network_interface)
    with _CHANNEL_INIT_LOCK:
        if _CHANNEL_INIT_ARGS is None:
            ChannelFactoryInitialize(args[0], args[1])
            _CHANNEL_INIT_ARGS = args
        elif _CHANNEL_INIT_ARGS != args:
            raise RuntimeError(
                "Unitree SDK2 ChannelFactory is already initialized with "
                f"domain_id={_CHANNEL_INIT_ARGS[0]}, interface={_CHANNEL_INIT_ARGS[1]!r}"
            )


def lowstate_topic(prefix=DEFAULT_PREFIX):
    return f"{prefix}/lowstate"


def lowcmd_topic(prefix=DEFAULT_PREFIX):
    return f"{prefix}/lowcmd"


class Z1StateReader:
    def __init__(
        self,
        prefix=DEFAULT_PREFIX,
        domain_id=DEFAULT_DOMAIN_ID,
        network_interface=None,
        queue_len=10,
    ):
        initialize_channel(domain_id, network_interface)
        self.topic = lowstate_topic(prefix)
        self._lock = threading.Lock()
        self._msg = None
        self._subscriber = ChannelSubscriber(self.topic, MotorStates_)
        self._subscriber.Init(self._on_message, queue_len)

    @property
    def msg(self):
        with self._lock:
            return self._msg

    def close(self):
        self._subscriber.Close()

    def _on_message(self, msg):
        with self._lock:
            self._msg = msg


class Z1CommandWriter:
    def __init__(
        self,
        prefix=DEFAULT_PREFIX,
        domain_id=DEFAULT_DOMAIN_ID,
        network_interface=None,
    ):
        initialize_channel(domain_id, network_interface)
        self.topic = lowcmd_topic(prefix)
        self.msg = MotorCmds_()
        self._publisher = ChannelPublisher(self.topic, MotorCmds_)
        self._publisher.Init()

    def close(self):
        self._publisher.Close()

    def write(self, timeout=None):
        return self._publisher.Write(self.msg, timeout)


def create_reader(prefix=DEFAULT_PREFIX, domain_id=DEFAULT_DOMAIN_ID, network_interface=None):
    return Z1StateReader(prefix, domain_id=domain_id, network_interface=network_interface)


def create_writer(prefix=DEFAULT_PREFIX, domain_id=DEFAULT_DOMAIN_ID, network_interface=None):
    return Z1CommandWriter(prefix, domain_id=domain_id, network_interface=network_interface)


def snapshot(reader):
    if reader.msg is None:
        return None

    states = list(reader.msg.states)
    return {
        "count": len(states),
        "mode": [int(state.mode) for state in states],
        "q": [float(state.q) for state in states],
        "dq": [float(state.dq) for state in states],
        "ddq": [float(state.ddq) for state in states],
        "tau_est": [float(state.tau_est) for state in states],
        "q_raw": [float(state.q_raw) for state in states],
        "dq_raw": [float(state.dq_raw) for state in states],
        "ddq_raw": [float(state.ddq_raw) for state in states],
        "temperature": [int(state.temperature) for state in states],
        "lost": [int(state.lost) for state in states],
    }


def wait_for_snapshot(reader, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        data = snapshot(reader)
        if is_valid_snapshot(data):
            return data
        time.sleep(0.02)
    return snapshot(reader)


def is_valid_snapshot(data):
    if data is None or data["count"] < MOTOR_NUM:
        return False
    return all(math.isfinite(value) for value in data["q"][:MOTOR_NUM])


def require_snapshot(reader, timeout):
    data = wait_for_snapshot(reader, timeout)
    if not is_valid_snapshot(data):
        raise TimeoutError("no valid z1 lowstate received")
    return data


def vector(values, count=MOTOR_NUM):
    parsed = [float(value) for value in values]
    if len(parsed) != count:
        raise ValueError(f"expected {count} values, got {len(parsed)}")
    if any(not math.isfinite(value) for value in parsed):
        raise ValueError("all values must be finite")
    return parsed


def csv_vector(text, count=MOTOR_NUM):
    return vector(text.split(","), count=count)


def fmt(values):
    return [round(float(value), 5) for value in values]


def print_snapshot(label, data):
    if data is None:
        print(f"{label}: no lowstate received")
        return

    print(f"{label}: states={data['count']}")
    print("  mode:", data["mode"][:MOTOR_NUM])
    print("  q:", fmt(data["q"][:MOTOR_NUM]))
    print("  dq:", fmt(data["dq"][:MOTOR_NUM]))
    print("  tau_est:", fmt(data["tau_est"][:MOTOR_NUM]))
    print("  temperature:", data["temperature"][:MOTOR_NUM])
    print("  lost:", data["lost"][:MOTOR_NUM])


def q_delta(before, after):
    if before is None or after is None:
        return None
    return [
        after["q"][idx] - before["q"][idx]
        for idx in range(min(before["count"], after["count"], MOTOR_NUM))
    ]


def _new_motor_cmd(mode, q, dq, tau, kp, kd):
    cmd = unitree_go_msg_dds__MotorCmd_()
    cmd.mode = int(mode)
    cmd.q = float(q)
    cmd.dq = float(dq)
    cmd.tau = float(tau)
    cmd.kp = float(kp)
    cmd.kd = float(kd)
    return cmd


def configure_command(writer, q, dq=None, tau=None, kp=None, kd=None, mode=DEFAULT_MODE):
    dq = ZERO_Q if dq is None else dq
    tau = ZERO_Q if tau is None else tau
    kp = DDS_KP if kp is None else kp
    kd = DDS_KD if kd is None else kd

    q = vector(q)
    dq = vector(dq)
    tau = vector(tau)
    kp = vector(kp)
    kd = vector(kd)

    writer.msg.cmds.clear()
    for idx in range(MOTOR_NUM):
        writer.msg.cmds.append(
            _new_motor_cmd(mode, q[idx], dq[idx], tau[idx], kp[idx], kd[idx])
        )


def update_command(writer, q, dq=None, tau=None, kp=None, kd=None, mode=DEFAULT_MODE):
    if len(writer.msg.cmds) != MOTOR_NUM:
        configure_command(writer, q, dq=dq, tau=tau, kp=kp, kd=kd, mode=mode)
        return

    dq = ZERO_Q if dq is None else dq
    tau = ZERO_Q if tau is None else tau
    kp = DDS_KP if kp is None else kp
    kd = DDS_KD if kd is None else kd

    q = vector(q)
    dq = vector(dq)
    tau = vector(tau)
    kp = vector(kp)
    kd = vector(kd)

    for idx in range(MOTOR_NUM):
        cmd = writer.msg.cmds[idx]
        cmd.mode = int(mode)
        cmd.q = float(q[idx])
        cmd.dq = float(dq[idx])
        cmd.tau = float(tau[idx])
        cmd.kp = float(kp[idx])
        cmd.kd = float(kd[idx])


def write_hold(writer, q, seconds, rate, kp=None, kd=None, mode=DEFAULT_MODE):
    if seconds < 0:
        raise ValueError("seconds must be >= 0")
    if rate <= 0:
        raise ValueError("rate must be > 0")

    update_command(writer, q, kp=kp, kd=kd, mode=mode)
    dt = 1.0 / rate
    deadline = time.time() + seconds
    count = 0
    while time.time() < deadline:
        writer.write()
        count += 1
        time.sleep(dt)
    return count


def smoothstep(alpha):
    alpha = max(0.0, min(1.0, alpha))
    return alpha * alpha * (3.0 - 2.0 * alpha)


def move_to(writer, start_q, target_q, duration, rate, hold_seconds=0.0, kp=None, kd=None, mode=DEFAULT_MODE):
    if duration <= 0:
        raise ValueError("duration must be > 0")
    if rate <= 0:
        raise ValueError("rate must be > 0")

    start_q = vector(start_q)
    target_q = vector(target_q)
    update_command(writer, start_q, kp=kp, kd=kd, mode=mode)
    dt = 1.0 / rate
    t0 = time.time()
    count = 0

    while True:
        elapsed = time.time() - t0
        if elapsed >= duration:
            break

        alpha = smoothstep(elapsed / duration)
        q = [
            (1.0 - alpha) * start + alpha * target
            for start, target in zip(start_q, target_q)
        ]
        dq = [
            (target - start) / duration
            for start, target in zip(start_q, target_q)
        ]
        update_command(writer, q, dq=dq, kp=kp, kd=kd, mode=mode)
        writer.write()
        count += 1
        time.sleep(dt)

    update_command(writer, target_q, dq=ZERO_Q, kp=kp, kd=kd, mode=mode)
    writer.write()
    count += 1

    count += write_hold(writer, target_q, hold_seconds, rate, kp=kp, kd=kd, mode=mode)
    return count
