"""Selected read-only body request using the user's 2026-10-29 Mongoose API capture.

Not a general log replayer. Only fixed 6C41/1A04/AE1B requests and captured D8 periodic
message are transmitted. No A3 setup, security access or programming commands.
"""
import ctypes as C
import time
from .j2534 import U32, Message, DriverError, CAN_29BIT_ID, raw_message, serialized
from .body import request_frame, cem_status_frames, cem_position_frame, REQUEST_ID

CAN_PS = 0x8004

class Config(C.Structure):
    _fields_ = [('Parameter', U32), ('Value', U32)]

class ConfigList(C.Structure):
    _fields_ = [('NumOfParams', U32), ('ConfigPtr', C.POINTER(Config))]

def message(address, payload=b''):
    m = raw_message(address, payload)
    m.ProtocolID = CAN_PS
    return m

@serialized
def capture(transport, record, stop=None, request="A66C4101", target="40"):
    """Mutates record before every risky step so failures remain exportable."""
    if not ((target == "40" and request in ("A66C4101", "A61A0401")) or (target in ("40","29","47","46","6D") and request == "AE1B")):
        raise ValueError("Only the two fixed CEM reads are permitted.")
    t = transport
    if t.device is None or t.channel is None:
        raise DriverError('Connect standard OBD first.')
    if t.can_bits != 29 or t.baud != 500000:
        raise DriverError('CEM check requires the 29-bit / 500000 OBD profile.')
    d = t._dll
    # Bind lazily: older DLLs can still use all existing Workbench features.
    for name, args in [('PassThruStartPeriodicMsg', [U32, C.POINTER(Message), C.POINTER(U32), U32]),
                       ('PassThruStopPeriodicMsg', [U32, U32])]:
        try:
            fn = getattr(d, name)
        except AttributeError:
            raise DriverError('Driver lacks ' + name)
        fn.argtypes, fn.restype = args, C.c_int32
    record.update(status='starting', frames=[], obd_restored=False, cleanup_errors=[],
                  protocol='CAN_PS / 29-bit / 125000 / pins 3,11',
                  request=request, target=target, raw_status=None)
    def stopped():
        return stop is not None and stop.is_set()
    if stopped():
        record.update(status='stopped', obd_restored=True)
        return record
    problems = t.close()
    if problems:
        record['cleanup_errors'] = problems
        raise DriverError('OBD close failed: ' + '; '.join(problems))
    periodic = None
    primary = None
    try:
        ident = U32()
        record['status'] = 'opening body channel'
        t.check(d.PassThruOpen(None, C.byref(ident)), 'Open CEM adapter')
        t.device = ident.value
        t.check(d.PassThruConnect(t.device, CAN_PS, CAN_29BIT_ID, 125000, C.byref(ident)), 'Open CEM channel')
        t.channel = ident.value
        for values in [[(0x8001, 0x030B)], [(1,125000),(3,0),(23,68)]]:
            arr = (Config * len(values))(*(Config(k,v) for k,v in values))
            config = ConfigList(len(values), arr)
            t.check(d.PassThruIoctl(t.channel, 2, C.byref(config), None), 'Configure CEM channel')
        mask, pattern = message(1), message(1)
        t.check(d.PassThruStartMsgFilter(t.channel, 1, C.byref(mask), C.byref(pattern), None, C.byref(ident)), 'CEM pass filter')
        t.filters.append(ident.value)
        pulse = message(REQUEST_ID, bytes.fromhex('D800000000000000'))
        t.check(d.PassThruStartPeriodicMsg(t.channel, C.byref(pulse), C.byref(ident), 4000), 'Start captured CEM periodic message')
        periodic = ident.value
        # VIDA allowed ~0.5 seconds between setup and its first request.
        if stop is not None:
            stop.wait(0.52)
        else:
            time.sleep(0.52)
        if stopped():
            record['status'] = 'stopped'
        else:
            t.check(d.PassThruIoctl(t.channel, 8, None, None), 'Clear CEM receive queue')
            outgoing = message(REQUEST_ID, request_frame(target,request))
            count = U32(1)
            t.check(d.PassThruWriteMsgs(t.channel, C.byref(outgoing), C.byref(count), 1000), 'Read CEM status')
            if count.value != 1:
                raise DriverError('Incomplete CEM request write.')
            record['status'] = 'timeout; status unknown'
            frames = []
            deadline = t.clock() + 3.0
            for _ in range(256):
                if stopped():
                    record['status'] = 'stopped'
                    break
                if t.clock() >= deadline:
                    break
                buf, count = (Message * 16)(), U32(16)
                rc = d.PassThruReadMsgs(t.channel, buf, C.byref(count), 60)
                if rc not in (0,9,16):
                    t.check(rc, 'Read CEM reply')
                if count.value > 16:
                    raise DriverError('Invalid CEM message count.')
                if rc == 16:
                    time.sleep(0.005)
                    continue
                for m in buf[:count.value]:
                    size = min(int(m.DataSize), 4128)
                    raw = bytes(m.Data[:size])
                    record['frames'].append(dict(protocol=int(m.ProtocolID), rx_status=int(m.RxStatus),
                        data_size=int(m.DataSize), extra_data_index=int(m.ExtraDataIndex),
                        timestamp_us=int(m.Timestamp), data=raw[:64].hex(' ')))
                    if request == 'AE1B':
                        # Preserve complete raw metadata for offline interpretation; no
                        # guessed source address, multiframe length or DTC decoding.
                        continue
                    if (m.ProtocolID != CAN_PS or m.RxStatus != CAN_29BIT_ID or
                        m.DataSize != 12 or m.ExtraDataIndex not in (0,12) or
                        raw[:4] != bytes.fromhex('00800003')):
                        continue
                    payload = raw[4:]
                    if request == 'A61A0401':
                        try:
                            result = cem_position_frame(0x00800003, payload)
                        except ValueError:
                            continue
                        record.update(status='raw reply received', raw_status=result.hex().upper())
                        continue
                    if payload[:5] == bytes.fromhex('8F40E66C41'):
                        frames = [(0x00800003,payload)]
                    elif frames and payload[0] == 0x49:
                        frames.append((0x00800003,payload))
                        try:
                            result = cem_status_frames(frames)
                        except ValueError:
                            frames = []
                        else:
                            record.update(status='raw reply received', raw_status=result.hex().upper())
                if record['raw_status'] is not None:
                    break
                if len(record['frames']) >= 256:
                    record['status'] = 'frame limit; status unknown'
                    break
            if request == 'AE1B' and record['status'] == 'timeout; status unknown':
                record['status'] = 'capture complete; fault status unknown'
    except Exception as exc:
        primary = exc
        record.update(status='transport error; unknown', error=str(exc))
    finally:
        problems = []
        if periodic is not None:
            rc = d.PassThruStopPeriodicMsg(t.channel, periodic)
            if rc:
                problems.append('Stop periodic: 0x%02X' % rc)
        problems.extend(t.close())
        record['cleanup_errors'] = problems
        if not problems:
            try:
                t.open()
                record['obd_restored'] = True
            except Exception as exc:
                record['restore_error'] = str(exc)
                if primary is None:
                    primary = exc
        elif primary is None:
            primary = DriverError('CEM cleanup failed: ' + '; '.join(problems))
    if primary is not None:
        raise primary
    return record
