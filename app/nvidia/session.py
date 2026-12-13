#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Unprivileged Terminal bridge. Root gets no user paths or package arguments."""
import argparse
import json
import os
from pathlib import Path
import signal
import stat
import subprocess

HELPER = '/usr/local/lib/mighty/nvidia-helper'


def process_identity(pid):
    try:
        data = Path(f'/proc/{pid}/stat').read_text()
        # comm may itself contain spaces or parentheses; fields after the last ).
        fields = data[data.rfind(')')+2:].split()
        return fields[0], fields[19]
    except (OSError,IndexError):return None


def bridge_alive(folder):
    try:
        info=json.loads((Path(folder)/'started.json').read_text())
        current=process_identity(int(info['pid']))
        return current is not None and current[0]!='Z' and current[1]==info['starttime']
    except (OSError,ValueError,KeyError,TypeError):return False


def run_session(folder, argv=None, console=print):
    folder=Path(folder)
    info=folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
        raise ValueError('Invalid private session directory')
    start=process_identity(os.getpid())
    fd=os.open(folder/'started.json',os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as stream:json.dump({'pid':os.getpid(),'starttime':start[1] if start else ''},stream)
    # Closing Terminal must not make the logging bridge abandon a live APT job.
    # It cannot guarantee APT completion if an interactive stdin disappears.
    signal.signal(signal.SIGHUP,signal.SIG_IGN)
    fd=os.open(folder/'output.log',os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    code=1
    with os.fdopen(fd,'w',buffering=1) as log:
        def emit(text):
            log.write(text)
            try:console(text,end='',flush=True)
            except (OSError,BrokenPipeError):pass
        emit('Mighty NVIDIA: answer APT questions here. Keep this terminal open. / Respondé APT aquí; no cierres esta terminal.\n')
        try:
            process=subprocess.Popen(argv or ['/usr/bin/pkexec',HELPER],stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT,text=True,errors='replace',bufsize=1)
            while True:
                try:line=process.stdout.readline()
                except KeyboardInterrupt:
                    emit('Terminal interrupt; waiting for package-process result, no retry. / Interrupción: esperando resultado, sin reintento.\n')
                    continue
                if not line:break
                emit(line)
            while True:
                try:code=process.wait();break
                except KeyboardInterrupt:continue
            process.stdout.close()
        except (OSError,KeyboardInterrupt) as error:
            emit(type(error).__name__+'; preserve this log, some packages may have changed.\n')
            # Do not kill or restart a possibly privileged package operation.
            if 'process' in locals():code=process.wait()
    fd=os.open(folder/'result.pending',os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as result:json.dump({'code':code},result)
    # Publish result only when fully written; never a partially parsed success.
    os.replace(folder/'result.pending',folder/'result.json')
    return code


def main():
    parser=argparse.ArgumentParser();parser.add_argument('session',type=Path);args=parser.parse_args()
    run_session(args.session)
    try:input('\nPress Enter to close / Pulsá Enter para cerrar… ')
    except (EOFError,KeyboardInterrupt,OSError):pass


if __name__=='__main__':main()
