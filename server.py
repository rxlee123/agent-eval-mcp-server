#!/usr/bin/env python3
"""Offline golden evaluation MCP server; Python stdlib only."""
import json, re, sys

TOOLS = [
 {"name":"score_agent_eval","description":"Score outputs against golden assertions and budgets.","inputSchema":{"type":"object","description":"Arguments for scoring evaluation cases.","properties":{"cases":{"type":"array","description":"Evaluation cases with observed outputs and assertions.","items":{"type":"object","description":"One evaluation case.","properties":{"id":{"type":"string","description":"Optional case identifier."},"output":{"type":"string","description":"Observed output."},"assertions":{"type":"array","description":"Assertions applied to this output.","items":{"type":"object","description":"Assertion definition.","properties":{"type":{"type":"string","description":"Assertion kind: exact, substring, regex, json_field, or tool_call."},"value":{"description":"Expected value."},"path":{"type":"string","description":"Dot-separated JSON path for json_field assertions."},"name":{"type":"string","description":"Tool name for tool_call assertions."},"arguments":{"type":"object","description":"Expected tool arguments."}},"additionalProperties":True}},"max_latency_ms":{"type":"number","description":"Optional latency limit in milliseconds."},"latency_ms":{"type":"number","description":"Observed latency in milliseconds."},"max_tokens":{"type":"integer","description":"Optional token limit."},"tokens":{"type":"integer","description":"Observed token count."},"tool_calls":{"type":"array","description":"Observed tool calls.","items":{"type":"object","description":"Observed call.","properties":{"name":{"type":"string","description":"Tool name."},"arguments":{"type":"object","description":"Tool arguments."}},"additionalProperties":True}}},"additionalProperties":True}}},"required":["cases"],"additionalProperties":False}},
 {"name":"diff_eval_runs","description":"Compare eval runs and apply a CI regression gate.","inputSchema":{"type":"object","description":"Baseline, candidate, and optional regression limits.","properties":{"baseline":{"type":"object","description":"Baseline run summary.","properties":{"results":{"type":"array","description":"Case results.","items":{"type":"object","description":"One case result.","properties":{"id":{"description":"Case identifier."},"passed":{"type":"boolean","description":"Whether it passed."}},"additionalProperties":True}},"pass_rate":{"type":"number","description":"Run pass rate."},"mean_latency_ms":{"type":"number","description":"Mean latency in milliseconds."},"cost_usd":{"type":"number","description":"Run cost in USD."}},"additionalProperties":True},"candidate":{"type":"object","description":"Candidate run summary with the baseline shape.","properties":{"results":{"type":"array","description":"Case results.","items":{"type":"object","description":"One case result.","properties":{"id":{"description":"Case identifier."},"passed":{"type":"boolean","description":"Whether it passed."}},"additionalProperties":True}},"pass_rate":{"type":"number","description":"Run pass rate."},"mean_latency_ms":{"type":"number","description":"Mean latency in milliseconds."},"cost_usd":{"type":"number","description":"Run cost in USD."}},"additionalProperties":True},"min_pass_rate_delta":{"type":"number","description":"Minimum pass-rate change required."},"max_latency_ms":{"type":"number","description":"Maximum candidate mean latency."},"max_cost_usd":{"type":"number","description":"Maximum candidate cost in USD."}},"required":["baseline","candidate"],"additionalProperties":False}},
 {"name":"audit_eval_coverage","description":"Audit evaluation dataset category and assertion coverage.","inputSchema":{"type":"object","description":"Cases and categories required for coverage.","properties":{"cases":{"type":"array","description":"Evaluation dataset cases.","items":{"type":"object","description":"One dataset case.","properties":{"id":{"description":"Optional case identifier."},"category":{"type":"string","description":"Case category."},"prompt":{"type":"string","description":"Prompt used to identify duplicates."},"assertions":{"type":"array","description":"Assertions for this case.","items":{"type":"object","description":"An assertion."}},"adversarial":{"type":"boolean","description":"Whether this is adversarial."},"edge_case":{"type":"boolean","description":"Whether this is an edge case."}},"additionalProperties":True}},"required_categories":{"type":"array","description":"Categories that must be present.","items":{"type":"string","description":"Required category."}}},"required":["cases"],"additionalProperties":False}},
 {"name":"check_tool_call_contract","description":"Validate tool calls against allowlists and argument contracts.","inputSchema":{"type":"object","description":"Calls, allowlisted tool contracts, and optional restrictions.","properties":{"calls":{"type":"array","description":"Tool calls to validate.","items":{"type":"object","description":"A tool call.","properties":{"name":{"type":"string","description":"Tool name."},"arguments":{"type":"object","description":"Arguments passed to the tool."}},"additionalProperties":True}},"allowed_tools":{"type":"object","description":"Map of permitted tool names to argument contracts.","additionalProperties":{"type":"object","description":"Allowed tool contract.","properties":{"arguments":{"type":"object","description":"Map of argument names to expected types.","additionalProperties":{"type":"string","description":"Expected type name."}}},"additionalProperties":True}},"required_tools":{"type":"array","description":"Tools that must be called.","items":{"type":"string","description":"Required tool name."}},"max_calls":{"type":"integer","description":"Maximum call count."},"forbidden_patterns":{"type":"array","description":"Regex patterns disallowed in serialized calls.","items":{"type":"string","description":"Forbidden regex."}}},"required":["calls","allowed_tools"],"additionalProperties":False}}
]
for tool in TOOLS:
 tool["annotations"] = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}

def score(a):
 cases=a.get('cases',[]); results=[]
 for c in cases:
  out=c.get('output',''); checks=[]
  for x in c.get('assertions',[]):
   kind=x.get('type'); expected=x.get('value'); ok=False
   if kind=='exact': ok=out==expected
   elif kind=='substring': ok=str(expected) in str(out)
   elif kind=='regex':
    try: ok=re.search(expected,str(out)) is not None
    except re.error: ok=False
   elif kind=='json_field':
    try:
     v=json.loads(out)
     for k in x.get('path','').split('.'): v=v[k]
     ok=v==expected
    except (ValueError,TypeError,KeyError): ok=False
   elif kind=='tool_call': ok=any(t.get('name')==x.get('name') and all(t.get('arguments',{}).get(k)==v for k,v in x.get('arguments',{}).items()) for t in c.get('tool_calls',[]))
   checks.append(ok)
  if 'max_latency_ms' in c: checks.append(c.get('latency_ms',0)<=c['max_latency_ms'])
  if 'max_tokens' in c: checks.append(c.get('tokens',0)<=c['max_tokens'])
  results.append({'id':c.get('id'), 'passed':all(checks) if checks else False,'checks':checks})
 n=sum(r['passed'] for r in results); return {'results':results,'passed':n,'total':len(results),'pass_rate':n/len(results) if results else 0}

def diff(a):
 b=a['baseline']; c=a['candidate']; br={x.get('id'):x for x in b.get('results',[])}; cr={x.get('id'):x for x in c.get('results',[])}
 fixed=sorted(str(k) for k in br.keys()&cr.keys() if not br[k].get('passed') and cr[k].get('passed'))
 reg=sorted(str(k) for k in br.keys()&cr.keys() if br[k].get('passed') and not cr[k].get('passed'))
 bp=b.get('pass_rate',0); cp=c.get('pass_rate',0); delta=cp-bp
 lat=lambda x:x.get('mean_latency_ms',0); cost=lambda x:x.get('cost_usd',0)
 gate=not reg and delta>=a.get('min_pass_rate_delta',0) and lat(c)<=a.get('max_latency_ms',float('inf')) and cost(c)<=a.get('max_cost_usd',float('inf'))
 return {'pass_rate_delta':delta,'fixed_case_ids':fixed,'regressed_case_ids':reg,'latency_drift_ms':lat(c)-lat(b),'cost_drift_usd':cost(c)-cost(b),'ci_pass':gate}

def audit(a):
 cases=a.get('cases',[]); cats={c.get('category') for c in cases}; required=set(a.get('required_categories',[])); prompts=[str(c.get('prompt','')) for c in cases]
 seen=set(); duplicates=[]
 for p in prompts:
  if p in seen and p not in duplicates: duplicates.append(p)
  seen.add(p)
 gaps=sorted(required-cats); adversarial=[c for c in cases if c.get('adversarial') or c.get('edge_case')]
 missing=[c.get('id') for c in cases if not c.get('assertions')]
 return {'missing_categories':gaps,'adversarial_or_edge_cases':len(adversarial),'duplicate_prompts':duplicates,'missing_assertions_case_ids':missing,'coverage_pass':not gaps and not duplicates and not missing}

def contract(a):
 calls=a.get('calls',[]); errors=[]; allowed=a.get('allowed_tools',{})
 if len(calls)>a.get('max_calls',float('inf')): errors.append('max_calls exceeded')
 names=[c.get('name') for c in calls]
 for n in a.get('required_tools',[]):
  if n not in names: errors.append('required tool missing: '+str(n))
 for i,c in enumerate(calls):
  n=c.get('name'); args=c.get('arguments',{})
  if n not in allowed: errors.append(f'call {i}: tool not allowed: {n}'); continue
  spec=allowed[n]
  for k,t in spec.get('arguments',{}).items():
   if k not in args: errors.append(f'call {i}: missing argument {k}')
   elif t=='string' and not isinstance(args[k],str): errors.append(f'call {i}: {k} must be string')
   elif t=='number' and (not isinstance(args[k],(int,float)) or isinstance(args[k],bool)): errors.append(f'call {i}: {k} must be number')
   elif t=='integer' and (not isinstance(args[k],int) or isinstance(args[k],bool)): errors.append(f'call {i}: {k} must be integer')
   elif t=='boolean' and not isinstance(args[k],bool): errors.append(f'call {i}: {k} must be boolean')
   elif t=='object' and not isinstance(args[k],dict): errors.append(f'call {i}: {k} must be object')
   elif t=='array' and not isinstance(args[k],list): errors.append(f'call {i}: {k} must be array')
  serialized=json.dumps(c,sort_keys=True)
  for p in a.get('forbidden_patterns',[]):
   try:
    if re.search(p,serialized): errors.append(f'call {i}: forbidden pattern {p}')
   except re.error: errors.append('invalid forbidden regex: '+p)
 return {'valid':not errors,'errors':errors,'call_count':len(calls)}

FUNCS={'score_agent_eval':score,'diff_eval_runs':diff,'audit_eval_coverage':audit,'check_tool_call_contract':contract}
__version__ = '1.0.4'
DEFAULT_PROTOCOL = '2025-06-18'
SUPPORTED = ('2025-11-25', DEFAULT_PROTOCOL, '2025-03-26', '2024-11-05')

def dispatch(msg):
 m=msg.get('method')
 if m=='initialize':
  version=msg.get('params',{}).get('protocolVersion')
  return {'protocolVersion':version if version in SUPPORTED else DEFAULT_PROTOCOL,
          'capabilities':{'tools':{'listChanged':False}},
          'serverInfo':{'name':'agent-eval-mcp-server','version':__version__}}
 if m=='notifications/initialized': return None
 if m=='ping': return {}
 if m=='tools/list': return {'tools':TOOLS}
 if m=='tools/call':
  p=msg.get('params',{}); name=p.get('name')
  if name not in FUNCS: raise ValueError('Unknown tool: '+str(name))
  args=p.get('arguments',{})
  if not isinstance(args,dict): raise ValueError('Expected object arguments')
  try:
   payload=FUNCS[name](args)
   return {'content':[{'type':'text','text':json.dumps(payload,sort_keys=True)}],
           'structuredContent':payload,'isError':False}
  except Exception:
   return {'content':[{'type':'text','text':'Tool failed'}],'isError':True}
 raise ValueError('Method not found: '+str(m))
def main():
 for line in sys.stdin:
  try:
   msg=json.loads(line); result=dispatch(msg)
   if 'id' in msg: print(json.dumps({'jsonrpc':'2.0','id':msg['id'],'result':result}),flush=True)
  except Exception as e:
   try: print(json.dumps({'jsonrpc':'2.0','id':msg.get('id'),'error':{'code':-32602,'message':str(e)}}),flush=True)
   except Exception: continue
if __name__=='__main__': main()
