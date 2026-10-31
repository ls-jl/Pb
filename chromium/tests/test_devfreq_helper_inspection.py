"""New devfreq helper needs its own native lifecycle proof; old role stays strict."""
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import inspect_gpu_module as module


class DevfreqHelperInspectionTests(unittest.TestCase):
    def data(self):
        return dict(module_bytes=128,name_offset=24,neutral_scaffold_sha256='scaffold',
            relocations=[(0,'init_module',257,0),(64,'cleanup_module',257,0)],
            sha256='a'*64,metadata=dict(name='pen_gpu_power',license='GPL v2',depends='',vermagic='stock'),
            imports=['devfreq_add_device'],exports=sorted(module.PEER_API|{
                'pen_gpu_devfreq_add','pen_gpu_devfreq_remove','pen_gpu_devfreq_remove_suspended'}),
            initializer_hex='real-initializer')

    def test_new_role_calls_actual_checker_and_does_not_relax_legacy(self):
        path=Path('/not-executed/helper.ko');data=self.data()
        with mock.patch.object(module,'inspect',return_value=data), \
                mock.patch('verify_g17_retirement.verify_devfreq_helper',return_value={'tail_transfer_verified':True}) as proof:
            result=module.verify(path,Path('/not-executed/stock.ko'),{'devfreq_add_device':{}},'helper-devfreq')
            proof.assert_called_once_with(path,data['sha256']);self.assertTrue(result['devfreq_lifetime_native_checked'])
            with self.assertRaisesRegex(ValueError,'return-zero'):
                module.verify(path,Path('/not-executed/stock.ko'),{'devfreq_add_device':{}},'helper')
        with mock.patch.object(module,'inspect',return_value=self.data()), \
                mock.patch('verify_g17_retirement.verify_devfreq_helper',side_effect=ValueError('bad native root')):
            with self.assertRaisesRegex(ValueError,'bad native root'):
                module.verify(path,Path('/not-executed/stock.ko'),{'devfreq_add_device':{}},'helper-devfreq')


if __name__=='__main__':unittest.main()
