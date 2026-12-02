import sys, time
sys.path.insert(0, '/path/to/a7r3-toolkit/fastboot/host')
import bootstrap as bs
import backup_compare as bc
import sys
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/nflasha11.bin"
SIZE = 524288000
import os
dev = bs.Device(bs.wait_for_device(20))
val, _ = dev.require('getvar:partition-size:nflasha15')
print('partition-size:nflasha15 =', val.decode().strip())
if int(val.decode().strip(), 16) != 0x12C00000:
    sys.exit('stage2 check failed; not reading')
t = time.time()
data = bc.fetch(dev, 'nflasha11', SIZE)
open(OUT, 'wb').write(data)
print('fetched', len(data), 'bytes in', round(time.time() - t, 1), 's ->', OUT)
