# Validation 0.1.33
- 372 unittest tests passed (366 inherited + 6 new). Python 3.8 grammar checked.
- Actual 3 scoped Mongoose Workbench fixtures: 62, 84, 60 exchanges; 206/206 yielded matching responses through original J2534 methods and injected Python DLL. 215 recorded partial-timeout read batches across these fixtures, not 215 failed requests. Seven scenario modes tested. No native DLL loaded.
- Four historical network snapshots, 16 displayed module tiles; partial snapshots and missing evidence tested. Linux Tk Application, network and simulator windows instantiated and rendered via Xvfb. Not full interactive GUI acceptance testing.
- Actual original SQL research archive imported (586 parameter rows, 176 freeze-frame rows); optional 0.4.4 datasets tested via explicitly synthetic extension of that archive.
- J2534, Volvo/OBD allowlists, body live path, session code byte-identical to 0.1.32.
- Physical Windows 7, 32-bit ctypes runtime and real vehicle not tested for this release. Replay restricted to scoped HS receive batches; no native DLL/LS wire emulation. Source data derived from private logs; review before public release.
