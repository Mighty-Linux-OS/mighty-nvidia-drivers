# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('nvidia_bridge',ROOT/'app/nvidia/session.py')
bridge=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(bridge)


class NvidiaBridge(unittest.TestCase):
    def test_lost_terminal_output_still_collects_error_and_result(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);folder.chmod(0o700)
            def closed_console(*a,**kw):raise BrokenPipeError('fixture closed terminal')
            previous=signal.getsignal(signal.SIGHUP)
            try:code=bridge.run_session(folder,[sys.executable,'-c','print("fixture partial change");raise SystemExit(7)'],closed_console)
            finally:signal.signal(signal.SIGHUP,previous)
            self.assertEqual(code,7)
            self.assertEqual(json.loads((folder/'result.json').read_text())['code'],7)
            self.assertIn('fixture partial change',(folder/'output.log').read_text())
            self.assertFalse((folder/'result.pending').exists())

    def test_hangup_does_not_abandon_running_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);folder.chmod(0o700)
            program='''import importlib.util,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location('bridge',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.run_session(Path(sys.argv[2]),[sys.executable,'-c','import time;time.sleep(0.4);print("fixture done")'],lambda *a,**kw:None)
'''
            p=subprocess.Popen([sys.executable,'-c',program,str(ROOT/'app/nvidia/session.py'),str(folder)])
            try:
                for _ in range(60):
                    if (folder/'output.log').exists():break
                    time.sleep(0.01)
                self.assertTrue(bridge.bridge_alive(folder))
                p.send_signal(signal.SIGHUP);self.assertEqual(p.wait(timeout=4),0)
                self.assertFalse(bridge.bridge_alive(folder))
                self.assertEqual(json.loads((folder/'result.json').read_text())['code'],0)
                self.assertIn('fixture done',(folder/'output.log').read_text())
            finally:
                if p.poll() is None:p.kill();p.wait()

    def test_wrong_identity_and_unsafe_directory_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);folder.chmod(0o755)
            with self.assertRaises(ValueError):bridge.run_session(folder,['false'])
            (folder/'started.json').write_text(json.dumps({'pid':os.getpid(),'starttime':'impossible'}))
            self.assertFalse(bridge.bridge_alive(folder))

    def test_spanish_gui_messages_keep_machine_parser_locale_stable(self):
        spec=importlib.util.spec_from_file_location('nvidia_language_test',ROOT/'app/nvidia/mighty_nvidia.py')
        app=importlib.util.module_from_spec(spec);sys.modules[spec.name]=app;spec.loader.exec_module(app)
        app.LANGUAGE='es'
        self.assertEqual(app.T('Copy log'),'Copiar registro')
        result=app.parse_detection(app.DEMO_OUTPUT,0)
        self.assertEqual(result.package,'nvidia-driver')
        self.assertEqual(app.T(result.title),'Se detectó GPU NVIDIA')
        self.assertIn('recomienda',app.T(result.message))


if __name__=='__main__':unittest.main()
