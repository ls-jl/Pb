"""Bind conditional Mali redistribution inputs, without approving an entire release."""
import json
from pathlib import Path
import subprocess


PROJECT = Path(__file__).resolve().parents[1]


def collect_mali_inputs(runtime):
    """Use the same actual binary/notices/ELF verifier as GPU staging."""
    result = subprocess.run(
        ['node', str(PROJECT / 'scripts/verify_mali_runtime.mjs'),
         str(Path(runtime).resolve(strict=True)), '--json'],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
        timeout=60)
    return json.loads(result.stdout)


def verify_mali_inputs(runtime, claimed, packaged):
    if not packaged:
        if claimed is not None:
            raise ValueError('CPU runtime must not claim packaged Mali license inputs')
        return
    if not isinstance(claimed, dict) or claimed != collect_mali_inputs(runtime):
        raise ValueError('Mali redistribution inputs differ from the actual licensed payload')
