"""Non-networked source contract for the supervised local Prompt Studio."""
import json
import os
from pathlib import Path
import subprocess
import unittest


ROOT=Path(__file__).resolve().parents[1]


class PromptStudioPolicyTests(unittest.TestCase):
    def test_compose_only_binds_the_reviewed_checkout(self):
        env=dict(os.environ,MTECH_QWEN_PROJECTS_PATH="C:/Tools/Dev/MTech-Qwen-Agent/projects")
        result=subprocess.run(
            ["docker","compose","-f",str(ROOT/"compose.yaml"),"-p","mtech-qwen-agent","config","--format","json"],
            env=env,capture_output=True,text=True,timeout=25)
        self.assertEqual(result.returncode,0,result.stderr[:300])
        canvas=json.loads(result.stdout)["services"]["canvas"]
        mounts=[m for m in canvas["volumes"] if m["type"]=="bind"]
        self.assertEqual(len(mounts),1)
        self.assertEqual(mounts[0]["source"].replace("\\","/").lower(),
                         "c:/tools/dev/mtech-qwen-agent/projects/mterm-cli")
        self.assertEqual(mounts[0]["target"],"/projects/MTerm-CLI")
        self.assertFalse(mounts[0].get("read_only",False))
        self.assertEqual(len([m for m in canvas["volumes"] if m["type"]=="volume"]),1)
        self.assertEqual(canvas["ports"][0]["host_ip"],"127.0.0.1")
        self.assertEqual(canvas["ports"][0]["published"],"18330")
        self.assertIn("ALL",canvas["cap_drop"])
        self.assertIn("no-new-privileges:true",canvas["security_opt"])
        self.assertEqual(canvas["cpus"],2)
        self.assertEqual(canvas["mem_limit"],"4294967296")

    def test_start_script_fails_closed_if_parent_host_bind_appears(self):
        script=(ROOT/"Start-Qwen-Agent.ps1").read_text()
        self.assertIn("$binds.Count -ne 1",script)
        self.assertIn("$binds[0].Destination -ne '/projects/MTerm-CLI'",script)
        self.assertIn("docker compose -f $compose -p mtech-qwen-agent stop canvas",script)
        self.assertIn("$ports[0].HostIp -ne '127.0.0.1'",script)
        self.assertIn('$i -lt 120',script)

    def test_verifier_checks_one_bind_but_allows_image_scratch_volume(self):
        script=(ROOT/"Verify-Qwen-Agent.ps1").read_text()
        self.assertIn("$projectBinds.Count -ne 1",script)
        self.assertIn("$projectBinds[0].Destination -ne '/projects/MTerm-CLI'",script)
        self.assertIn("SUPERVISED_PROMPT_STUDIO_SINGLE_CHECKOUT_PASS",script)
        self.assertNotIn('docker volume rm',script)

    def test_named_shortcuts_and_starter_prompt_present(self):
        shortcuts=(ROOT/"Create-Shortcuts.ps1").read_text()
        for name in ("Satelligence - Prompt Studio",
                     "Satelligence - Stop Prompt Studio",
                     "Satelligence Prompt Studio.url",
                     "Satelligence - Starter Prompt.txt"):
            self.assertIn(name,shortcuts)
        prompt=(ROOT/"prompts/SATELLIGENCE_LOCAL_ITERATION.md").read_text()
        for required in ("/projects/MTerm-CLI","openai/mtech-local",
                         "Yes, I approve, continue","Do not commit or push automatically",
                         "READ-ONLY planning","Final HANDOFF"):
            self.assertIn(required,prompt)

    def test_supervised_workflow_does_not_claim_hardened_gate3(self):
        readme=(ROOT/"README.md").read_text()
        self.assertIn("not the hardened Satelligence",readme)
        self.assertIn("bridge network is **not**",readme)
        self.assertIn("http://127.0.0.1:18330/canvas",readme)


if __name__=="__main__":
    unittest.main()
