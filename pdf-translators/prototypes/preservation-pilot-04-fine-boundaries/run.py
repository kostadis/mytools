"""Stock Clef fixed-choice pilot; Python still owns all source text."""
from pathlib import Path
import importlib.util,json,re,sys,time,urllib.request
ROOT=Path(__file__).resolve().parent;BASE=ROOT.parent/'preservation-pilot-01'
sys.path.insert(0,str(ROOT.parents[1]))
spec=importlib.util.spec_from_file_location('preservation',BASE/'pilot.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
markdown=(BASE/'input.md').read_text();(ROOT/'input.md').write_text(markdown);pages,blocks=p.inventory(markdown)
# A bounded refinement of known mixed-role blocks; unchanged labels are reused.
original_blocks=blocks
selected={'p004-b002','p009-b001','p009-b002'}
old_plan=json.loads((BASE.parent/'preservation-pilot-03-clef/plan.json').read_text())
old_labels={x['id']:x['kind'] for x in old_plan['labels']}
assert markdown==(BASE.parent/'preservation-pilot-03-clef/input.md').read_text()

def split_block(block):
    text=block['text'];lines=text.splitlines(keepends=True);cuts=[0];offset=0
    for i,line in enumerate(lines[:-1]):
        offset+=len(line);last=line.strip();nxt=lines[i+1].strip()
        words=last.split()
        title=(0<len(words)<=8 and not re.search(r'[.,!?:;“”"—]',last)
               and all(w[0].isupper() or w.lower() in {'a','an','and','of','the','to','in','for','on'} for w in words))
        end_sentence=bool(re.search(r'[.!?][”’"\)]*$',last))
        attribution=last.startswith('—')
        # Keep an attribution together with its preceding quotation.
        if (title or end_sentence or attribution) and not nxt.startswith('—'):
            cuts.append(offset)
    cuts.append(len(text));children=[]
    for number,(lo,hi) in enumerate(zip(cuts,cuts[1:]),1):
        raw=text[lo:hi];piece=raw.strip()
        if not piece:continue
        start=lo+len(raw)-len(raw.lstrip())
        children.append({'id':block['id']+f'-s{number:02}','page':block['page'],
            'start':block['start']+start,'end':block['start']+start+len(piece),
            'text':piece,'parent_id':block['id'],'parent_start':start,'parent_end':start+len(piece)})
    assert re.sub(r'\s+','',''.join(x['text'] for x in children))==re.sub(r'\s+','',text)
    for child in children:assert text[child['parent_start']:child['parent_end']]==child['text']
    return children

blocks=[child for b in original_blocks for child in (split_block(b) if b['id'] in selected else [b])]
infer_blocks=[b for b in blocks if b.get('parent_id') in selected]
(ROOT/'inventory.json').write_text(json.dumps({'original_passages':original_blocks,'fine_passages':blocks,
    'changed_parent_ids':sorted(selected)},ensure_ascii=False,indent=2))
print(f'Refined {len(selected)} parents into {len(infer_blocks)} child spans; total {len(blocks)} passages',flush=True)

criteria={'paragraph':'Ordinary prose or uncertain/mixed formatting; preserve this passage as plain text.',
          'heading':'A short standalone section title, not a paragraph or a title mixed with a quotation.',
          'readaloud':'Prose clearly intended to be read aloud to players as a scene description or boxed text.',
          'list_item':'This entire unchanged passage is an item in a list.'}
context='D&D adventure source passages, in source order. Classify formatting without rewriting text.\n'+json.dumps([{'id':b['id'],'page':b['page'],'text':b['text']} for b in blocks],ensure_ascii=False)
settings={'endpoint':'http://192.168.1.121:8002/v1/systemone','model':'clef','concurrency':1,
          'context':'full adventure with refined passage IDs per request','criteria':criteria,'selection':'argmax; scores uncalibrated'}
(ROOT/'settings.json').write_text(json.dumps(settings,indent=2))
labels=[{'id':b['id'],'kind':old_labels[b['id']]} for b in blocks if 'parent_id' not in b];receipts=[];problems=[];started=time.monotonic()
batch_count=(len(infer_blocks)+11)//12
for index in range(batch_count):
    owned=infer_blocks[index*12:(index+1)*12]
    questions={b['id']:{'type':'choice','instructions':f"What is the formatting role of passage {b['id']} in the supplied adventure? Choose paragraph if uncertain or if the passage mixes roles.",'criteria':criteria} for b in owned}
    body={'model':'clef','state':context,'questions':questions}
    directory=ROOT/'requests'/f'{index+1:02}';directory.mkdir(parents=True,exist_ok=True)
    (directory/'request.json').write_text(json.dumps(body,ensure_ascii=False))
    tick=time.monotonic();receipt={'batch':index+1,'owned_ids':[b['id'] for b in owned]}
    try:
        request=urllib.request.Request(settings['endpoint'],data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(request,timeout=180) as response:
            raw=response.read().decode();receipt['server_latency_ms']=response.headers.get('X-Clef-Latency-Ms')
        (directory/'response.json').write_text(raw);result=json.loads(raw)
        answers=result['answers'];receipt.update(usage=result.get('usage'),served_model=result.get('model'),accepted=True)
        for b in owned:
            scores=answers.get(b['id'],{}).get('probabilities',{})
            if set(scores)!=set(criteria) or any(not isinstance(v,(int,float)) for v in scores.values()):
                problems.append({'invalid_scores':b['id']});continue
            ranked=sorted(scores,key=scores.get,reverse=True);labels.append({'id':b['id'],'kind':ranked[0]})
            receipt.setdefault('decisions',[]).append({'id':b['id'],'kind':ranked[0],'scores':scores,'top_score_margin':scores[ranked[0]]-scores[ranked[1]]})
    except Exception as e:receipt.update(accepted=False,error=f'{type(e).__name__}: {e}')
    receipt['seconds']=time.monotonic()-tick;receipts.append(receipt)
    (directory/'receipt.json').write_text(json.dumps(receipt,indent=2))
    print(f"Batch {index+1}: accepted={receipt['accepted']}, {receipt['seconds']:.1f}s",flush=True)
request_seconds=time.monotonic()-started
plan={'labels':labels};(ROOT/'plan.json').write_text(json.dumps(plan,indent=2));(ROOT/'receipts.json').write_text(json.dumps(receipts,indent=2))
doc,mapping,issues,counts=p.assemble(blocks,plan);p.check(doc,blocks,mapping)
target=ROOT/'temple-nightbringers.json';target.write_text(json.dumps(doc,ensure_ascii=False,indent=2));p.check(json.loads(target.read_text()),blocks,mapping)
(ROOT/'source-map.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2))
renderer=p.node_probe(Path('/home/kostadis/src/5e-tools-kostadis'),target);assert renderer==[],renderer
report={'model':'clef','original_passages':len(original_blocks),'newly_classified_spans':len(infer_blocks),'source_passages':len(blocks),'verified_exact_passages':len(mapping),'labels_returned':len(labels),
        'successful_requests':sum(r['accepted'] for r in receipts),'request_seconds':request_seconds,'total_seconds':time.monotonic()-started,
        'issues':problems+issues,'formatting_counts':counts,'real_renderer_errors':renderer,'structure_errors':p.validate(doc).errors,
        'long_heading_passages':[b['id'] for b in blocks if any(v['id']==b['id'] and v['kind']=='heading' for v in labels) and len(b['text'].split())>15]}
(ROOT/'results.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)
