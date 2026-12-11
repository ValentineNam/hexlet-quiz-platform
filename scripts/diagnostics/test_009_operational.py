"""Regression tests for the diagnostic runner; no application, DB or third-party packages."""
import ast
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
from unittest.mock import Mock


RUNNER = Path(__file__).with_name('009-operational.py')
spec = importlib.util.spec_from_file_location('operational009', RUNNER)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def main_statements():
    main = next(n for n in ast.parse(RUNNER.read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name == 'main')
    return next(n for n in main.body if isinstance(n, ast.Try)).body


def execute_browser_gate(directory, exit_code, result):
    # Exercise the actual main wiring, not a copy of the proposed gate.
    Path(directory, '009-browser.mjs').write_text(f'process.exit({exit_code});\n')
    statements = main_statements()
    begin = next(i for i, n in enumerate(statements)
                 if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == 'browser')
    end = next(i for i in range(begin, len(statements))
               if isinstance(statements[i], ast.Expr)
               and ast.unparse(statements[i].value).startswith('web.terminate('))
    context = dict(vars(runner), __file__=str(Path(directory, '009-operational.py')),
                   webport=1, apiport=1, name='quiz009-fixture', output=Path(directory),
                   args=type('Args', (), {'date': 'test'})(), webenv=os.environ.copy(),
                   result=result, log=Mock())
    exec(compile(ast.Module(body=statements[begin:end], type_ignores=[]),
                 '<actual browser orchestration>', 'exec'), context)


def execute_completion(result):
    statements = main_statements()
    begin = next(i for i, n in enumerate(statements)
                 if isinstance(n, ast.Assign)
                 and ast.unparse(n.targets[0]) == "result['performance_errors']")
    context = dict(vars(runner), result=result, log=Mock())
    exec(compile(ast.Module(body=statements[begin:], type_ignores=[]),
                 '<actual completion orchestration>', 'exec'), context)
    return context.get('scenario_passed', False)


class ResultTests(unittest.TestCase):
    def test_browser_failure_stops_main_gate(self):
        for code in (1, 42):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as directory:
                result = {}
                with self.assertRaises(RuntimeError):
                    execute_browser_gate(directory, code, result)
                self.assertEqual(result['browser_exit'], code)
                self.assertIsNot(result.get('completed'), True)

    def test_browser_success_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            result = {}
            execute_browser_gate(directory, 0, result)
            self.assertEqual(result['browser_exit'], 0)

    def test_benchmark_errors_stop_completion(self):
        for errors in (1, 5):
            with self.subTest(errors=errors):
                result = {'browser_exit': 0, 'performance': [{'errors': errors}]}
                with self.assertRaises(RuntimeError):
                    execute_completion(result)
                self.assertEqual(result['performance_errors'], errors)
                self.assertIsNot(result.get('completed'), True)

    def test_completion_rechecks_browser_result(self):
        for code in (None, 42):
            with self.subTest(code=code):
                result = {'browser_exit': code, 'performance': [{'errors': 0}]}
                with self.assertRaises(RuntimeError):
                    execute_completion(result)
                self.assertIsNot(result.get('completed'), True)

    def test_successful_completion_is_preserved(self):
        result = {'browser_exit': 0, 'performance': [{'errors': 0}, {'errors': 0}]}
        self.assertTrue(execute_completion(result))
        self.assertEqual(result['performance_errors'], 0)
        self.assertNotIn('completed', result)


@unittest.skipUnless(os.name == 'posix', 'Diagnostic process groups target macOS/Linux')
class ProcessTests(unittest.TestCase):
    def exercise(self, mode):
        with tempfile.TemporaryDirectory(prefix='quiz009-process-test-') as directory:
            directory = Path(directory)
            record = directory / 'record.json'
            ready = directory / 'child-ready'
            child_code = (
                'import signal,time,pathlib;'
                'signal.signal(signal.SIGTERM,signal.SIG_IGN);'
                f'pathlib.Path({str(ready)!r}).touch();time.sleep(30)'
            )
            parent = directory / 'driver.py'
            parent.write_text(
                'import subprocess,sys,time,json,os,signal\n'
                f'p=subprocess.Popen([sys.executable,"-c",{child_code!r}],'
                'stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\n'
                f'while not __import__("pathlib").Path({str(ready)!r}).exists(): time.sleep(.01)\n'
                f'open({str(record)!r},"w").write(json.dumps({{"pid":p.pid,"profile":os.environ.get("QUIZ_DIAGNOSTIC_CHROME_PROFILE")}}))\n'
                + ('signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(30)\n'
                   if mode == 'timeout' else f'sys.exit({mode})\n')
            )
            pid = None
            try:
                command = [sys.executable, str(parent)]
                if hasattr(runner, 'run_browser'):
                    run = lambda: runner.run_browser(command, env=os.environ.copy(),
                                                     timeout=1, terminate_grace=.1)
                else:
                    # Before implementation: original subprocess.run behaviour.
                    run = lambda: subprocess.run(command, env=os.environ.copy(),
                                                  capture_output=True, text=True, timeout=1)
                began = time.monotonic()
                if mode == 'timeout':
                    with self.assertRaises(subprocess.TimeoutExpired):
                        run()
                else:
                    completed = run()
                    self.assertEqual(completed.returncode, mode)
                self.assertLess(time.monotonic() - began, 3)
                data = json.loads(record.read_text())
                pid = data['pid']
                # Give the OS a bounded opportunity to reap an orphan; zombies aren't live children.
                live = True
                for _ in range(50):
                    state = subprocess.run(['ps', '-p', str(pid), '-o', 'stat='],
                                           capture_output=True, text=True).stdout.strip()
                    live = bool(state) and not state.startswith('Z')
                    if not live:
                        break
                    time.sleep(.01)
                self.assertFalse(live, 'Driver left its owned child running')
                self.assertIsNotNone(data['profile'])
                self.assertFalse(Path(data['profile']).exists(), 'Owned Chrome profile was left behind')
            finally:
                # Also clean up deliberately failing before/mutation runs.
                if pid is None and record.exists():
                    pid = json.loads(record.read_text())['pid']
                if pid is not None:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def test_timeout_removes_stubborn_child_and_profile(self):
        self.exercise('timeout')

    def test_success_removes_leftover_child_and_profile(self):
        self.exercise(0)

    def test_nonzero_exit_removes_leftover_child_and_profile(self):
        self.exercise(42)


if __name__ == '__main__':
    unittest.main()
