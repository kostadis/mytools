from pathlib import Path
import copy,importlib.util,json,re,sys
ROOT=Path(__file__).resolve().parent;BASE=ROOT.parent/'preservation-pilot-01'
spec=importlib.util.spec_from_file_location('base_pilot',BASE/'pilot.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
doc=json.loads((ROOT/'terror-at-triboar.5etools.json').read_text());inventory=json.loads((ROOT/'inventory.json').read_text());ownership=json.loads((ROOT/'ownership.json').read_text());mapping=[e for e in ownership if 'output_path' in e]
p.check(doc,inventory['blocks'],mapping)
mutations={}
for name in ['changed_text','deleted_passage','duplicated_output']:
 candidate=copy.deepcopy(doc)
 if name=='duplicated_output':candidate['adventureData'][0]['data'][-1]['entries'].append(inventory['blocks'][0]['text'])
 else:
  path=mapping[0]['output_path'];value=candidate
  for key in path[:-1]:value=value[key]
  if name=='changed_text':value[path[-1]]+=' changed'
  else:del value[path[-1]]
 try:p.check(candidate,inventory['blocks'],mapping)
 except (AssertionError,IndexError,KeyError):mutations[name]=True
 else:mutations[name]=False
assert all(mutations.values())
labels={v['id']:v['kind'] for v in json.loads((ROOT/'plan.json').read_text())['labels']}
flags=[{'id':b['id'],'page':b['page'],'kind':labels[b['id']],'words':len(b['text'].split())} for b in inventory['blocks'] if labels[b['id']]=='heading' and len(b['text'].split())>15]
summary=json.loads((ROOT/'results.json').read_text());summary.update(corruption_rejection_tests=mutations,long_heading_review_flags=flags)
(ROOT/'results.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
