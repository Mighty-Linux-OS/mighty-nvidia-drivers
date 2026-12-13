#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed Polkit action for Debian's detected NVIDIA recommendation.

No user-supplied package, command, log path or environment is accepted.
Interactive APT/debconf/MOK run with the caller's terminal as stdin.
"""
import fcntl
import importlib.util
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import stat

HERE = Path(__file__).resolve().parent


def command(argv, check=True, capture=True):
    result = subprocess.run(argv, text=True, errors='replace',
                            stdout=subprocess.PIPE if capture else None,
                            stderr=subprocess.STDOUT if capture else None,
                            check=False, env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin',
                            'LC_ALL': 'C', 'LANG': 'C', 'TERM': os.environ.get('TERM', 'xterm'),
                            'HOME': '/root', 'DEBIAN_FRONTEND': 'readline'})
    if capture and result.stdout:
        print(result.stdout, end='', flush=True)
    if check and result.returncode:
        raise RuntimeError(f'{argv[0]} failed (exit {result.returncode}). Read the output above.')
    return result


def debian_candidate(package):
    # Use Debian's existing APT bindings rather than parse policy text ourselves.
    import apt
    cache = apt.Cache()
    candidate = cache[package].candidate if package in cache else None
    if not candidate or not any(o.trusted and o.origin == 'Debian' and
                               o.codename in ('trixie', 'trixie-security', 'trixie-updates')
                               for o in candidate.origins):
        raise RuntimeError('No trusted Debian Trixie candidate for ' + package)


def get_detection():
    spec = importlib.util.spec_from_file_location('mighty_nvidia_detector', HERE / 'mighty_nvidia.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.detect()


def install(run=command, candidate=debian_candidate, detection=get_detection,
            kernel=None, efi=None, certificate=Path('/var/lib/dkms/mok.pub'),
            ask=input, release_file=Path('/etc/os-release')):
    if os.geteuid() != 0:
        raise PermissionError('Administrator authentication is required.')
    release = dict(line.split('=', 1) for line in release_file.read_text().splitlines()
                   if '=' in line and not line.startswith('#'))
    if release.get('ID', '').strip('"') != 'debian' or release.get('VERSION_CODENAME', '').strip('"') != 'trixie':
        raise RuntimeError('This helper supports Mighty (Debian 13 Trixie with GNOME) only.')
    result = detection()
    if result.state != 'recommended' or result.package not in {
            'nvidia-driver', 'nvidia-tesla-535-driver', 'nvidia-open-driver'}:
        raise RuntimeError('No single supported Debian recommendation. Detect again; nothing was installed.')
    kernel = kernel or platform.release()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.+_-]*', kernel):
        raise RuntimeError('Unexpected kernel release.')
    efi = Path('/sys/firmware/efi').exists() if efi is None else efi
    secure_boot = False
    if efi:
        state = run(['/usr/bin/mokutil', '--sb-state'])
        if 'SecureBoot enabled' in state.stdout:
            secure_boot = True
        elif 'SecureBoot disabled' not in state.stdout:
            raise RuntimeError('Secure Boot state is unknown. No driver installation was started.')
    audit = run(['/usr/bin/dpkg', '--audit'])
    if audit.stdout.strip():
        raise RuntimeError('APT/dpkg needs attention before installing a graphics driver.')
    print('Debian recommends:', result.package, '\nRunning kernel:', kernel, flush=True)
    run(['/usr/bin/apt-get', 'update'])
    headers = 'linux-headers-' + kernel
    for package in (result.package, headers):
        candidate(package)
    packages = [headers, result.package]
    base = ['/usr/bin/apt-get', '-o', 'Dpkg::Use-Pty=0', '-o',
            'APT::Get::Assume-Yes=false', '--no-remove', 'install', *packages]
    simulation = run([*base[:1], '--simulate', *base[1:]])
    if any(line.startswith('Remv ') for line in simulation.stdout.splitlines()):
        raise RuntimeError('This transaction would remove packages; manual review is required.')
    print('Review the APT plan and answer its confirmation in this terminal.\n'
          'Do not close the terminal during package configuration or DKMS compilation.', flush=True)
    run(base, capture=False)  # No -y, no automatic EULA acceptance, normal debconf stdin.
    status = run(['/usr/bin/dpkg-query', '-W', '-f=${db:Status-Status}', result.package])
    if status.stdout.strip() != 'installed':
        raise RuntimeError('The driver package did not finish configuring.')
    dkms = run(['/usr/sbin/dkms', 'status', '-k', kernel])
    if not any(re.match(r'^nvidia[^/]*/[^,]+,\s*' + re.escape(kernel) +
                            r',\s*[^:]+:\s*installed$', line.strip(), re.IGNORECASE)
               for line in dkms.stdout.splitlines()):
        raise RuntimeError('No installed NVIDIA DKMS module for the running kernel. Do not assume the driver is ready.')
    if secure_boot:
        if not certificate.is_file():
            print('PACKAGES INSTALLED; Secure Boot key verification is pending. '
                  'The expected DKMS public certificate is missing. Keep Secure Boot enabled.', flush=True)
            return 21
        test = run(['/usr/bin/mokutil', '--test-key', str(certificate)], check=False)
        if test.returncode:
            print('Secure Boot needs the DKMS public key enrolled. Create a one-time password; '
                  'after reboot choose Enroll MOK in the firmware screen and use that password. '
                  'This is not your login password. Keep Secure Boot enabled.', flush=True)
            if ask('Schedule enrollment now? [y/N / s/N]: ').strip().lower() not in ('y', 'yes', 's', 'si', 'sí'):
                print('PACKAGES INSTALLED; key enrollment still required. Driver readiness not verified.', flush=True)
                return 21
            run(['/usr/bin/mokutil', '--import', str(certificate)], capture=False)
            print('KEY ENROLLMENT SCHEDULED. Reboot and complete Enroll MOK. '
                  'The driver is not verified active until after that reboot.', flush=True)
            return 20
    print('PACKAGES AND DKMS INSTALLED. Restart when convenient, then verify the driver. '
          'No restart was requested automatically.', flush=True)
    return 0


def main():
    if len(sys.argv) != 1 or os.geteuid() != 0:
        print('This fixed helper requires administrator authentication and accepts no arguments.', file=sys.stderr)
        return 1
    # A second transaction never removes or works around APT lock files.
    fd = os.open('/run/lock/mighty-nvidia-install.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    info = os.fstat(fd)
    if info.st_uid != 0 or not stat.S_ISREG(info.st_mode):
        os.close(fd)
        raise PermissionError('Unsafe installation lock file')
    with os.fdopen(fd, 'r+') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Another NVIDIA installation is already running.', file=sys.stderr)
            return 1
        try:
            return install()
        except (OSError, RuntimeError, PermissionError, EOFError, KeyboardInterrupt) as error:
            print('\nINSTALLATION NOT COMPLETED:', error, file=sys.stderr, flush=True)
            print('Some packages may already have changed. Preserve this output; do not force-remove APT locks.', file=sys.stderr)
            return 1


if __name__ == '__main__':
    raise SystemExit(main())
