import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server import score, diff, audit, contract
SERVER = str(Path(__file__).resolve().parent.parent / 'server.py')
class Tools(unittest.TestCase):
 def test_score_all_assertions_and_budgets(self):
  cases=[{'id':'a','output':'yes','assertions':[{'type':'exact','value':'yes'},{'type':'substring','value':'ye'},{'type':'regex','value':'^y'}],'tool_calls':[{'name':'x','arguments':{'q':1}}],'latency_ms':2,'max_latency_ms':3,'tokens':5,'max_tokens':8},{'id':'b','output':'{"ok":true}','assertions':[{'type':'json_field','path':'ok','value':True}]},{'id':'c','output':'x','tool_calls':[{'name':'x','arguments':{}}],'assertions':[{'type':'tool_call','name':'x'}]}]
  self.assertEqual(score({'cases':cases})['pass_rate'],1)
 def test_diff(self):
  r=diff({'baseline':{'pass_rate':.5,'results':[{'id':'x','passed':False}]},'candidate':{'pass_rate':1,'results':[{'id':'x','passed':True}]}}); self.assertEqual(r['fixed_case_ids'],['x']); self.assertTrue(r['ci_pass'])
 def test_audit(self): self.assertFalse(audit({'cases':[{'id':'x','prompt':'p'},{'id':'y','prompt':'p','assertions':[{}],'edge_case':True}],'required_categories':['safety']})['coverage_pass'])
 def test_contract(self): self.assertFalse(contract({'calls':[{'name':'bad','arguments':{}}],'allowed_tools':{}})['valid'])
 def test_stdio_full(self):
  msgs=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{}},{'jsonrpc':'2.0','id':2,'method':'tools/list','params':{}}]
  for i,n,args in [(3,'score_agent_eval',{'cases':[]}),(4,'diff_eval_runs',{'baseline':{},'candidate':{}}),(5,'audit_eval_coverage',{'cases':[]}),(6,'check_tool_call_contract',{'calls':[],'allowed_tools':{}})]: msgs.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':n,'arguments':args}})
  p=subprocess.run([sys.executable,SERVER],input='\n'.join(json.dumps(x) for x in msgs)+'\n{bad\n'+json.dumps({'jsonrpc':'2.0','id':7,'method':'tools/list'})+'\n',text=True,capture_output=True)
  out=[json.loads(x) for x in p.stdout.splitlines()]; self.assertEqual(len(out),8); self.assertEqual(len(out[1]['result']['tools']),4); self.assertIn('error',out[6]); self.assertIn('result',out[7])
  init=out[0]['result']
  self.assertEqual(init['serverInfo']['version'],'1.0.4')
  self.assertIs(init['capabilities']['tools']['listChanged'],False)
  for response in out[2:6]:
   result=response['result']
   self.assertIs(result['isError'],False)
   self.assertIsInstance(result['structuredContent'],dict)
   self.assertEqual(json.loads(result['content'][0]['text']),result['structuredContent'])

if __name__=='__main__': unittest.main()
