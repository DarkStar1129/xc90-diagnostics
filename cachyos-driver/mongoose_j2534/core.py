"""Native Linux Mongoose SDK. No vehicle-request transmission interface in v0.2.0."""
import ctypes as C
from dataclasses import dataclass
from pathlib import Path
import platform
import re
import threading
from . import abi as a

DEFAULT_LIBRARY = '/usr/lib/libmongoose_j2534.so'
# Upstream ReadMsgs copies the frames received before a loss into the caller's buffer, sets the count and
# then returns ERR_INVALID_MSG (malformed frame discarded) or ERR_BUFFER_OVERFLOW (newer frames dropped).
READ_LOSS_STATUSES = (10, 18)

class J2534Error(RuntimeError):
    def __init__(self, operation, status, detail=''):
        self.operation, self.status, self.detail = operation, int(status), detail
        try: self.status_name = a.Status(status).name
        except ValueError: self.status_name = 'UNKNOWN_STATUS'
        self.batch = None  # ReadBatch of frames delivered with a data-loss status, if any
        super().__init__(f'{operation}: {self.status_name} ({status})' + (f': {detail}' if detail else ''))

class ReadLossError(J2534Error):
    """ReadMsgs reported lost or discarded frames (ERR_INVALID_MSG or ERR_BUFFER_OVERFLOW).

    ``batch`` holds the frames the driver delivered before the loss (possibly none). The capture is
    incomplete: frames are missing after the last one in ``batch``."""

class StateError(RuntimeError): pass

class DataError(RuntimeError):
    """Native result failed validation. ``batch`` holds frames validated before the failure, or None."""
    def __init__(self, message, batch=None):
        super().__init__(message)
        self.batch = batch

@dataclass(frozen=True)
class Version:
    firmware: str
    driver: str
    api: str

@dataclass(frozen=True)
class Frame:
    arbitration_id: int
    extended: bool
    data: bytes
    timestamp_us: int
    rx_status: int
    tx_echo: bool

@dataclass(frozen=True)
class ReadBatch:
    """Frames from one ReadMsgs call, with the native result and the SDK's own validation kept apart.

    status: the native ReadMsgs status, never rewritten. 0: as many as requested, or everything queued for
    a zero timeout; 9 (ERR_TIMEOUT): fewer than requested before the timeout; 16 (ERR_BUFFER_EMPTY): none;
    10/18: frames lost or discarded by the driver.
    native_count: the message count the native call reported (None if unknown).
    invalid: ((native index, reason), ...) for messages the SDK rejected; every other message is in frames,
    in native order.
    problems: SDK validation failures and native data-loss conditions, as text.
    """
    frames: tuple[Frame, ...]
    status: int
    native_count: int | None = None
    invalid: tuple[tuple[int, str], ...] = ()
    problems: tuple[str, ...] = ()

    @property
    def data_lost(self):
        """True if any delivered or reported message is missing from frames."""
        return bool(self.invalid) or self.status in READ_LOSS_STATUSES

    @property
    def complete(self):
        """True only when the native call succeeded (0), reported a count, returned at least one message,
        and every message passed validation with no loss and no contract problem. Partial (9), empty (16),
        lossy (10/18) and SDK-rejected reads are never complete."""
        return (self.status == 0 and self.native_count is not None and self.native_count > 0
                and len(self.frames) == self.native_count and not self.invalid and not self.problems)


def selector_bytes(selector):
    if not isinstance(selector, str) or not re.fullmatch(r'(?:tty:/dev/ttyACM[0-9]+|(?:tty:)?serial:[A-Za-z0-9_.-]+)', selector):
        raise ValueError('Select explicitly: tty:/dev/ttyACM<number> or serial:<serial>')
    raw = selector.encode('ascii')
    if len(raw) > 255: raise ValueError('Device selector exceeds upstream limit')
    return raw


def check_read_args(count, timeout_ms):
    if type(count) is not int or not 1 <= count <= 256: raise ValueError('count must be 1..256')
    if type(timeout_ms) is not int or not 0 <= timeout_ms <= 2000: raise ValueError('timeout_ms must be 0..2000')


def decode_frame(msg):
    if msg.ProtocolID != a.CAN or not 4 <= msg.DataSize <= 12:
        raise DataError('Unexpected raw CAN message protocol/size')
    if msg.ExtraDataIndex > msg.DataSize: raise DataError('Invalid extra data index')
    raw = bytes(msg.Data[:msg.DataSize])
    ident = int.from_bytes(raw[:4], 'big')
    ext = bool(msg.RxStatus & a.CAN_29BIT_ID)
    if ident > (0x1fffffff if ext else 0x7ff): raise DataError('CAN identifier exceeds address width')
    return Frame(ident, ext, raw[4:], msg.Timestamp, msg.RxStatus, bool(msg.RxStatus & a.TX_MSG_TYPE))


def read_contract_problem(status, n, requested, timeout_ms):
    """Check a ReadMsgs status against its count, per upstream CanReceiver::read (src/can.cpp)."""
    if status == 16 and n: return 'Buffer-empty status with returned messages'
    if status == 0 and not n: return 'Success status with no messages'
    if status == 0 and timeout_ms and n != requested: return 'Success status with fewer messages than requested'
    if status == 9 and not timeout_ms: return 'Timeout status for a zero-timeout read'
    if status == 9 and not 0 < n < requested: return 'Timeout status with an impossible message count'
    return None


def _text(buf): return bytes(buf).split(b'\0',1)[0].decode('ascii', errors='replace')


class Driver:
    """One open device per instance; one caller at a time. Not a crash-isolation boundary."""
    def __init__(self, library=DEFAULT_LIBRARY):
        if platform.system() != 'Linux' or platform.machine() != 'x86_64':
            raise RuntimeError('This SDK targets x86_64 Linux only')
        a.validate_layout()
        path = Path(library)
        if not path.is_absolute() or not path.is_file():
            raise FileNotFoundError(f'Absolute path to trusted native library required: {path}')
        self.library = str(path.resolve())
        self._lib = C.CDLL(self.library)
        for name, args in a.SIGNATURES.items():
            fn = getattr(self._lib, name)
            fn.argtypes = list(args)
            fn.restype = C.c_int32
        self._lock = threading.RLock()
        self._device = None
        self._channel = None
        self._faulted = False

    def _error(self, name, status, kind=J2534Error):
        buf = C.create_string_buffer(a.VERSION_CAPACITY)
        detail = _text(buf) if self._lib.PassThruGetLastError(buf) == 0 else ''
        return kind(name, status, detail)

    def _call(self, name, *args, allowed=(0,)):
        status = int(getattr(self._lib, name)(*args))
        if status not in allowed: raise self._error(name, status)
        return status

    def _require(self):
        if self._device is None: raise StateError('No open adapter')
        if self._faulted: raise StateError('Adapter state uncertain; close and reopen')
        return self._device

    @property
    def is_open(self): return self._device is not None

    def open(self, selector):
        """Open adapter only; select hardware explicitly. OBD side should be disconnected for first use."""
        raw = selector_bytes(selector)
        with self._lock:
            if self._device is not None: raise StateError('Adapter already open')
            if self._faulted: raise StateError('Previous open or close failed; create a fresh Driver')
            out = a.U32()
            buf = C.create_string_buffer(raw)
            try: self._call('PassThruOpen', C.cast(buf, C.c_void_p), C.byref(out))
            except J2534Error:
                self._faulted = True
                raise
            self._device = out.value
            return self

    def __enter__(self):
        self._require()
        return self

    def __exit__(self, typ, exc, tb):
        try: self.close()
        except Exception as cleanup:
            if exc is None: raise
            exc.add_note(f'Adapter cleanup failed: {cleanup}')
        return False

    def close(self):
        with self._lock:
            if self._device is None: return
            dev, self._device = self._device, None
            # Upstream Close retires any channel, filters and periodic operations.
            self._channel = None
            try: self._call('PassThruClose', dev)
            except J2534Error:
                self._faulted = True
                raise
            self._faulted = False

    def read_version(self):
        with self._lock:
            buffers = [C.create_string_buffer(a.VERSION_CAPACITY) for _ in range(3)]
            self._call('PassThruReadVersion', self._require(), *buffers)
            return Version(*map(_text, buffers))

    def read_battery_mv(self):
        with self._lock:
            result = a.U32()
            self._call('PassThruIoctl', self._require(), a.READ_VBATT, None, C.byref(result))
            return result.value

    def connect_can(self, *, bitrate, extended, acknowledge_bus_risk=False):
        """Experimental raw CAN RX only. Opening CAN can electrically affect a bus; NOT silent mode."""
        if acknowledge_bus_risk is not True: raise ValueError('Explicit acknowledgement of CAN bus risk required')
        if type(bitrate) is not int or bitrate not in (125000,250000,500000): raise ValueError('Select verified bitrate: 125000, 250000 or 500000')
        if type(extended) is not bool: raise ValueError('Explicit standard/extended selection required')
        with self._lock:
            dev = self._require()
            if self._channel is not None: raise StateError('One channel at a time')
            chan = a.U32()
            flags = a.CAN_29BIT_ID if extended else 0
            try:
                self._call('PassThruConnect', dev, a.CAN, flags, bitrate, C.byref(chan))
                self._channel = chan.value
                # Wildcard pass filter, identical layout to upstream bridge.
                mask, pattern, fid = a.PassThruMsg(), a.PassThruMsg(), a.U32()
                for msg in (mask, pattern):
                    msg.ProtocolID, msg.TxFlags, msg.DataSize = a.CAN, flags, 4
                self._call('PassThruStartMsgFilter', self._channel, a.PASS_FILTER, C.byref(mask), C.byref(pattern), None, C.byref(fid))
            except J2534Error:
                self._faulted = True
                raise

    def disconnect_can(self):
        with self._lock:
            self._require()
            if self._channel is None: return
            try: self._call('PassThruDisconnect', self._channel)
            except J2534Error:
                self._faulted = True
                raise
            self._channel = None

    def read_can(self, *, count=32, timeout_ms=100):
        check_read_args(count, timeout_ms)
        with self._lock:
            self._require()
            if self._channel is None: raise StateError('No open CAN channel')
            msgs, actual = (a.PassThruMsg * count)(), a.U32(count)
            try:
                status = self._call('PassThruReadMsgs', self._channel, msgs, C.byref(actual), timeout_ms,
                                    allowed=(0, 9, 16) + READ_LOSS_STATUSES)
                n = actual.value
                # Never index past the buffer we own, whatever the native side reports: decode nothing.
                if n > count: raise DataError(f'Native driver reported {n} messages for a buffer of {count}')
                # Each element is a fixed-size struct in our own array and raw CAN carries no state between
                # messages, so every element is validated on its own: a malformed one does not discard the rest.
                frames, invalid = [], []
                for i in range(n):
                    try: frames.append(decode_frame(msgs[i]))
                    except DataError as exc: invalid.append((i, str(exc)))
                problems = []
                contract = read_contract_problem(status, n, count, timeout_ms)
                if contract: problems.append(contract)
                if invalid: problems.append(f'{len(invalid)} of {n} messages failed validation')
                if status in READ_LOSS_STATUSES:
                    problems.append(f'native {a.Status(status).name}: frames lost or discarded by the driver')
                batch = ReadBatch(tuple(frames), status, n, tuple(invalid), tuple(problems))
                if status in READ_LOSS_STATUSES:
                    # Frames were lost: keep the ones delivered on the exception, and keep the fault policy.
                    error = self._error('PassThruReadMsgs', status, ReadLossError)
                    error.batch = batch
                    raise error
                if problems: raise DataError('; '.join(problems), batch)
                return batch
            except (J2534Error, DataError):
                self._faulted = True
                raise
