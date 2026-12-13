# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('nvidia_backend',ROOT/'app/nvidia/backend.py')
backend=importlib.util.module_from_spec(spec);spec.loader.exec_module(backend)


class NvidiaBackend(unittest.TestCase):
    def scenario(self, *, secure=False, enrolled=True, recommend='nvidia-driver',
                 removal=False, dkms=True, audit='', candidate_error=False, ask='n', apt_error=False):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        root=Path(folder.name);release=root/'os-release'
        release.write_text('ID=debian\nVERSION_CODENAME=trixie\n')
        cert=root/'mok.pub';cert.write_text('test public certificate')
        calls=[];candidates=[]
        def candidate(package):
            candidates.append(package)
            if candidate_error:raise RuntimeError('Untrusted candidate')
        def run(argv,check=True,capture=True):
            calls.append((argv,capture))
            output='';code=0
            if '--sb-state' in argv:output='SecureBoot enabled' if secure else 'SecureBoot disabled'
            elif '--audit' in argv:output=audit
            elif '--simulate' in argv:output='Remv gnome-shell [48]' if removal else 'Inst nvidia-driver (550 Debian:13)'
            elif argv[0].endswith('apt-get') and 'install' in argv and apt_error:raise RuntimeError('APT cancelled')
            elif argv[0].endswith('dpkg-query'):output='installed'
            elif argv[0].endswith('dkms'):output='nvidia-current/550, 6.12.1-amd64, x86_64: installed' if dkms else ''
            elif '--test-key' in argv:code=0 if enrolled else 1
            return SimpleNamespace(stdout=output,returncode=code)
        args=dict(run=run,candidate=candidate,detection=lambda:SimpleNamespace(state='recommended' if recommend else 'no-gpu',package=recommend),kernel='6.12.1-amd64',efi=secure,certificate=cert,ask=lambda _:ask,release_file=release)
        return calls,candidates,args

    def execute(self,**kwargs):
        with patch.object(backend.os,'geteuid',return_value=0):return backend.install(**kwargs)

    def test_normal_install_verifies_package_and_dkms_no_auto_yes_or_reboot(self):
        calls,candidates,args=self.scenario()
        self.assertEqual(self.execute(**args),0)
        self.assertEqual(candidates,['nvidia-driver','linux-headers-6.12.1-amd64'])
        commands=[a for a,_ in calls]
        self.assertFalse(any('-y' in a or '--allow-unauthenticated' in a or 'reboot' in a for a in commands))
        self.assertTrue(any('--no-remove' in a and 'install' in a and not capture for a,capture in calls))

    def test_authentication_required_before_any_command(self):
        calls,_,args=self.scenario()
        with patch.object(backend.os,'geteuid',return_value=1000),self.assertRaises(PermissionError):backend.install(**args)
        self.assertFalse(calls)

    def test_missing_or_untrusted_recommendation_never_installs(self):
        for recommendation in ('','nvidia-driver;shutdown now'):
            calls,_,args=self.scenario(recommend=recommendation)
            with self.assertRaises(RuntimeError):self.execute(**args)
            self.assertFalse(calls)
        calls,_,args=self.scenario(candidate_error=True)
        with self.assertRaises(RuntimeError):self.execute(**args)
        self.assertFalse(any('install' in a for a,_ in calls))

    def test_broken_dpkg_or_removal_plan_aborts(self):
        for changes in ({'audit':'Unconfigured package'}, {'removal':True}):
            calls,_,args=self.scenario(**changes)
            with self.assertRaises(RuntimeError):self.execute(**args)
            self.assertFalse(any('install' in a and '--simulate' not in a for a,_ in calls))

    def test_apt_cancellation_and_dkms_failure_do_not_report_success(self):
        for changes in ({'apt_error':True},{'dkms':False}):
            _,_,args=self.scenario(**changes)
            with self.assertRaises(RuntimeError):self.execute(**args)

    def test_secure_boot_already_enrolled_needs_no_import(self):
        calls,_,args=self.scenario(secure=True)
        self.assertEqual(self.execute(**args),0)
        self.assertFalse(any('--import' in a for a,_ in calls))

    def test_secure_boot_scheduling_and_deferral_are_distinct(self):
        for answer,expected in [('y',20),('n',21)]:
            calls,_,args=self.scenario(secure=True,enrolled=False,ask=answer)
            self.assertEqual(self.execute(**args),expected)
            self.assertEqual(any('--import' in a for a,_ in calls),answer=='y')
            self.assertFalse(any('--disable-validation' in a for a,_ in calls))

    def test_non_debian_and_kernel_injection_are_rejected(self):
        calls,_,args=self.scenario();args['release_file'].write_text('ID=ubuntu\nVERSION_CODENAME=noble\n')
        with self.assertRaises(RuntimeError):self.execute(**args)
        self.assertFalse(calls)
        calls,_,args=self.scenario();args['kernel']='6.12;touch /tmp/unsafe'
        with self.assertRaises(RuntimeError):self.execute(**args)
        self.assertFalse(calls)


if __name__=='__main__':unittest.main()
