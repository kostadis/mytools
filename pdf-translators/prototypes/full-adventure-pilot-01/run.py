"""Full short adventure pilot using the existing source-copying prototype."""
from pathlib import Path
import hashlib,html,importlib.util,json,re,subprocess,sys,time,urllib.request
ROOT=Path(__file__).resolve().parent;BASE=ROOT.parent/'preservation-pilot-01';sys.path.insert(0,str(ROOT.parents[1]))
from lib.validate_adventure import validate
from lib.check_5etools_load import node_probe
spec=importlib.util.spec_from_file_location('pilot',BASE/'pilot.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
source=Path('/mnt/winshare/Dungeon Masters Guild/Complete Adventures of M.T. Black Vol. I/177004-Terror_at_Triboar.pdf')
started=time.monotonic();stat=source.stat()
process=subprocess.run(['pdftotext','-f','1','-l','9','-enc','UTF-8',str(source),'-'],capture_output=True,check=True)
texts=process.stdout.decode().split('\f')
if texts and not texts[-1].strip():texts.pop()
assert len(texts)==9,len(texts)
markdown='---\ntitle: "Terror at Triboar — full adventure prototype pilot"\nsource_path: '+json.dumps(str(source))+'\npilot_pages: "1-9"\n---\n\n'
for i,text in enumerate(texts,1):markdown+=f'## PDF page {i}\n\n<pre>\n'+html.escape(text)+'</pre>\n\n'
(ROOT/'input.md').write_text(markdown);pages,blocks=p.inventory(markdown)
(ROOT/'inventory.json').write_text(json.dumps({'pages':pages,'blocks':blocks},ensure_ascii=False,indent=2))
criteria={'paragraph':'Ordinary prose or uncertain/mixed formatting; preserve as plain text.',
 'heading':'A short standalone section title, not a paragraph or title mixed with quotation.',
 'readaloud':'Prose clearly intended to be read aloud to players as a scene description.',
 'list_item':'This entire unchanged passage is an item in a list.'}
context=json.dumps([{'id':b['id'],'page':b['page'],'text':b['text']} for b in blocks],ensure_ascii=False)
receipts=[];labels=[]
def http(url,body):
 request=urllib.request.Request(url,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(request,timeout=180) as response:return json.load(response)
for n in range(0,len(blocks),12):
 owned=blocks[n:n+12];tick=time.monotonic()
 result=http('http://192.168.1.121:8002/v1/systemone',{'model':'clef','state':context,'questions':{b['id']:{'type':'choice','instructions':f"Choose formatting for source passage {b['id']}; prefer paragraph when uncertain.",'criteria':criteria} for b in owned}})
 (ROOT/f'clef-{n//12+1:02}.json').write_text(json.dumps(result,indent=2))
 for b in owned:
  scores=result['answers'][b['id']]['probabilities'];assert set(scores)==set(criteria)
  labels.append({'id':b['id'],'kind':max(scores,key=scores.get)})
 receipts.append({'provider':'clef','owned_ids':[b['id'] for b in owned],'seconds':time.monotonic()-tick,'usage':result.get('usage')})
 print('Clef classified',min(n+12,len(blocks)),'/',len(blocks),flush=True)
# Explicitly exercise the Inkling fallback interface on a bounded mixed/boundary case.
# This is a test-driven fallback probe, not a claim the planned automatic router exists.
owned=sorted(blocks,key=lambda b:len(b['text']),reverse=True)[:3]
assert owned
ids=[b['id'] for b in owned]
schema={'type':'object','properties':{'labels':{'type':'array','items':{'type':'object','properties':{'id':{'type':'string','enum':ids},'kind':{'type':'string','enum':p.KINDS}},'required':['id','kind'],'additionalProperties':False}}},'required':['labels'],'additionalProperties':False}
tick=time.monotonic()
result=http('http://192.168.1.121:8004/v1/chat/completions',{'model':'inkling-2-mini','messages':[{'role':'user','content':'Classify formatting for OWNED_IDS only, each exactly once. Return IDs and kinds paragraph, heading, readaloud, list_item. Do not rewrite prose. OWNED_IDS='+json.dumps(ids)+'\nFULL_CONTEXT='+context}],
 'temperature':0,'max_tokens':1024,'reasoning_effort':'none','chat_template_kwargs':{'enable_thinking':False},'bad_words':['<|content_thinking|>'],
 'response_format':{'type':'json_schema','json_schema':{'name':'format_pilot','strict':True,'schema':schema}}})
(ROOT/'inkling-response.json').write_text(json.dumps(result,indent=2));choice=result['choices'][0];assert choice['finish_reason']=='stop'
usage=result['usage'];assert usage['completion_tokens_details']['reasoning_tokens']==0
plan=json.loads(choice['message']['content']);assert sorted(x['id'] for x in plan['labels'])==sorted(ids)
for x in plan['labels']:assert x['kind'] in p.KINDS
labels=[x for x in labels if x['id'] not in ids]+plan['labels']
receipts.append({'provider':'inkling','test_forced_escalation':True,'owned_ids':ids,'seconds':time.monotonic()-tick,'finish_reason':choice['finish_reason'],'usage':usage})
(ROOT/'receipts.json').write_text(json.dumps(receipts,indent=2));(ROOT/'plan.json').write_text(json.dumps({'labels':labels},indent=2))
doc,mapping,issues,counts=p.assemble(blocks,{'labels':labels});p.check(doc,blocks,mapping)
doc['_meta']['sources'][0]['full']='Terror at Triboar — FULL ADVENTURE PROTOTYPE'
doc['adventure'][0]['name']=doc['_meta']['sources'][0]['full']
doc['_meta']['sources'][0]['json']='TRIBPILOT';doc['_meta']['sources'][0]['abbreviation']='TRIBPILOT'
for key in ['adventure','adventureData']:
 doc[key][0]['id']='TRIBPILOT';doc[key][0]['source']='TRIBPILOT'
target=ROOT/'terror-at-triboar.5etools.json';target.write_text(json.dumps(doc,ensure_ascii=False,indent=2));serialized=json.loads(target.read_text());p.check(serialized,blocks,mapping)
# Reconstruct every source character, retaining all structural whitespace explicitly.
ledger=[]
for page in pages:
 body=page['decoded_text'];at=0;recovered=[]
 for entry in [v for v in mapping if v['page']==page['page']]:
  gap=body[at:entry['start']];assert not gap.strip();ledger.append({'page':page['page'],'separator':gap,'start':at,'end':entry['start']})
  value=serialized
  for key in entry['output_path']:value=value[key]
  assert value==body[entry['start']:entry['end']]
  recovered.extend([gap,value]);ledger.append(entry);at=entry['end']
 gap=body[at:];assert not gap.strip();recovered.append(gap);ledger.append({'page':page['page'],'separator':gap,'start':at,'end':len(body)})
 assert ''.join(recovered)==body
(ROOT/'ownership.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2))
errors=validate(serialized);assert errors.ok,errors.errors
render=node_probe(Path('/home/kostadis/src/5e-tools-kostadis'),target);assert render==[],render
assert source.stat().st_size==stat.st_size and source.stat().st_mtime_ns==stat.st_mtime_ns
summary={'source_pdf':str(source),'source_pdf_bytes':stat.st_size,'source_pages_read':list(range(1,10)),'markdown_existed_on_mount':False,
 'markdown_sha256':hashlib.sha256(markdown.encode()).hexdigest(),'source_passages':len(blocks),'exact_passages_preserved':len(mapping),
 'decoded_source_characters_preserved':sum(len(v['decoded_text']) for v in pages),'model_requests':len(receipts),'inkling_reasoning_tokens':0,
 'source_unchanged':True,'outputs_written_to_mount':False,'structure_errors':errors.errors,'real_renderer_errors':render,'formatting_fallbacks':issues,
 'formatting_counts':counts,'seconds':time.monotonic()-started,'scope':'Existing Python prototype; production Rust engine and automatic router not yet implemented'}
(ROOT/'results.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True)
