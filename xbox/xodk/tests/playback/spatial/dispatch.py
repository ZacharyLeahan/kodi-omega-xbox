# SPDX-License-Identifier: GPL-2.0-or-later
"""Prepare four-way decoder selection for the disposable Xbox runner only."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
from recipe import coff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for opt in ('out', 'fastcache', 'spatial', 'cache', 'pair'):
        parser.add_argument('--' + opt, type=Path, required=True)
    args = parser.parse_args()
    tools = Path(os.environ['LLVM_BIN']).resolve(strict=True)
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    if any(out.iterdir()):
        parser.error('Output directory must be empty')

    def run(name, *args):
        return subprocess.check_output([tools / (name + '.exe'), *args], text=True, cwd=out)

    def exports(obj):
        symbols = run('llvm-nm', '-g', '--defined-only', '--format=just-symbols', obj)
        return {s for s in symbols.splitlines() if not s.startswith('.refptr.')}

    objects, hashes = [], []
    cabac = {'_ff_h264_decode_mb_cabac', '_ff_h264_init_cabac_states'}
    mb = {'_ff_h264_hl_decode_mb'}
    for original, name, expected in [
            (args.fastcache, 'basecabac', cabac), (args.spatial, 'testcabac', cabac),
            (args.cache, 'basemb', mb), (args.pair, 'testmb', mb)]:
        path = original.resolve(strict=True)
        if exports(path) != expected:
            raise ValueError('Wrong public ABI for ' + name)
        keys = {k:'_' + name[:4] + k for k in expected}
        labels = out / (name + '.labels')
        labels.write_text(''.join(f'{k} {keys[k]}\n' for k in sorted(keys)), newline='\n')
        renamed = out / (name + '.o')
        run('llvm-objcopy', '--redefine-syms=' + str(labels), path, renamed)
        code = coff(path, '.text')
        if coff(renamed, '.text') != code or exports(renamed) != set(keys.values()):
            raise ValueError('Rename failed or altered code')
        hashes.append((name, len(code), hashlib.sha256(code).hexdigest(),
                       hashlib.sha256(path.read_bytes()).hexdigest()))
        objects.append(renamed)

    assembly = Path(__file__).resolve().with_name('choose.S')
    dispatch = out / 'choose.o'
    run('clang', '--target=i686-pc-windows-gnu', '-march=pentium3',
        '-c', assembly, '-o', dispatch)
    if exports(dispatch) != cabac | mb | {'_p3_mask', '_p3_selected'}:
        raise ValueError('Unexpected dispatch symbols')
    run('clang', '--target=i686-pc-windows-gnu', '-march=pentium3', '-O2',
        '-ffreestanding', '-c', assembly.with_name('dispatch-test.c'), '-o', 'stubs.o')
    run('lld-link', '/machine:x86', '/nodefaultlib', '/entry:entry', '/safeseh:no',
        '/subsystem:console', '/out:selectors.exe', 'choose.o', 'stubs.o')
    subprocess.run([out / 'selectors.exe'], cwd=out, check=True, timeout=30)
    objects.append(dispatch)
    (out / 'choose.asm').write_text(run('llvm-objdump', '-dr', dispatch))
    (out / 'objects.rsp').write_text(''.join(f'"{x.as_posix()}"\n' for x in objects))
    with (out / 'code.csv').open('x', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(('name', 'size', 'text_sha256', 'input_object_sha256'))
        writer.writerows(hashes)
    print('Dispatch complete. Exclude standalone CABAC and macroblock objects.')


if __name__ == '__main__':
    main()
