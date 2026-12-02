import sys
from pyfatfs.PyFatFS import PyFatFS
img = sys.argv[1]
fs = PyFatFS(filename=img, read_only=True)
for name in ('/astra/ckpt.txt', '/astra/boot.log', '/astra/boot.prev.log'):
    try:
        data = fs.openbin(name).read()
        out = img + '.' + name.split('/')[-1] + '.txt'
        open(out, 'wb').write(data)
        print(name, len(data), 'bytes ->', out)
    except Exception as e:
        print(name, 'ERR', e)
fs.close()
