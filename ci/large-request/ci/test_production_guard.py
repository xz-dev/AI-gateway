import subprocess
import tempfile
import unittest
from pathlib import Path

from production_guard import violations


class ProductionGuardTest(unittest.TestCase):
    def test_tracked_production_inputs(self):
        self.assertEqual(violations(Path(__file__).resolve().parents[3]), [])

    def test_only_tracked_deployment_inputs_are_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            forbidden = {
                "compose.yaml": "- CAPACITY_MEMINFO=/synthetic",
                "ops/ansible/roles/setup/tasks/main.yml": "url: /api/v1/admin/compliance/accept",
                "ops/ansible/inventories/example/group_vars/gateway.yml": "meminfo_low_kb: 1",
                ".env.example": "MEMINFO_MODE=fixed",
                "services/routing/aisix/config.example.yaml": "Deployment and Operation Compliance Commitment",
                "private-config/templates/env.j2": "CPA_MEM=1m",
            }
            allowed = {
                "ci/large-request/ci/compose.yaml": "CAPACITY_MEMINFO: /synthetic",
                "ci/large-request/s2a_setup.py": "/api/v1/admin/compliance/accept",
                "ops/ansible/roles/ai_ops/tasks/capacity.yml": "grep MemAvailable /proc/meminfo",
                "compose.prod.yml": "mem_limit: 384m",
            }
            for name, text in (forbidden | allowed).items():
                path = repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            subprocess.run(["git", "add", "-N", "."], cwd=repo, check=True)
            (repo / "ops/ansible/untracked.yml").write_text("CAPACITY_MEMINFO: /synthetic")
            self.assertCountEqual(violations(repo), forbidden)
            for name in forbidden:
                (repo / name).write_text("# clean")
            self.assertEqual(violations(repo), [])
