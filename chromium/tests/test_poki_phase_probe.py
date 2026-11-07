import unittest

from poki_phase_probe import prove_predicates


class PhaseProbeTests(unittest.TestCase):
    def test_actual_parser_derives_modes_without_running_the_getters(self):
        value=prove_predicates(dict(
            getIsAliveAndActive='function(){return this._moveState===2||this._moveState===3}',
            getIsDeathOrDying='function(){return this._moveState>=10}'))
        self.assertEqual(value['status'],'proved_pure');self.assertEqual(value['active_modes'],[2,3])
        self.assertEqual(value['death_modes'],list(range(10,65)));self.assertEqual(value['overlap_modes'],[])
        self.assertNotIn('return',str(value))

    def test_local_alias_shorthand_and_named_pure_query_composition(self):
        value=prove_predicates(dict(
            getIsAliveAndActive='getIsAliveAndActive(){var mode=this._moveState;return mode>=2&&!this.getIsDeathOrDying()}',
            getIsDeathOrDying='getIsDeathOrDying(){return this._moveState>=10}'))
        self.assertEqual(value['active_modes'],list(range(2,10)))

    def test_writes_calls_hidden_dead_branches_recursion_and_unresolved_names_are_rejected(self):
        bad=['function(){this._moveState=2;return true}',
             'function(){return this._moveState===99?fetch("SECRET"):true}',
             'function(){return this.getIsAliveAndActive()}',
             'function(){return externalConstant===this._moveState}',
             'function(){return this["_moveState"]===2}',
             'function(){return this._moveState}']
        for source in bad:
            with self.subTest(source=source):
                result=prove_predicates(dict(getIsAliveAndActive=source,
                    getIsDeathOrDying='function(){return false}'))
                self.assertEqual(result['status'],'unsupported');self.assertNotIn('SECRET',str(result))


if __name__=='__main__':unittest.main()
