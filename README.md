# Z1 Unitree SDK2 DDS scripts

This directory rewrites the previous `z1_control_dds` communication helpers on top of `unitree_sdk2py`.

Default topics:

- State: `rt/z1/lowstate` (`unitree_go.msg.dds_.MotorStates_`)
- Command: `rt/z1/lowcmd` (`unitree_go.msg.dds_.MotorCmds_`)

Start the Z1 UDP to DDS bridge first:

```bash
cd /home/unitree/zhudj/Z1/z1_controller/deploy/x86_64
./z1_udp_service --ns z1 --ip 192.168.123.110 --localport 8881
```

Confirm discovery:

```bash
cyclonedds ps | grep z1
```

Use the requested Python environment:

```bash
PY=/home/unitree/miniconda3/envs/z1_control_dds/bin/python
```

Read joint state:

```bash
$PY z1_control_unitree_sdk2/scripts/read_joints.py
```

Hold the current pose:

```bash
$PY z1_control_unitree_sdk2/scripts/joint_control.py --hold
```

Move joint 0 by a small amount:

```bash
$PY z1_control_unitree_sdk2/scripts/joint_control.py --move --joint 0 --delta 0.03 --duration 2
```

Move to a 7-joint target:

```bash
$PY z1_control_unitree_sdk2/scripts/joint_control.py --target "0,0,0,0,0,0,0" --duration 5
```

Move to home or a custom 7-joint pose:

```bash
$PY z1_control_unitree_sdk2/scripts/home.py
$PY z1_control_unitree_sdk2/scripts/home.py --target "0,0,-0.005,-0.074,0,0,0" --duration 8
```

Run the swing demo:

```bash
$PY z1_control_unitree_sdk2/scripts/swing_demo.py --cycles 1
```

If DDS auto interface selection fails, pass the interface used for CycloneDDS:

```bash
$PY z1_control_unitree_sdk2/scripts/read_joints.py --interface eth0
```

The command gains match the previous DDS scripts:

```text
kp = [512.0, 768.0, 768.0, 512.0, 384.0, 256.0, 512.0]
kd = [25.6] * 7
```

Recommended first hardware test order:

1. `read_joints.py`
2. `joint_control.py --hold`
3. `joint_control.py --move --joint 0 --delta 0.03`
