import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


class LadderTest(unittest.TestCase):
    def test_nightly_precheck(self):
        with tempfile.TemporaryDirectory(dir="/var/tmp") as tmp:
            root = Path(tmp)
            # Only preflight tools are on PATH; an invalid lock stops admitted runs before builds.
            for tool in ('dirname', 'date', 'mkdir', 'realpath', 'findmnt'):
                (root / tool).symlink_to(shutil.which(tool))
            (root / 'python3').symlink_to(sys.executable)
            lock = root / 'invalid.json'
            lock.write_text('{"images": {}}')
            df = root / 'df'
            df.write_text('#!/bin/sh\n[ "$*" = "-Pk $LADDER_FS" ] && echo "header\nx x x $DISK"\n')
            df.chmod(0o700)
            awk = root / 'awk'
            awk.write_text(f'''#!/bin/sh
if [ "$2" = /proc/meminfo ]; then echo "$MEM"; else exec {shutil.which('awk')} "$@"; fi
''')
            awk.chmod(0o700)
            minimum = 12 * 1024 * 1024
            for nightly, mem, disk, expected in [(1, 1216, minimum - 1, 3), (1, 1216, minimum, 2),
                                                 (1, 1216, minimum + 1, 2), (1, 1215, minimum, 3),
                                                 (0, 0, 0, 2)]:
                with self.subTest(nightly=nightly, mem=mem, disk=disk):
                    env = dict(PATH=tmp, RUN_ROOT=tmp, LADDER_FS=root / 'ledger', LOCK=lock, NIGHTLY_LOCK=lock,
                               NIGHTLY=str(nightly), MEM=str(mem), DISK=str(disk))
                    result = subprocess.run(['/bin/bash', Path(__file__).with_name('ladder.sh')], env=env,
                                            capture_output=True, text=True, timeout=5)
                    self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                    if expected == 3:
                        self.assertIn('>=1216 MiB MemAvailable and >=12 GiB ledger free', result.stdout)
                    else:
                        self.assertIn('images.keeper is not a real', result.stderr)
                    self.assertEqual('nightly precheck:' in result.stdout, bool(nightly))

    def test_failure_artifact_includes_lock_inputs(self):
        workflow = Path(__file__).resolve().parents[3] / '.github/workflows/large-request-ladder.yml'
        job = yaml.safe_load(workflow.read_text())['jobs']['ladder']
        upload, = [step for step in job['steps'] if step.get('uses', '').startswith('actions/upload-artifact@')
                   and step.get('if') == 'always()']
        paths = upload['with']['path'].splitlines()
        for name in ('manifest.json', 'summary.json', 'results.jsonl', 'restarts.json'):
            self.assertIn(f"{job['env']['RUN_ROOT']}/*/{name}", paths)
