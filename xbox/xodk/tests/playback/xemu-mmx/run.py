"""Build and replay an isolated xemu Linux H.264 weighted-prediction probe."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import time

HERE = Path(__file__).resolve().parent
KERNEL = '918efcf47ce0763d40842855cb617ba3842901933fd313c0428de4f1e5f0f33b'
XBE = '3f15e0e6c9434d1ea406ce19a6e7ad98975b2d19f1673a21fe65630384db8a8c'


def check(snapshot):
    data = snapshot.read_bytes()
    marker = struct.pack('<III', 0x58424f58, 0x4d4d5832, 0x46323634)
    if data.count(marker) != 1:
        raise ValueError('Missing or ambiguous result marker. Check logs and boot wait.')
    pos = data.index(marker)
    keys = 'pid cases pixels mismatches guard_errors checksum deliberate_error_count done'
    result = dict(zip(keys.split(), struct.unpack_from('<8I', data, pos + 12)))
    for name, slot in [('os', 0), ('kernel', 2), ('arch', 4)]:
        start = pos + 44 + slot * 65
        result[name] = data[start:start+65].split(b'\0')[0].decode()
    print(json.dumps(result, indent=2))
    if result != json.loads((HERE / 'verified.json').read_text()):
        raise ValueError('Result differs from the verified guest record')


def entry(name, data, mode=0):
    """One uncompressed newc initramfs member, padded on four-byte boundaries."""
    name = name.encode() + b'\0'
    fields = (1, mode, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(name), 0)
    header = b'070701' + b''.join(b'%08x' % i for i in fields) + name
    return header + bytes(-len(header) % 4) + data + bytes(-len(data) % 4)


def build(out):
    subprocess.run(['clang', '-target', 'i386-linux-gnu', '-ffreestanding',
                    '-fno-stack-protector', '-fno-pic', '-march=pentium3', '-mno-sse2',
                    '-O2', '-fno-vectorize', '-fno-slp-vectorize', '-I',
                    HERE.parents[2] / 'player/codecs', '-c', HERE / 'probe.c',
                    '-o', out / 'probe.o'], check=True)
    subprocess.run([shutil.which('ld.lld') or 'ld.lld.exe', '-m', 'elf_i386', '-static', '-e', '_start',
                    out / 'probe.o', '-o', out / 'init'], check=True)


def disc(out, inputs):
    import pycdlib
    kernel = (inputs / 'vmlinuz').read_bytes()
    xbe = bytearray((inputs / 'xromwell.xbe').read_bytes())
    if hashlib.sha256(kernel).hexdigest() != KERNEL or hashlib.sha256(xbe).hexdigest() != XBE:
        raise ValueError('Unexpected kernel or Xromwell release. See README.')
    # Xromwell 86f5473 BootResetAction.c writes the reversed MAC bytewise.
    # xemu 0.8.140 needs aligned MMIO. Write four bytes then two zero-extended.
    xbe[0x36c2:0x36e4] = bytes.fromhex(
        'c7c5808ba403 8b4542 0fc8 a3a800f0fe 0fb74540 86c4 a3ac00f0fe'
    ).ljust(34, b'\x90')
    struct.pack_into('<I', xbe, 52366, 0x369e99)  # one second menu timeout
    ram = entry('init', (out / 'init').read_bytes(), 0o100755)
    ram += entry('TRAILER!!!', b'') + bytes(512)
    cfg = (b'kernel /vmlinuz\ninitrd /ramdisk\nappend earlyprintk=serial,ttyS0,115200,keep '
           b'console=ttyS0,115200 nokaslr noapic nolapic acpi=off pci=off nosmp nohz=off '
           b'clocksource=tsc panic=0 loglevel=8 rdinit=/init\n')
    iso = pycdlib.PyCdlib()
    iso.new(interchange_level=3)
    for name, data in [('AAAA.BIN', bytes(128*2048)), ('LINUXBOO.CFG', cfg),
                       ('RAMDISK', ram), ('VMLINUZ', kernel)]:
        iso.add_fp(io.BytesIO(data), len(data), iso_path='/'+name+';1')
    stream = io.BytesIO()
    iso.write_fp(stream)
    iso.close()
    image = bytearray(stream.getvalue())
    # Overlay the Xbox volume descriptor and directory in the ISO padding file.
    if any(image[32*2048:34*2048]):
        raise ValueError('Unexpected ISO layout')
    image += bytes(-len(image) % 2048)
    start = len(image) // 2048
    image += xbe
    image += bytes(-len(image) % 65536)
    magic = b'MICROSOFT*XBOX*MEDIA'
    image[65536:65568] = magic + struct.pack('<III', 33, 2048, 0)
    image[67584-20:67584] = magic
    struct.pack_into('<HHIIBB11s', image, 67584, 0, 0, start, len(xbe), 32, 11, b'default.xbe')
    (out / 'boot.iso').write_bytes(image)


def boot(out, inputs, port, wait):
    for file in ('eeprom.bin', 'disk.qcow2'):
        shutil.copyfile(inputs / file, out / file)
    config = '[general]\nshow_welcome = false\nskip_boot_anim = true\n'
    config += '[net]\nenable = false\n[sys]\nmem_limit = "128"\n[sys.files]\n'
    for field, path in [('flashrom', inputs / 'bios.bin'), ('eeprom', out / 'eeprom.bin'),
                        ('hdd', out / 'disk.qcow2'), ('dvd', out / 'boot.iso')]:
        config += f'{field}_path = {json.dumps(path.as_posix(), ensure_ascii=False)}\n'
    (out / 'test.toml').write_text(config, encoding='utf-8')
    args = ['xemu', '-config_path', str(out / 'test.toml'), '-qmp',
            f'tcp:127.0.0.1:{port},server=on,wait=off', '-serial', 'file:serial.txt']
    with socket.socket() as test:
        test.bind(('127.0.0.1', port))
    with (out / 'xemu.log').open('wb') as log:
        startup = None
        if hasattr(subprocess, 'STARTUPINFO'):
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        proc = subprocess.Popen(args, cwd=out, startupinfo=startup, stderr=log, stdout=log)
        try:
            time.sleep(wait)
            if proc.poll() is not None:
                raise RuntimeError('xemu exited early. See xemu.log')
            with socket.create_connection(('127.0.0.1', port), 15) as sock, sock.makefile('rb') as f:
                if 'QMP' not in json.loads(f.readline()):
                    raise RuntimeError('Expected QMP greeting')
                for cmd, params in [('qmp_capabilities', {}),
                                    ('pmemsave', dict(val=0, size=64 << 20,
                                                      filename=(out / 'mem.bin').as_posix()))]:
                    sock.sendall(json.dumps(dict(execute=cmd, arguments=params)).encode()+b'\n')
                    while True:
                        reply = json.loads(f.readline())
                        if 'error' in reply:
                            raise RuntimeError(reply)
                        if 'return' in reply:
                            break
                sock.sendall(b'{"execute":"quit"}\n')
        finally:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=10)
    check(out / 'mem.bin')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path, help='New private directory outside the repository')
    parser.add_argument('--inputs', type=Path, help='Private boot inputs. Omit for compile only.')
    parser.add_argument('--port', type=int, default=48937)
    parser.add_argument('--wait', type=int, default=45)
    args = parser.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(HERE.parents[4]):
        parser.error('Keep private artifacts outside the repository')
    out.mkdir(mode=0o700, parents=True)
    build(out)
    if args.inputs:
        inputs = args.inputs.resolve()
        disc(out, inputs)
        boot(out, inputs, args.port, args.wait)
