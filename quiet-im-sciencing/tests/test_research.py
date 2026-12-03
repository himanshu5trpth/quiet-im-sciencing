"""Research lifecycle tests: measured execution is separate from interpretation."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/qis.py'
spec=importlib.util.spec_from_file_location('research_qis',SCRIPT)
qis=importlib.util.module_from_spec(spec);spec.loader.exec_module(qis)

class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'run.jsonld'
        self.cli('init')
        self.source=self.cli('source','Measurement protocol','--location','local:protocol','--locator','Decision criterion')
        self.claim=self.cli('claim','All references resolve','--source',self.source['@id'])
        self.task=self.cli('task','Measure references','--owner','researcher','--check','Measurement executed')
        self.h=self.cli('hypothesis','Resolvable references','--statement','Missing references equal zero','--claim',self.claim['@id'],'--source',self.source['@id'])
    def cli(self,*args,code=0):
        out,err=io.StringIO(),io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):result=qis.main(['--state',str(self.path),*args])
        self.assertEqual(result,code,err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue() else None
    def plan(self):
        return self.cli('plan-test',self.h['@id'],'--prediction','Missing count is zero','--method','Count unresolved IDs',
                        '--criterion','Zero supports the claim','--falsifier','Any missing ID contradicts the claim','--check',self.task['checks'][0])
    def execute(self):
        return self.cli('run-check',self.task['@id'],self.task['checks'][0],'--',sys.executable,'-c',"print('{\"missing\": 3}')")
    def analysis(self):
        return self.cli('analysis','Do all references resolve?','--method','Compare measured missing count with zero',
                        '--input',self.source['@id'],'--source',self.source['@id'],'--comparison','Three versus zero',
                        '--limitation','This checks structure, not scientific truth.','--hypothesis',self.h['@id'],
                        '--claim',self.claim['@id'],'--check',self.task['checks'][0],'--finding','Three references were missing.')
    def full(self):
        self.plan();self.execute();self.cli('mark-tested',self.h['@id']);a=self.analysis();self.cli('finish-analysis',a['@id']);return a
    def test_executed_success_can_contradict_a_hypothesis(self):
        a=self.full();h=self.cli('conclude',self.h['@id'],'--analysis',a['@id'],'--outcome','contradicted','--reason','Measured three missing references, above the zero criterion')
        self.assertEqual(h['status'],'contradicted');self.assertEqual(qis.load(self.path)['claims'][0]['verificationState'],'refuted')
        self.assertEqual(self.cli('research')['analyses'][0]['status'],'completed')
    def test_no_plan_or_manual_evidence_cannot_establish_tested_state(self):
        self.cli('mark-tested',self.h['@id'],code=2);self.plan()
        self.cli('check',self.task['@id'],self.task['checks'][0],'--status','passed','--evidence','assertion.log','--summary','Agent says it passed')
        self.cli('mark-tested',self.h['@id'],code=2)
    def test_outcome_requires_matching_completed_analysis(self):
        self.plan();self.execute();self.cli('mark-tested',self.h['@id']);a=self.analysis()
        self.cli('conclude',self.h['@id'],'--analysis',a['@id'],'--outcome','supported','--reason','Premature',code=2)
        self.cli('finish-analysis',a['@id'])
        other=self.cli('hypothesis','Other idea','--statement','Different claim','--claim',self.claim['@id']);
        self.cli('conclude',other['@id'],'--analysis',a['@id'],'--outcome','supported','--reason','Wrong hypothesis',code=2)
    def test_changed_evidence_reopens_conclusions(self):
        a=self.full();self.cli('conclude',self.h['@id'],'--analysis',a['@id'],'--outcome','inconclusive','--reason','Coverage is limited')
        self.cli('invalidate',self.task['@id'],'--reason','Inputs changed')
        state=qis.load(self.path);self.assertEqual(state['hypotheses'][0]['status'],'planned');self.assertEqual(state['analyses'][0]['status'],'draft')
        self.assertEqual(state['claims'][0]['verificationState'],'unverified')
    def test_amendment_preserves_history_and_reopens_outcome(self):
        a=self.full();self.cli('conclude',self.h['@id'],'--analysis',a['@id'],'--outcome','contradicted','--reason','Missing IDs observed')
        amended=self.cli('amend-analysis',a['@id'],'--reason','Scope revised','--finding','Only a subset was measured')
        self.assertEqual(amended['status'],'draft');self.assertTrue(any(h['action']=='amended' for h in amended['history']))
        self.assertEqual(qis.load(self.path)['hypotheses'][0]['status'],'planned')
    def test_analysis_needs_limits_and_inputs(self):
        a=self.cli('analysis','Question','--method','Read values','--finding','A value')
        self.cli('finish-analysis',a['@id'],code=2)
    def test_tampered_execution_artifact_is_rejected(self):
        self.plan();result=self.execute();Path(result['artifact']).write_text('changed',encoding='utf-8')
        self.cli('mark-tested',self.h['@id'],code=2)
    def test_new_plan_cannot_reuse_an_older_execution(self):
        self.plan();self.execute();self.plan()
        self.cli('mark-tested',self.h['@id'],code=2)

if __name__=='__main__':unittest.main()
