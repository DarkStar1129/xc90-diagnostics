"""Fixed-width ABI of the pinned dgcarr native library, not generic J2534 DLLs."""
import ctypes as C
from enum import IntEnum

U32 = C.c_uint32
P32 = C.POINTER(U32)
PCHAR = C.POINTER(C.c_char)
DATA_CAPACITY = 4128
VERSION_CAPACITY = 80
CAN = 5
CAN_29BIT_ID = 0x100
TX_MSG_TYPE = 1
PASS_FILTER = 1
READ_VBATT = 3

class Status(IntEnum):
    STATUS_NOERROR = 0
    ERR_NOT_SUPPORTED = 1
    ERR_INVALID_CHANNEL_ID = 2
    ERR_INVALID_PROTOCOL_ID = 3
    ERR_NULL_PARAMETER = 4
    ERR_INVALID_IOCTL_VALUE = 5
    ERR_INVALID_FLAGS = 6
    ERR_FAILED = 7
    ERR_DEVICE_NOT_CONNECTED = 8
    ERR_TIMEOUT = 9
    ERR_INVALID_MSG = 10
    ERR_INVALID_TIME_INTERVAL = 11
    ERR_EXCEEDED_LIMIT = 12
    ERR_INVALID_MSG_ID = 13
    ERR_DEVICE_IN_USE = 14
    ERR_INVALID_IOCTL_ID = 15
    ERR_BUFFER_EMPTY = 16
    ERR_BUFFER_FULL = 17
    ERR_BUFFER_OVERFLOW = 18
    ERR_PIN_INVALID = 19
    ERR_CHANNEL_IN_USE = 20
    ERR_MSG_PROTOCOL_ID = 21
    ERR_INVALID_FILTER_ID = 22
    ERR_NO_FLOW_CONTROL = 23
    ERR_NOT_UNIQUE = 24
    ERR_INVALID_BAUDRATE = 25
    ERR_INVALID_DEVICE_ID = 26

class PassThruMsg(C.Structure):
    _fields_ = [(n, U32) for n in ('ProtocolID','RxStatus','TxFlags','Timestamp','DataSize','ExtraDataIndex')] + [('Data', C.c_uint8 * DATA_CAPACITY)]

class SConfig(C.Structure):
    _fields_ = [('Parameter', U32), ('Value', U32)]

class SConfigList(C.Structure):
    _fields_ = [('NumOfParams', U32), ('ConfigPtr', C.POINTER(SConfig))]

class SByteArray(C.Structure):
    _fields_ = [('NumOfBytes', U32), ('BytePtr', C.POINTER(C.c_uint8))]

PMSG = C.POINTER(PassThruMsg)
# Exact upstream signatures. Only the read-oriented subset is exposed by SDK methods.
SIGNATURES = {
    'PassThruOpen': (C.c_void_p, P32),
    'PassThruClose': (U32,),
    'PassThruConnect': (U32, U32, U32, U32, P32),
    'PassThruDisconnect': (U32,),
    'PassThruReadMsgs': (U32, PMSG, P32, U32),
    'PassThruWriteMsgs': (U32, PMSG, P32, U32),
    'PassThruStartPeriodicMsg': (U32, PMSG, P32, U32),
    'PassThruStopPeriodicMsg': (U32, U32),
    'PassThruStartMsgFilter': (U32, U32, PMSG, PMSG, PMSG, P32),
    'PassThruStopMsgFilter': (U32, U32),
    'PassThruSetProgrammingVoltage': (U32, U32, U32),
    'PassThruReadVersion': (U32, PCHAR, PCHAR, PCHAR),
    'PassThruGetLastError': (PCHAR,),
    'PassThruIoctl': (U32, U32, C.c_void_p, C.c_void_p),
}

def layout():
    return {'u32': C.sizeof(U32), 'pointer': C.sizeof(C.c_void_p),
            'message': C.sizeof(PassThruMsg), 'data_offset': PassThruMsg.Data.offset,
            'extra_offset': PassThruMsg.ExtraDataIndex.offset, 'config': C.sizeof(SConfig),
            'config_list': C.sizeof(SConfigList), 'config_ptr_offset': SConfigList.ConfigPtr.offset,
            'byte_array': C.sizeof(SByteArray), 'byte_ptr_offset': SByteArray.BytePtr.offset}

EXPECTED = {'u32':4, 'pointer':8, 'message':4152, 'data_offset':24, 'extra_offset':20,
            'config':8, 'config_list':16, 'config_ptr_offset':8, 'byte_array':16, 'byte_ptr_offset':8}

def validate_layout():
    if layout() != EXPECTED:
        raise RuntimeError(f'Unsupported native ABI: {layout()}')
    return layout()
