"""USB radio transports. Stable a10 Wi-Fi remains in MavlinkService."""
import errno
import socket
import time

from pymavlink import mavutil
from .serial_errors import RadioConnectionError


class VehicleUDP(mavutil.mavudp):
    def __init__(self, bind_host: str, bind_port: int):
        # Exclusive ownership on Windows prevents a second UDP listener from
        # silently taking packets from this socket. Do not enable SO_REUSEADDR.
        self.port = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                self.port.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            self.port.bind((bind_host, bind_port))
            if hasattr(socket, "SIO_UDP_CONNRESET"):
                self.port.ioctl(socket.SIO_UDP_CONNRESET, False)
            mavutil.set_close_on_exec(self.port.fileno())
            self.port.setblocking(False)
            self.udp_server = True
            self.broadcast = False
            self.last_address = None
            self.timeout = 0
            self.clients = set()
            self.clients_last_alive = {}
            self.resolved_destination_addr = None
            mavutil.mavfile.__init__(self, self.port.fileno(), f"{bind_host}:{bind_port}",
                                    source_system=255, source_component=190, input=True)
        except Exception:
            self.port.close()
            raise
        self.fixed_destination: tuple[str, int] | None = None
        self.vehicle_peer: tuple[str, int] | None = None
        self.received_peer: tuple[str, int] | None = None

    def configure_target(self, host: str, port: int):
        self.fixed_destination = (host, port) if host else None

    def lock_vehicle_peer(self):
        if self.received_peer is not None:
            self.vehicle_peer = self.received_peer

    def recv(self, n=None):
        try:
            data, address = self.port.recvfrom(mavutil.UDP_MAX_PACKET_LEN)
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK, errno.ECONNREFUSED) or getattr(exc, "winerror", None) in (10035, 10054):
                return b""
            raise
        # Filter before parsing: unrelated peers cannot refresh the heartbeat or
        # inherit the outbound command stream. Fixed targets identify the bridge
        # by IP and port; dynamic routing locks the first accepted autopilot peer.
        if self.fixed_destination and address != self.fixed_destination:
            return b""
        if self.vehicle_peer and address != self.vehicle_peer:
            return b""
        if self.received_peer is not None and address != self.received_peer:
            # Do not combine partial MAVLink frames from different UDP senders.
            self.mav = self.mav.__class__(self, srcSystem=255, srcComponent=190)
            self.mav.robust_parsing = True
        self.received_peer = address
        return data

    @property
    def destination(self):
        return self.fixed_destination or self.vehicle_peer

    def write(self, buf):
        destination = self.destination
        if destination is None:
            raise OSError("No accepted vehicle UDP peer is available.")
        # pymavlink's default mavudp.write swallows socket errors and broadcasts
        # to every learned client. Surface errors and unicast to the vehicle only.
        sent = self.port.sendto(buf, destination)
        if sent != len(buf):
            raise OSError("Incomplete MAVLink UDP send.")
        return sent

    def recv_msg(self):
        self.pre_message()
        # Drain the current datagram before reading another sender, preserving
        # the source address of every decoded message in a multi-frame packet.
        message = self.mav.parse_char(b"")
        if message is None:
            data = self.recv()
            if data and self.first_byte:
                self.auto_mavlink_version(data)
            message = self.mav.parse_char(data)
        if message is not None:
            self.post_message(message)
        return message


class VehicleSerial(mavutil.mavfile):
    """Bounded USB MAVLink transport for ELRS; no implicit reopen or port scan."""

    def __init__(self, port_name: str, baud: int = 460800):
        import serial
        # Configure control signals before opening to avoid ESP reset on Windows.
        self.port = serial.Serial(port=None, baudrate=baud, timeout=0, write_timeout=.1)
        self.port.dtr = False
        self.port.rts = False
        self.port.port = port_name
        self._pending_since = None
        try:
            self.port.open()
            self.port.reset_input_buffer()
            self.port.reset_output_buffer()
            super().__init__(None, port_name, source_system=255, source_component=190, input=True)
        except Exception:
            # Cleanup must not hide the original USB opening/configuration error.
            try:
                self.port.close()
            except Exception:
                pass
            raise

    @property
    def destination(self):
        return self.port.port if self.port.is_open else None

    def configure_target(self, host, port):
        pass  # Serial routing is established only when opening the selected port.

    def lock_vehicle_peer(self):
        pass  # One physical serial endpoint; the service locks MAVLink identity.

    def recv(self, n=None):
        self.check_health()
        return self.port.read(min(self.port.in_waiting, 4096))

    def check_health(self, *, check_receive=True):
        if not self.port.is_open:
            raise OSError("ELRS USB disconnected; reconnect manually.")
        if check_receive and self.port.in_waiting > 8192:
            raise OSError("ELRS receive backlog; reduce vehicle telemetry and reconnect manually.")
        pending = self.port.out_waiting
        now = time.monotonic()
        if not pending:
            self._pending_since = None
        elif self._pending_since is None:
            self._pending_since = now
        if pending > 64 or (self._pending_since is not None and now - self._pending_since >= .1):
            raise OSError("ELRS serial output is backed up; reconnect manually.")

    def discard_pending_output(self):
        # This only cancels the local USB queue, never the module's RF queue.
        self.port.reset_output_buffer()
        self._pending_since = None

    def write(self, buf):
        # Never add drive commands behind a backed-up local serial queue.
        self.check_health(check_receive=False)
        sent = self.port.write(buf)
        if sent != len(buf):
            raise OSError("Incomplete ELRS serial send.")
        return sent

    def recv_msg(self):
        self.check_health()
        self.pre_message()
        message = self.mav.parse_char(b"")
        if message is None:
            data = self.recv()
            if data and self.first_byte:
                self.auto_mavlink_version(data)
            message = self.mav.parse_char(data)
        if message is not None:
            self.post_message(message)
        return message

    def close(self):
        # A closed link must not replay queued commands when USB is reconnected.
        try:
            if self.port.is_open:
                self.port.reset_output_buffer()
        except Exception:
            pass
        try:
            self.port.close()
        except Exception:
            pass


class VehicleLoRa(VehicleSerial):
    """Native T3-S3 CDC at 115200, carrying CRC-framed TeleRC datagrams."""

    def __init__(self, port_name: str):
        import serial
        from collections import deque
        from .lora import Parser
        self.parser = Parser()
        self.remote_status = None
        self.packets = deque()
        # Native CDC needs DTR asserted for firmware Serial.availableForWrite().
        # RTS is kept low; select the board's native USB port, not a reset-wired adapter.
        self.port = serial.Serial(port=None, baudrate=115200, timeout=0, write_timeout=.02)
        self.port.dtr = True
        self.port.rts = False
        self.port.port = port_name
        try:
            self.port.open()
            self.port.reset_input_buffer()
            mavutil.mavfile.__init__(self, None, port_name, source_system=255, source_component=190, input=True)
        except Exception:
            # Cleanup must not hide the original USB opening/configuration error.
            try:
                self.port.close()
            except Exception:
                pass
            raise

    def read_packet(self):
        import time
        if not self.port.is_open:
            raise OSError("LoRa USB disconnected; reconnect manually.")
        data = self.port.read(min(self.port.in_waiting, 512))
        for packet in self.parser.feed(data, time.monotonic()):
            if len(self.packets) >= 32:
                raise OSError('LoRa USB receive backlog; reconnect required.')
            self.packets.append(packet)
        packet = self.packets.popleft() if self.packets else b''
        from .lora import RemoteStatus
        status = RemoteStatus.parse(packet, time.monotonic())
        if status:
            self.remote_status = status
        return packet

    def check_health(self):
        if not self.port.is_open:
            raise OSError("LoRa USB disconnected; reconnect manually.")

    def recv(self, n=None):
        packet = self.read_packet()
        # Never mix local setup/status text with the MAVLink parser. Each USB
        # datagram contains one complete firmware telemetry frame.
        if not packet:
            return b''
        v1 = packet[0] == 0xfe and len(packet) >= 8 and len(packet) == packet[1] + 8
        v2 = packet[0] == 0xfd and len(packet) >= 12 and len(packet) == packet[1] + 12 + (13 if packet[2] & 1 else 0)
        return packet if v1 or v2 else b''

    def write(self, buf):
        from .lora import encode
        import time
        deadline = time.monotonic() + .01
        while self.port.out_waiting:
            if time.monotonic() >= deadline:
                raise OSError('LoRa USB output is backed up; control disabled.')
            time.sleep(.001)
        frame = encode(bytes(buf))
        sent = self.port.write(frame)
        if sent != len(frame):
            raise OSError('Incomplete LoRa USB send; reconnect required.')
        return len(buf)

    def require_active_base(self, stop_event, timeout=2.0):
        import time
        from .lora import Board
        retry_at = 0.0
        deadline = time.monotonic() + timeout
        while not stop_event.is_set() and time.monotonic() < deadline:
            if time.monotonic() >= retry_at:
                self.write(b'TELERC_LORA_GET_V1')
                retry_at = time.monotonic() + .5
            board = Board.parse(self.read_packet())
            if board:
                if board.role != 'BASE':
                    raise RadioConnectionError('This is the ROVER board. Connect the LoRa BASE to the PC for driving.')
                if not board.active:
                    raise RadioConnectionError('LoRa BASE is unconfigured (0 MHz). Configure matching pairing on BASE/ROVER or upload the matching preset.' if not board.khz else 'LoRa BASE radio is inactive. Exit the BOOT/setup menu and restart; if it stays inactive, check the matching SX1262 firmware and radio.')
                return board
            stop_event.wait(.005)
        raise RadioConnectionError('No TeleRC LoRa board reply. Check native USB, firmware and COM port.')

