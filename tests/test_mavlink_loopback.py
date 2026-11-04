import socket
import time

from pymavlink import mavutil

from pctelerc.config import AppSettings
from pctelerc.core import LinkState
from pctelerc.mavlink import MavlinkService


def free_udp_port():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def wait_until(predicate, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


def send_rover_heartbeat(conn):
    conn.mav.heartbeat_send(
        mavutil.mavlink.MAV_TYPE_GROUND_ROVER,
        mavutil.mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA,
        0,
        0,
        mavutil.mavlink.MAV_STATE_ACTIVE,
    )


def test_real_udp_worker_acquires_vehicle_and_stops_cleanly():
    port = free_udp_port()
    service = MavlinkService()
    service.configure(
        AppSettings(
            bind_host="127.0.0.1",
            listen_port=port,
            heartbeat_timeout=1.0,
        )
    )
    service.start()

    rover = mavutil.mavlink_connection(
        f"udpout:127.0.0.1:{port}",
        source_system=42,
        source_component=1,
    )
    try:
        for _ in range(8):
            send_rover_heartbeat(rover)
            if wait_until(lambda: service.snapshot().state == LinkState.CONNECTED, timeout=.35):
                break

        snap = service.snapshot()
        assert snap.state == LinkState.CONNECTED
        assert snap.vehicle_system == 42
        assert snap.vehicle_component == 1
        assert snap.rx_messages >= 1
    finally:
        assert service.stop()
        rover.close()

    stopped = service.snapshot()
    assert not stopped.running
    assert not stopped.control_enabled


def test_wheel_takeover_releases_and_requires_explicit_neutral_reacquisition():
    from pctelerc.core import ControlFrame
    from pymavlink.dialects.v10 import ardupilotmega as wire

    port = free_udp_port()
    service = MavlinkService()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as peer, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as foreign:
        peer.bind(("127.0.0.1", 0))
        peer.setblocking(False)
        endpoint = ("127.0.0.1", port)
        service.configure(AppSettings(
            bind_host="127.0.0.1", listen_port=port, target_host="127.0.0.1",
            target_port=peer.getsockname()[1], elrs_takeover=True, heartbeat_timeout=3,
        ))
        rover = wire.MAVLink(None, srcSystem=42, srcComponent=1)
        decoder = wire.MAVLink(None)

        def switch(sock, boot_ms, pwm):
            channels = [1500] * 18
            channels[5] = pwm
            msg = wire.MAVLink_rc_channels_message(boot_ms, 18, *channels, 255)
            sock.sendto(msg.pack(rover), endpoint)

        def overrides():
            frames = []
            while True:
                try:
                    data = peer.recv(512)
                except BlockingIOError:
                    return frames
                msg = decoder.parse_char(data)
                if msg is not None and msg.get_type() == "RC_CHANNELS_OVERRIDE":
                    frames.append((msg.chan1_raw, msg.chan2_raw, msg.chan6_raw))

        def neutral():
            service.set_control_frame(ControlFrame(0, 0, time.monotonic()), 3)

        service.start()
        try:
            assert wait_until(lambda: service.snapshot().running)
            hb = wire.MAVLink_heartbeat_message(10, 3, 1, 0, 4, 3)
            foreign.sendto(hb.pack(rover), endpoint)
            peer.sendto(hb.pack(rover), endpoint)
            assert wait_until(lambda: service.snapshot().mode == "MANUAL")
            switch(foreign, 10, 1950)
            assert not wait_until(lambda: service.snapshot().takeover_pwm is not None, timeout=.15)
            neutral()
            assert not service.enable_control()[0]
            assert not service.arm()[0]
            assert overrides() == []
            switch(peer, 11, 1950)
            assert wait_until(lambda: service.snapshot().takeover_pwm == 1950)
            service.set_control_frame(ControlFrame(0, 0, time.monotonic(), acquisition_ready=False), 3)
            assert not service.enable_control()[0]
            neutral()
            assert service.enable_control()[0]
            assert wait_until(lambda: (1500, 1500, 65535) in overrides())

            switch(peer, 12, 1050)
            switch(peer, 13, 1950)
            assert wait_until(lambda: service.snapshot().failsafe_latched and service.snapshot().takeover_pwm == 1950)
            assert not service.snapshot().control_enabled
            released = overrides()
            assert released and all(frame == (0, 0, 65535) for frame in released)
            assert not service.arm()[0]

            neutral()
            assert service.enable_control()[0]
            assert wait_until(lambda: (1500, 1500, 65535) in overrides())
            deadline = time.monotonic() + 1.3
            while service.snapshot().control_enabled and time.monotonic() < deadline:
                switch(peer, 13, 1950)  # A repeated FC timestamp cannot renew the permission lease.
                neutral()
                time.sleep(.04)
            assert not service.snapshot().control_enabled
            assert "stale" in service.snapshot().error
        finally:
            assert service.stop()
