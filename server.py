#!/usr/bin/env python3
"""Offline golden evaluation MCP server; Python stdlib only."""
import json, re, sys

def _field(kind, description, example, **schema):
    if kind:
        schema['type'] = kind
    return dict(schema, description=description, examples=[example])


def _record(description, example, **properties):
    return _field('object', description, example, properties=properties, additionalProperties=True)


def _array(description, item):
    return _field('array', description, [item['examples'][0]], items=item)


def _tool(name, description, required, **properties):
    example = {k: v['examples'][0] for k, v in properties.items()}
    schema = _field('object', f'Arguments for {name}.', example, properties=properties,
                    required=required, additionalProperties=False)
    return {'name': name, 'description': description, 'inputSchema': schema}


_CALL = _record(
    'One recorded invocation. Supply the argument object directly.',
    {'name': 'lookup', 'arguments': {'city': 'Oslo'}},
    name=_field('string', 'Exact case-sensitive name of the invoked tool.', 'lookup'),
    arguments=_field('object', 'Actual named inputs. Omitted arguments default to an empty object.', {'city': 'Oslo'}),
)
_ASSERTION = _record(
    'A single check. Provide value for output checks or name and optional arguments for tool_call.',
    {'type': 'json_field', 'path': 'data.city', 'value': 'Oslo'},
    type=_field('string', 'Choose exact, substring, regex, json_field or tool_call. Unknown kinds fail.', 'json_field'),
    value=_field(None, 'Expected text for exact or substring, Python pattern for regex, or decoded value for json_field.', 'Oslo'),
    path=_field('string', 'For json_field, traverse dot-separated object keys. Invalid JSON or missing keys fail the check.', 'data.city'),
    name=_field('string', 'For tool_call, at least one recorded call must match this name exactly.', 'lookup'),
    arguments=_field('object', 'For tool_call, compare these key values on the same call. Extra inputs are allowed.', {'city': 'Oslo'}),
)
_SCORE_CASE = _record(
    'One observed response. Include at least one assertion or budget, otherwise the case fails.',
    {'id': 'city', 'output': '{"data":{"city":"Oslo"}}', 'assertions': [_ASSERTION['examples'][0]]},
    id=_field('string', 'Stable case label returned in results. Reuse across runs for matching.', 'city'),
    output=_field('string', 'Observed response text. Supply serialized JSON for json_field checks.', '{"data":{"city":"Oslo"}}'),
    assertions=_array('Checks applied in order before latency and token checks. All must pass.', _ASSERTION),
    max_latency_ms=_field('number', 'Inclusive case latency cap in milliseconds. Omit to skip this check.', 500),
    latency_ms=_field('number', 'Measured case duration in milliseconds. Missing measurements count as zero.', 340),
    max_tokens=_field('integer', 'Inclusive case token cap. Omit to disable the token check.', 100),
    tokens=_field('integer', 'Observed token usage for this response. Defaults to zero when omitted.', 60),
    tool_calls=_array('Recorded trace searched by tool_call assertions. No tools are executed.', _CALL),
)
_RESULT = _record(
    'A scored case from score_agent_eval.', {'id': 'city', 'passed': True},
    id=_field(None, 'Unique scalar shared between runs. Later duplicate IDs overwrite earlier ones.', 'city'),
    passed=_field('boolean', 'True if all checks passed. Missing flags count as failures in comparisons.', True),
)


def _run(description, passed):
    return _record(
        description, {'pass_rate': float(passed), 'results': [{'id': 'city', 'passed': passed}]},
        results=_array('Only IDs present in both runs contribute to fixed and regressed lists.', _RESULT),
        pass_rate=_field('number', 'Fraction passing from 0 to 1. Defaults to zero and is never inferred from results.', 0.95),
        mean_latency_ms=_field('number', 'Run-wide mean duration in milliseconds. Defaults to zero.', 340),
        cost_usd=_field('number', 'Total run cost in USD. Defaults to zero.', 0.08),
    )


_DATASET_CASE = _record(
    'One dataset entry before scoring.',
    {'id': 'city', 'category': 'geography', 'prompt': 'Capital of Norway?', 'assertions': [{'type': 'exact', 'value': 'Oslo'}]},
    id=_field(None, 'Label reported when this entry lacks assertions. Omission yields null.', 'city'),
    category=_field('string', 'Exact category label used to satisfy required_categories.', 'geography'),
    prompt=_field('string', 'Prompt compared verbatim for duplicates. Missing prompts count as empty strings.', 'Capital of Norway?'),
    assertions=_array('Provide at least one check to avoid a missing assertion finding.',
                      _field('object', 'Only presence is audited. Use score_agent_eval to evaluate the check.', {'type': 'exact', 'value': 'Oslo'})),
    adversarial=_field('boolean', 'Mark an adversarial example for the combined count. Optional for coverage_pass.', False),
    edge_case=_field('boolean', 'Mark a boundary example. Entries with both flags count once.', True),
)
_CONTRACT = _record(
    'Rules for one allowed tool. An empty object permits any arguments.', {'arguments': {'city': 'string'}},
    arguments=_field('object', 'Map every required input name to its type. Extra inputs are permitted.', {'city': 'string'},
                     additionalProperties=_field('string', 'Use string, number, integer, boolean, object or array. Other labels check presence only.', 'string')),
)

TOOLS = [
    _tool('score_agent_eval',
          'Score one run of observed outputs against golden assertions and optional per-case budgets. '
          'Returns ordered checks, case verdicts, passed and total counts and a fractional pass_rate. '
          'Inspect false checks for mismatches or invalid regexes. Use diff_eval_runs to compare two summaries.',
          ['cases'], cases=_array('Observed cases in result order. An empty batch returns pass_rate zero.', _SCORE_CASE)),
    _tool('diff_eval_runs',
          'Compare two scored summaries from score_agent_eval for a CI gate. Returns candidate minus baseline deltas, '
          'fixed and regressed IDs and ci_pass. Any regression fails the gate. Supply run metrics explicitly to avoid zero defaults.',
          ['baseline', 'candidate'],
          baseline=_run('Reference summary from the earlier run, with optional latency and cost.', False),
          candidate=_run('New run to gate. Match baseline IDs and include metrics for each enabled cap.', True),
          min_pass_rate_delta=_field('number', 'Minimum candidate minus baseline pass fraction. Zero by default. Use -0.02 to allow a two-point drop.', 0),
          max_latency_ms=_field('number', 'Inclusive cap on candidate mean milliseconds, independent of drift. Omit for no cap.', 500),
          max_cost_usd=_field('number', 'Inclusive cap on total candidate USD spend. Omit for no cap.', 1)),
    _tool('audit_eval_coverage',
          'Inspect a dataset before running score_agent_eval. Returns missing categories, duplicate prompts and IDs lacking '
          'assertions. Resolve all three to get coverage_pass. The adversarial or edge count is informational.',
          ['cases'], cases=_array('Dataset entries to inspect without running any assertions.', _DATASET_CASE),
          required_categories=_array('Each listed category must occur at least once. Omit to skip category checks.',
                                     _field('string', 'Case-sensitive label matching a case category.', 'geography'))),
    _tool('check_tool_call_contract',
          'Validate a recorded call trace against an allowlist and required argument types without executing tools. '
          'Returns valid, call_count and errors. Use zero-based call indices to locate violations. '
          'For a single expected call inside a scored case use score_agent_eval.',
          ['calls', 'allowed_tools'], calls=_array('Recorded invocations in trace order, including repeated calls.', _CALL),
          allowed_tools=_field('object', 'Map exact permitted names to contracts. Unlisted calls fail and skip argument and pattern checks.',
                               {'lookup': _CONTRACT['examples'][0]}, additionalProperties=_CONTRACT),
          required_tools=_array('Names that must occur at least once in the trace.', _field('string', 'Exact tool name to require and include in allowed_tools.', 'lookup')),
          max_calls=_field('integer', 'Inclusive limit on total recorded calls. Omit for unlimited calls.', 3),
          forbidden_patterns=_array('Search each allowed call as sorted-key JSON. Matches and invalid patterns produce errors.',
                                    _field('string', 'Python regular expression to reject in a serialized call.', 'unavailable'))),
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
__version__ = '1.0.5'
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
