"""Bounded parallel Inkling classification pilot; reuses Python source copying."""
from pathlib import Path
import concurrent.futures,copy,hashlib,importlib.util,json,re,sys,time
from openai import OpenAI
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'preservation-pilot-01'
sys.path.insert(0,str(ROOT.parents[1]))
spec=importlib.util.spec_from_file_location('preservation',BASE/'pilot.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
markdown=(BASE/'input.md').read_text();(ROOT/'input.md').write_text(markdown)
pages,blocks=p.inventory(markdown)
(ROOT/'inventory.json').write_text(json.dumps({'markdown_sha256':hashlib.sha256(markdown.encode()).hexdigest(),'pages':pages,'blocks':blocks},indent=2))
original_prompt=(BASE/'prompt.txt').read_text();instruction=original_prompt.split('\n\n',1)[0]
context=[{'id':b['id'],'page':b['page'],'text':b['text']} for b in blocks]
settings={'endpoint':'http://192.168.1.121:8004/v1','model':'inkling-2-mini','temperature':0,
          'max_tokens':4096,'reasoning_effort':'none','chat_template_kwargs':{'enable_thinking':False},
          'bad_words':['<|content_thinking|>'],'max_concurrency':8,
          'context_policy':'full adventure on every request; disjoint owned IDs'}
(ROOT/'settings.json').write_text(json.dumps(settings,indent=2))
batches=[blocks[i*len(blocks)//8:(i+1)*len(blocks)//8] for i in range(8)]

def request(index,owned):
    directory=ROOT/'requests'/f'{index:02}';directory.mkdir(parents=True,exist_ok=True)
    ids=[b['id'] for b in owned]
    prompt=(instruction+'\n\nFor this parallel batch return labels ONLY for OWNED_IDS, each exactly once. '
            'All other passages are read-only context. Do not label or emit other IDs.\nOWNED_IDS: '+json.dumps(ids)+
            '\nFULL_ADVENTURE_CONTEXT:\n'+json.dumps(context,ensure_ascii=False))
    schema={'type':'object','properties':{'labels':{'type':'array','items':{'type':'object','properties':{
        'id':{'type':'string','enum':ids},'kind':{'type':'string','enum':p.KINDS}},
        'required':['id','kind'],'additionalProperties':False}}},'required':['labels'],'additionalProperties':False}
    (directory/'prompt.txt').write_text(prompt);(directory/'schema.json').write_text(json.dumps(schema))
    started=time.monotonic();record={'batch':index,'owned_ids':ids,'start_monotonic':started}
    try:
        with OpenAI(base_url=settings['endpoint'],api_key='local',timeout=180,max_retries=0) as client:
            response=client.chat.completions.create(model=settings['model'],messages=[{'role':'user','content':prompt}],
                temperature=0,max_tokens=settings['max_tokens'],reasoning_effort='none',
                extra_body={'chat_template_kwargs':{'enable_thinking':False},'bad_words':['<|content_thinking|>']},
                response_format={'type':'json_schema','json_schema':{'name':'format_plan','strict':True,'schema':schema}})
        raw=response.choices[0].message.content or '';(directory/'response.txt').write_text(raw)
        record.update(finish_reason=response.choices[0].finish_reason,usage=response.usage.model_dump() if response.usage else None)
        msg=response.choices[0].message
        record['reasoning_characters']=len(getattr(msg,'reasoning',None) or getattr(msg,'reasoning_content',None) or '')
        record['thinking_marker_in_content']='<|content_thinking|>' in raw
        parsed=json.loads(raw)
        if record['finish_reason']!='stop':raise ValueError('Incomplete generation: '+str(record['finish_reason']))
        if not isinstance(parsed,dict) or set(parsed)!={'labels'} or not isinstance(parsed['labels'],list):raise ValueError('Invalid plan envelope')
        for label in parsed['labels']:
            if not isinstance(label,dict) or set(label)!={'id','kind'} or label['id'] not in ids or label['kind'] not in p.KINDS:raise ValueError('Invalid label')
        record['accepted']=True
    except Exception as e:
        record.update(accepted=False,error=f'{type(e).__name__}: {e}');parsed={'labels':[]}
    record['seconds']=time.monotonic()-started
    (directory/'receipt.json').write_text(json.dumps(record,indent=2))
    print(f"Batch {index}: {len(parsed['labels'])}/{len(ids)} labels, {record['seconds']:.1f}s, accepted={record['accepted']}",flush=True)
    return parsed,record

started=time.monotonic();receipts=[];plans=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    futures=[pool.submit(request,i+1,b) for i,b in enumerate(batches)]
    for future in futures:
        plan,receipt=future.result();plans.append(plan);receipts.append(receipt)
request_seconds=time.monotonic()-started
plan={'labels':[label for batch in plans for label in batch['labels']]};(ROOT/'plan.json').write_text(json.dumps(plan,indent=2))
(ROOT/'receipts.json').write_text(json.dumps(receipts,indent=2))
doc,mapping,issues,counts=p.assemble(blocks,plan)
p.check(doc,blocks,mapping)
target=ROOT/'temple-nightbringers.json';target.write_text(json.dumps(doc,ensure_ascii=False,indent=2))
p.check(json.loads(target.read_text()),blocks,mapping)
(ROOT/'source-map.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2))
renderer=p.node_probe(Path('/home/kostadis/src/5e-tools-kostadis'),target);assert renderer==[],renderer
fallback,fmap,fissues,_=p.assemble(blocks,{'labels':[]});p.check(fallback,blocks,fmap)
corruptions={}
for name in ['deleted','changed','duplicated']:
    damaged=copy.deepcopy(doc);path=mapping[0]['output_path'];value=damaged
    for key in path[:-1]:value=value[key]
    if name=='deleted':del value[path[-1]]
    elif name=='changed':value[path[-1]]+=' altered'
    else:damaged['adventureData'][0]['data'][-1]['entries'].append(blocks[0]['text'])
    try:p.check(damaged,blocks,mapping)
    except (AssertionError,KeyError,IndexError):corruptions[name]=True
    else:corruptions[name]=False
assert all(corruptions.values())
events=[]
for r in receipts:events.extend([(r['start_monotonic'],1),(r['start_monotonic']+r['seconds'],-1)])
active=peak=0
for _,delta in sorted(events):active+=delta;peak=max(peak,active)
reasoning=[(r.get('usage') or {}).get('completion_tokens_details',{}).get('reasoning_tokens') for r in receipts]
longheadings=[b['id'] for b in blocks if any(v['id']==b['id'] and v['kind']=='heading' for v in plan['labels']) and len(b['text'].split())>15]
report={'model':settings['model'],'request_seconds':request_seconds,'total_seconds':time.monotonic()-started,
    'requested_concurrency':8,'observed_client_overlap':peak,'successful_requests':sum(r['accepted'] for r in receipts),
    'source_pages':len(pages),'source_passages':len(blocks),'labels_returned':len(plan['labels']),
    'verified_exact_passages':len(mapping),'formatting_counts':counts,'issues':issues,
    'reasoning_tokens':reasoning,'reasoning_characters':[r.get('reasoning_characters') for r in receipts],
    'real_renderer_errors':renderer,'structure_errors':p.validate(doc).errors,
    'all_plan_failure_fallback_passed':True,'corrupted_output_rejection':corruptions,
    'long_heading_passages':longheadings,
    'terra_label_agreement':sum(a['id']==b['id'] and a['kind']==b['kind'] for a,b in zip(plan['labels'],json.loads((BASE/'plan.json').read_text())['labels'])) if len(plan['labels'])==len(blocks) else None}
(ROOT/'results.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)
