"""Run each script's real finalization with a simulated Docker response."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).parent


def run_case(script_name, removal, scenario_failed, paused=False):
    script = SCRIPTS / script_name
    source = ast.parse(script.read_text())
    main = next(item for item in source.body
                if isinstance(item, ast.FunctionDef) and item.name == 'main')
    finalization = next(item for item in main.body
                        if isinstance(item, ast.Try) and item.finalbody)
    # Replace the DB/HTTP workload only. Keep the actual success marker, exception
    # handler, cleanup, JSON write and any code immediately following the try.
    if scenario_failed:
        finalization.body = ast.parse("raise ValueError('scenario failed first')").body
    else:
        # Both the previous and current runners mark success at the end of the body.
        markers = {'scenario_passed', "result['completed']", "results['completed']"}
        finalization.body = [
            item for item in finalization.body if isinstance(item, ast.Assign)
            and ast.unparse(item.targets[0]) in markers
        ]
        assert len(finalization.body) == 1
    tail = main.body[main.body.index(finalization):]
    with tempfile.TemporaryDirectory() as directory:
        harness = f"""
import ast
import json
from pathlib import Path
import runpy
import subprocess
import sys
from threading import Event

source = {str(script)!r}
sys.path.insert(0, str(Path(source).parent))
namespace = runpy.run_path(source)
output = out = Path({directory!r})
result = results = {{'performance_errors': 0}}
name = 'quiz009-fixture'
password = 'fixture-password'
created = True
paused = {paused!r}
api = None
scenario_passed = False
stop_samples = Event()
connections = processes = handles = files = []

def run(command, check=True):
    if command == ['docker', 'unpause', name] and paused:
        raise subprocess.TimeoutExpired(command, 40)
    assert command == ['docker', 'rm', '-f', '-v', name], command
    if {removal!r} == 'timeout':
        raise subprocess.TimeoutExpired(command, 40)
    if {removal!r} == 'oserror':
        raise OSError('fixture-password')
    return subprocess.CompletedProcess(command, {removal!r})

def log(message):
    print(message)

namespace.update(locals())
exec(compile({ast.unparse(ast.Module(body=tail, type_ignores=[]))!r},
             source, 'exec'), namespace)
"""
        completed = subprocess.run(
            [sys.executable, '-B', '-c', harness], capture_output=True,
            text=True, timeout=10,
        )
        file_name = ('009-results.json' if script_name == '009-operational.py'
                     else '009-shutdown-results.json')
        result_path = Path(directory, file_name)
        result = json.loads(result_path.read_text()) if result_path.exists() else None
        return completed, result


class ContainerCleanupTests(unittest.TestCase):
    def cases(self, removal, failed):
        for script in ('009-operational.py', '009-shutdown.py'):
            with self.subTest(script=script, removal=removal, scenario_failed=failed):
                process, result = run_case(script, removal, failed)
                self.assertIsNotNone(result, process.stderr)
                if failed or removal != 0:
                    self.assertNotEqual(process.returncode, 0)
                    self.assertIs(result.get('completed'), False)
                if removal == 0:
                    self.assertTrue(result['container_removed'])
                    self.assertNotIn('cleanup_failure', result)
                else:
                    self.assertFalse(result['container_removed'])
                    self.assertIn('cleanup_failure', result)
                    self.assertIn('docker rm', result['cleanup_failure'])
                    self.assertNotIn('fixture-password', json.dumps(result))
                if failed:
                    self.assertEqual(result['failure'], 'ValueError: scenario failed first')
                    self.assertIn('ValueError: scenario failed first', process.stderr)
                    self.assertNotIn('During handling of the above exception', process.stderr)
                elif removal != 0:
                    self.assertEqual(result['failure'], result['cleanup_failure'])
                else:
                    self.assertEqual(process.returncode, 0, process.stderr)
                    self.assertTrue(result['completed'])
                if removal != 0:
                    self.assertNotIn('COMPLETE', process.stdout)

    def test_removal_success_preserves_success(self):
        self.cases(0, False)

    def test_removal_failure_causes_nonzero_exit(self):
        self.cases(7, False)

    def test_removal_failure_preserves_original_error(self):
        self.cases(7, True)

    def test_removal_timeout_preserves_original_error(self):
        self.cases('timeout', True)

    def test_removal_oserror_is_reported_without_password(self):
        self.cases('oserror', False)

    def test_shutdown_attempts_removal_if_cleanup_unpause_times_out(self):
        process, result = run_case('009-shutdown.py', 7, True, paused=True)
        self.assertIn('Cleanup unpause failed', process.stdout)
        self.assertIn('ValueError: scenario failed first', process.stderr)
        self.assertEqual(result['failure'], 'ValueError: scenario failed first')
        self.assertIs(result.get('completed'), False)
        self.assertFalse(result['container_removed'])
        self.assertIn('exit 7', result['cleanup_failure'])
