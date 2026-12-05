"""Probe script checks; never launch a simulation."""
import pytest
from scripts.delta_namd_probe import batch_script, analyze_log


def test_bounded_gpu_submission_uses_delta_account_and_no_alpine_qos():
    script = batch_script(account='project-gpu', partition='gpuA100x4', remote_dir='/work/hdd/project/probe',
                          modules=['namd/3'], binary='namd3', config='namd.conf')
    assert '#SBATCH --account=project-gpu' in script
    assert '#SBATCH --gpus-per-node=1' in script
    assert '#SBATCH --time=00:05:00' in script
    assert '--qos' not in script
    assert 'srun namd3 +p4 +devices 0 namd.conf' in script
    with pytest.raises(ValueError):
        batch_script(account='bad\n#SBATCH --time=48:00:00', partition='gpuA100x4', remote_dir='/work', modules=[], binary='namd3', config='namd.conf')


def test_namd_success_requires_gpu_completion_and_finite_energies():
    healthy = 'Info: Using CUDA device 0\nENERGY: 2000 -1000 300 10\nEnd of program\n'
    assert analyze_log(healthy)['passed']
    assert not analyze_log(healthy.replace('300', 'nan'))['passed']
    assert not analyze_log(healthy.replace('End of program', 'FATAL ERROR'))['passed']
    assert not analyze_log(healthy.replace('CUDA device', 'CPU'))['passed']
